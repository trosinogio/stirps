"""La riga di comando.

    python -m ricostruzione costruisci --stirps ../stirps [--compiti latino,germanico,slavo,indoeuropeo]
    python -m ricostruzione wikihan --sorgente ../reranked-reconstruction
    python -m ricostruzione basi [--banchi wikihan,latino,…] [--rapporto rapporti/basi.md]
    python -m ricostruzione valuta --banco latino --divisione famiglia --previsioni previsioni.tsv [--parte test]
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
    else:
        comando_valuta(a)


if __name__ == '__main__':
    main()
