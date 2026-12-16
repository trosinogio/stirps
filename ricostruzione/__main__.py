"""La riga di comando.

    python -m ricostruzione costruisci --stirps ../stirps [--compiti latino,germanico,slavo,indoeuropeo]
    python -m ricostruzione wikihan --sorgente ../reranked-reconstruction
    python -m ricostruzione basi [--banchi wikihan,latino,…] [--rapporto rapporti/basi.md]
    python -m ricostruzione valuta --banco latino --divisione famiglia --previsioni previsioni.tsv [--parte test]
    python -m ricostruzione allena --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json --semi 0-19
    python -m ricostruzione riassumi [--risultati risultati]
"""
import argparse
import os
import sys

from . import basi, dati, misure, serie, wikihan

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATI = os.path.join(RADICE, 'dati')
INTESTAZIONE = '| banco | divisione | modello | parte | serie | ACC | TED | TER | NED | FER | BCFS |\n|---|---|---|---|---|---|---|---|---|---|---|'


def comando_basi(a):
    righe = [INTESTAZIONE]
    for banco in a.banchi.split(','):
        conf = dati.BANCHI[banco]
        if not os.path.exists(os.path.join(a.dati, conf['file'])):
            print(f'{banco}: manca {conf["file"]}, si salta', file=sys.stderr)
            continue
        for divisione in conf['divisioni']:
            lingue, tutte = dati.leggi(a.dati, banco, divisione)
            ordine = basi.ordine_figlie(lingue, [s for s in tutte if s.parte == 'train'])
            for nome, modello in basi.MODELLI.items():
                for parte in ('dev', 'test'):
                    coppie = [(s.proto, modello(s, ordine)) for s in tutte if s.parte == parte]
                    m = misure.misura(coppie, ipa=conf['ipa'])
                    righe.append('| ' + ' | '.join([banco, divisione, nome, parte, *misure.formatta(m)]) + ' |')
    testo = '\n'.join(righe) + '\n'
    print(testo)
    if a.rapporto:
        os.makedirs(os.path.dirname(a.rapporto) or '.', exist_ok=True)
        with open(a.rapporto, 'w', encoding='utf-8') as f:
            f.write(testo)


def comando_valuta(a):
    _, tutte = dati.leggi(a.dati, a.banco, a.divisione)
    previsioni = {}
    with open(a.previsioni, encoding='utf-8') as f:
        for r in f:
            c = r.rstrip('\n').split('\t')
            if len(c) >= 2:
                previsioni[c[0]] = c[1].split(' ')
    coppie = [(s.proto, previsioni.get(s.chiave, [])) for s in tutte if s.parte == a.parte]
    mancanti = sum(s.chiave not in previsioni for s in tutte if s.parte == a.parte)
    m = misure.misura(coppie, ipa=dati.BANCHI[a.banco]['ipa'])
    print(INTESTAZIONE.split('\n')[0])
    print('| ' + ' | '.join([a.banco, a.divisione, os.path.basename(a.previsioni), a.parte, *misure.formatta(m)]) + ' |')
    if mancanti:
        print(f'senza previsione: {mancanti} serie (contano come forma vuota)', file=sys.stderr)


def semi(testo):
    """0-19 o 0,3,7: i semi degli allenamenti."""
    out = []
    for parte in testo.split(','):
        a, _, b = parte.partition('-')
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def comando_allena(a):
    import json
    if a.dispositivo == 'cuda' or a.dispositivo == 'auto':
        os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')   # perché CUDA sia deterministico dove può
    import torch
    from . import neurale
    if a.fili:
        torch.set_num_threads(a.fili)
    dispositivo = ('cuda' if torch.cuda.is_available() else 'cpu') if a.dispositivo == 'auto' else a.dispositivo
    conf = json.load(open(a.conf, encoding='utf-8'))
    if a.epoche:
        conf['allenamento']['epoche'] = a.epoche
    for seme in semi(a.semi):
        uscita = os.path.join(a.risultati, a.banco, a.divisione, conf['nome'], f'seme{seme}')
        if os.path.exists(os.path.join(uscita, 'risultati.json')) and not a.rifai:
            print(f'{uscita}: già fatto', file=sys.stderr)
            continue
        print(f'{a.banco}/{a.divisione} {conf["nome"]} seme {seme} su {dispositivo}', file=sys.stderr)
        r = neurale.allena(conf, a.banco, a.divisione, seme, a.dati, uscita, dispositivo,
                           registro=lambda x: print(x, file=sys.stderr))
        t = r['misure']['test']
        print(f'  prova: ACC {t["ACC"]:.4f} TED {t["TED"]:.4f} TER {t["TER"]:.4f} (epoca {r["epoca_migliore"]}, '
              f'{r["secondi"]} s, {r["parametri"]} parametri)', file=sys.stderr)


def main():
    p = argparse.ArgumentParser(prog='python -m ricostruzione')
    s = p.add_subparsers(dest='comando', required=True)
    c = s.add_parser('costruisci', help='le serie dal pacchetto dati di Stirps')
    c.add_argument('--stirps', required=True, help='una copia di trosinogio/stirps (si legge la cartella dati/)')
    c.add_argument('--compiti', default=','.join(serie.COMPITI))
    c.add_argument('--uscita', default=DATI)
    w = s.add_parser('wikihan', help='WikiHan con la divisione dei lavori di riferimento')
    w.add_argument('--sorgente', required=True, help=f'una copia di cmu-llab/reranked-reconstruction al commit {wikihan.COMMIT}')
    w.add_argument('--uscita', default=DATI)
    b = s.add_parser('basi', help='i modelli di base su tutti i banchi di prova')
    b.add_argument('--banchi', default=','.join(dati.BANCHI))
    b.add_argument('--dati', default=DATI)
    b.add_argument('--rapporto')
    v = s.add_parser('valuta', help='le misure di un file di previsioni (chiave, segmenti separati da spazi)')
    v.add_argument('--banco', required=True, choices=list(dati.BANCHI))
    v.add_argument('--divisione', required=True)
    v.add_argument('--previsioni', required=True)
    v.add_argument('--parte', default='test')
    v.add_argument('--dati', default=DATI)
    t = s.add_parser('allena', help='allena un modello neurale con uno o più semi')
    t.add_argument('--banco', required=True, choices=list(dati.BANCHI))
    t.add_argument('--divisione', required=True)
    t.add_argument('--conf', required=True)
    t.add_argument('--semi', default='0')
    t.add_argument('--epoche', type=int, help='al posto di quelle della configurazione (per una prova veloce)')
    t.add_argument('--dispositivo', default='auto', help='auto, cpu, cuda')
    t.add_argument('--fili', type=int, help='i fili di calcolo su CPU')
    t.add_argument('--rifai', action='store_true', help='rifà anche gli allenamenti già fatti')
    t.add_argument('--dati', default=DATI)
    t.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    r = s.add_parser('riassumi', help='la tabella dei risultati: media e deviazione standard sui semi')
    r.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    a = p.parse_args()
    if a.comando == 'costruisci':
        m = serie.costruisci_tutto(a.stirps, a.uscita, a.compiti.split(','))
        for nome, c in m['compiti'].items():
            print(f'{nome}: {c["serie"]} serie, {c["famiglie"]} famiglie, parti {c["parti"]}'
                  + (f', IPA {c["serie_ipa"]}' if 'serie_ipa' in c else ''))
    elif a.comando == 'wikihan':
        print(f'wikihan: {wikihan.converti(a.sorgente, a.uscita)} serie')
    elif a.comando == 'basi':
        comando_basi(a)
    elif a.comando == 'allena':
        comando_allena(a)
    elif a.comando == 'riassumi':
        from . import neurale
        print(neurale.riassumi(a.risultati))
    else:
        comando_valuta(a)


if __name__ == '__main__':
    main()
