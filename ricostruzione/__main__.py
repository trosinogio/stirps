"""La riga di comando.

    python -m ricostruzione costruisci --stirps ../stirps [--compiti latino,germanico,slavo,indoeuropeo]
    python -m ricostruzione wikihan --sorgente ../reranked-reconstruction
    python -m ricostruzione indoeuropeo --stirps ../stirps               # il banco «pie» (indoeuropeo.py)
    python -m ricostruzione basi [--banchi wikihan,latino,…] [--rapporto rapporti/basi.md]
    python -m ricostruzione valuta --banco latino --divisione famiglia --previsioni previsioni.tsv [--parte test]
    python -m ricostruzione allena --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json --semi 0-19
    python -m ricostruzione byt5 [--divisioni piega0] [--semi 0]         # il metodo pubblicato per l'indoeuropeo
    python -m ricostruzione insieme --banco wikihan --divisione ufficiale --conf conf/a.json,conf/b.json --semi 20-24
    python -m ricostruzione riclassifica --banco wikihan --divisione ufficiale --conf conf/gru_lu.json --semi 20 \
        --fascio 10 --riflessi conf/riflessi_jambu.json --seme-riflessi 0
    python -m ricostruzione concludi [--risultati risultati]            # candidate e peso dei riclassificati
    python -m ricostruzione riassumi [--risultati risultati]
    python -m ricostruzione confronta --banco latino --divisione famiglia --a lat_gru_dpd_x1:10 --b gru_lu   # parole
    python -m ricostruzione velocita [--paralleli 2,4,8,12,16]          # quanti allenamenti insieme sulla GPU
    python -m ricostruzione coda --lavori lavori/blocco1.txt [--paralleli auto] [--ramo risultati-gpu]
    python -m ricostruzione spingi --ramo risultati-gpu                 # i risultati su un ramo di GitHub
"""
import argparse
import os
import sys
import time

from . import basi, coda, dati, misure, serie, wikihan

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


def registro_su(percorso):
    """Scrive sul terminale e in coda a un file, con l'ora."""
    def scrivi(testo):
        riga = f'{time.strftime("%Y-%m-%d %H:%M:%S")} {testo}'
        print(riga, flush=True)
        os.makedirs(os.path.dirname(percorso), exist_ok=True)
        with open(percorso, 'a', encoding='utf-8') as f:
            f.write(riga + '\n')
    return scrivi


def comando_coda(a):
    import json
    risultati, dati_dir = os.path.abspath(a.risultati), os.path.abspath(a.dati)
    registro = registro_su(os.path.join(risultati, 'coda.txt'))
    paralleli = a.paralleli
    if paralleli == 'auto':
        p = os.path.join(risultati, 'velocita.json')
        consigliati = json.load(open(p, encoding='utf-8')).get('consigliati') if os.path.exists(p) else None
        paralleli = consigliati or 4
        registro(f'{paralleli} insieme ({"dalla prova di velocità" if consigliati else "senza prova di velocità"})')
    conti = coda.esegui(coda.leggi_lavori(a.lavori), int(paralleli), risultati, dati_dir, a.dispositivo, a.fili,
                        a.epoche, not a.senza_cancello, a.ramo, a.spingi_ogni, registro, consegna=a.consegna)
    registro(f'{a.lavori}: ' + ', '.join(f'{k} {v}' for k, v in sorted(conti.items())) if conti else f'{a.lavori}: niente da fare')


def comando_velocita(a):
    import json
    risultati = os.path.abspath(a.risultati)
    registro = registro_su(os.path.join(risultati, 'coda.txt'))
    esito = coda.velocita(a.conf.split(','), a.banco, a.divisione, [int(n) for n in a.paralleli.split(',')], a.epoche,
                          os.path.abspath(a.dati), a.dispositivo, a.fili, registro)
    esito['processori'] = coda.processori()             # la prova vale per questa scheda e questi processori,
    esito['mps'] = os.environ.get('MPS_ATTIVO') == '1'  # e con o senza MPS (runpod.sh)
    try:
        import torch
        esito['scheda'] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'
    except ImportError:
        pass
    with open(os.path.join(risultati, 'velocita.json'), 'w', encoding='utf-8') as f:
        json.dump(esito, f, ensure_ascii=False, indent=1)
    if not esito['consigliati']:
        sys.exit('la prova di velocità non ha dato nessun allenamento riuscito: vedi i registri')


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
    for seme in coda.semi(a.semi):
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


def comando_insieme(a):
    import torch
    from . import neurale
    if a.fili:
        torch.set_num_threads(a.fili)
    dispositivo = ('cuda' if torch.cuda.is_available() else 'cpu') if a.dispositivo == 'auto' else a.dispositivo
    percorsi_conf = a.conf.split(',')
    nomi = [coda.leggi_conf(c)['nome'] for c in percorsi_conf]
    semi = coda.semi(a.semi)
    gruppo = coda.Gruppo(a.banco, a.divisione, tuple(percorsi_conf), tuple(semi), tuple(int(k) for k in a.fasci.split(',')))
    nome = coda.nome_gruppo(nomi, len(semi))
    uscita = coda.cartella(a.risultati, gruppo, nome)
    pesi = [coda.pesi(a.risultati, coda.Lavoro(a.banco, a.divisione, c, s), n)
            for c, n in zip(percorsi_conf, nomi) for s in semi]
    mancanti = [p for p in pesi if not os.path.exists(p)]
    if mancanti:
        sys.exit(f'mancano i pesi: {", ".join(mancanti)}')
    print(f'{a.banco}/{a.divisione} insieme {nome} semi {coda.intervallo(semi)} su {dispositivo}', file=sys.stderr)
    esiti = neurale.valuta_insieme(pesi, a.banco, a.divisione, a.dati, uscita, gruppo.fasci,
                                   neurale.ALFE.get(a.banco, neurale.ALFA) if a.alfa is None else a.alfa, dispositivo,
                                   tipo=nome, membri=[[n, s] for n in nomi for s in semi])
    for k, r in esiti.items():
        t = r['misure']['test']
        print(f'  fascio {k}: prova ACC {t["ACC"]:.4f} TED {t["TED"]:.4f} (sviluppo ACC {r["misure"]["dev"]["ACC"]:.4f}, '
              f'{r["secondi"]} s)', file=sys.stderr)


def comando_riclassifica(a):
    import torch
    from . import neurale
    if a.fili:
        torch.set_num_threads(a.fili)
    dispositivo = ('cuda' if torch.cuda.is_available() else 'cpu') if a.dispositivo == 'auto' else a.dispositivo
    percorsi_conf = a.conf.split(',')
    nomi = [coda.leggi_conf(c)['nome'] for c in percorsi_conf]
    semi = coda.semi(a.semi)
    lavoro = coda.Riclassifica(a.banco, a.divisione, tuple(percorsi_conf), tuple(semi), a.fascio, a.riflessi,
                               a.seme_riflessi)
    nome_base = coda.nome_gruppo(nomi, len(semi))
    nome_riflessi = coda.leggi_conf(a.riflessi)['nome']
    nome = f'{nome_base}+{nome_riflessi}'
    candidate = coda.candidate(a.risultati, coda.base(lavoro), nome_base, a.fascio)
    pesi = coda.pesi(a.risultati, coda.riflesso(lavoro), nome_riflessi)
    mancanti = [p for p in candidate + [pesi] if not os.path.exists(p)]
    if mancanti:
        sys.exit(f'mancano: {", ".join(mancanti)}')
    print(f'{a.banco}/{a.divisione} riclassifica {nome} semi {coda.intervallo(semi)}, riflessi seme {a.seme_riflessi} '
          f'su {dispositivo}', file=sys.stderr)
    base = [[n, s] for n in nomi for s in semi]
    candidate = dict(zip(('dev', 'test'), candidate))
    altre = os.path.join(os.path.dirname(candidate['test']), 'candidate_altre.tsv.gz')      # il banco «pie»
    if os.path.exists(altre):
        candidate['altre'] = altre
    r = neurale.riclassifica(candidate, pesi, a.banco, a.divisione, a.dati,
                             coda.cartella(a.risultati, lavoro, nome), dispositivo, tipo=nome,
                             membri=base + [[nome_riflessi, a.seme_riflessi]], base={'tipo': nome_base, 'membri': base},
                             riflesso=[nome_riflessi, a.seme_riflessi])
    b, w, acc = r['ottimo']
    print(f'  ottimo sullo sviluppo: {b} candidate, peso {w}, ACC {acc:.4f} ({r["secondi"]} s)', file=sys.stderr)


def quote_esatte(a, sistema, oro):
    """({parola: quota di allenamenti che la ricostruiscono esatta}, quanti allenamenti) di un sistema sulla prova. Un
    sistema è una configurazione («gru_lu») o un insieme con il suo fascio («lat_gru_dpd_x1:10»)."""
    import glob
    nome, _, fascio = sistema.partition(':')
    if nome.endswith('~p'):                             # riclassificato con la probabilità delle figlie (neurale.concludi)
        nome, fascio = nome[:-2], fascio + '-p'
    base = os.path.join(a.risultati, a.banco, a.divisione)
    file = glob.glob(glob.escape(os.path.join(base, 'insiemi', nome)) + f'/*/fascio{fascio}/previsioni_{a.parte}.tsv' if fascio
                     else glob.escape(os.path.join(base, nome)) + f'/seme*/previsioni_{a.parte}.tsv')
    if not file:
        sys.exit(f'nessuna previsione di {sistema} in {base}')
    giuste = dict.fromkeys(oro, 0)
    for p in file:
        with open(p, encoding='utf-8') as f:
            for k, prev in (r.rstrip('\n').split('\t') for r in f):
                giuste[k] += prev == oro[k]
    return {k: n / len(file) for k, n in giuste.items()}, len(file)


def comando_confronta(a):
    from . import pieghe, statistica
    if a.banco == 'pie':                                # le cinque pieghe insieme, qualunque sia la divisione scritta
        tutti, banco = pieghe.tabella(a.risultati, a.dati)
        sistemi = [(s.partition(':')[0], int(s.partition(':')[2] or 1)) for s in (a.a, a.b)]
        mancano = [f'{n}:{k}' for n, k in sistemi if (n, k) not in tutti]
        if mancano:
            sys.exit(f'senza tutte e cinque le pieghe: {", ".join(mancano)}')
        print(pieghe.riassumi(a.risultati, a.dati, [{'nome': 'confronto', 'a': a.a, 'b': a.b}]).split('\n')[-1])
        return
    _, serie = dati.leggi(a.dati, a.banco, a.divisione)
    oro = {s.chiave: ' '.join(s.proto) for s in serie if s.parte == a.parte}
    (qa, na), (qb, nb) = quote_esatte(a, a.a, oro), quote_esatte(a, a.b, oro)
    famiglia = dati.famiglie(a.dati, a.banco)
    d, basso, alto, p = statistica.bootstrap_famiglie(qa, qb, famiglia, a.giri)
    n = len(oro)
    print(f'{a.banco}/{a.divisione}, {a.parte}: {n} parole in {len({famiglia[k] for k in oro})} famiglie')
    for nome, q, volte in ((a.a, qa, na), (a.b, qb, nb)):
        print(f'  {nome}: {100 * sum(q.values()) / n:.2f}% (media di {volte} allenamenti)')
    print(f'  differenza {100 * d:+.2f} punti, intervallo al 95% da {100 * basso:+.2f} a {100 * alto:+.2f}, p {p:.2g} '
          f'({a.giri} estrazioni di famiglie intere)')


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
    ie = s.add_parser('indoeuropeo', help='il banco «pie»: le parole indoeuropee con la prova a rotazione')
    ie.add_argument('--stirps', required=True, help='la copia di trosinogio/stirps da cui vengono gli altri banchi')
    ie.add_argument('--uscita', default=DATI)
    b = s.add_parser('basi', help='i modelli di base su tutti i banchi di prova')
    b.add_argument('--banchi', default=','.join(x for x in dati.BANCHI if x != 'pie'))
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
    y = s.add_parser('byt5', help='ByT5 rifinito sul banco «pie», il metodo pubblicato (byt5.py; vuole transformers)')
    y.add_argument('--conf', default='conf/byt5_base.json')
    y.add_argument('--divisioni', default='', help='separate da virgole; senza, tutte e cinque le pieghe')
    y.add_argument('--semi', default='0')
    y.add_argument('--dispositivo', default='auto', help='auto, cpu, cuda')
    y.add_argument('--dati', default=DATI)
    y.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    n = s.add_parser('insieme', help='un insieme di modelli già allenati (la media delle probabilità), avido e a fascio')
    n.add_argument('--banco', required=True, choices=list(dati.BANCHI))
    n.add_argument('--divisione', required=True)
    n.add_argument('--conf', required=True, help='una o più configurazioni, separate da virgole')
    n.add_argument('--semi', required=True, help='gli stessi semi per ogni configurazione')
    n.add_argument('--fasci', default='1,5', help='le ampiezze del fascio; 1 è la decodifica avida')
    n.add_argument('--alfa', type=float, help='la normalizzazione per lunghezza (di solito quella del banco, neurale.ALFE)')
    n.add_argument('--dispositivo', default='auto', help='auto, cpu, cuda')
    n.add_argument('--fili', type=int, help='i fili di calcolo su CPU')
    n.add_argument('--dati', default=DATI)
    n.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    k = s.add_parser('riclassifica', help='riordina le candidate del fascio di un insieme con un modello dei riflessi')
    k.add_argument('--banco', required=True, choices=list(dati.BANCHI))
    k.add_argument('--divisione', required=True)
    k.add_argument('--conf', required=True, help='le configurazioni dell\'insieme, separate da virgole')
    k.add_argument('--semi', required=True, help='i semi dell\'insieme, gli stessi per ogni configurazione')
    k.add_argument('--fascio', type=int, default=5, help='il fascio delle candidate')
    k.add_argument('--riflessi', required=True, help='la configurazione del modello dei riflessi')
    k.add_argument('--seme-riflessi', type=int, required=True)
    k.add_argument('--dispositivo', default='auto', help='auto, cpu, cuda')
    k.add_argument('--fili', type=int, help='i fili di calcolo su CPU')
    k.add_argument('--dati', default=DATI)
    k.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    o = s.add_parser('concludi', help='fissa candidate e peso dei sistemi riclassificati e ne scrive le misure')
    o.add_argument('--dati', default=DATI)
    o.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    r = s.add_parser('riassumi', help='la tabella dei risultati: media e deviazione standard sui semi')
    r.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    r.add_argument('--dati', default=DATI)
    f = s.add_parser('confronta', help='due sistemi sulle stesse parole, con l\'intervallo per famiglie di parole')
    f.add_argument('--banco', required=True, choices=list(dati.BANCHI))
    f.add_argument('--divisione', required=True)
    f.add_argument('--a', required=True, help='una configurazione (gru_lu) o un insieme e il suo fascio (gru_lu_x1:10)')
    f.add_argument('--b', required=True)
    f.add_argument('--parte', default='test', choices=('dev', 'test'))
    f.add_argument('--giri', type=int, default=10000)
    f.add_argument('--dati', default=DATI)
    f.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    q = s.add_parser('coda', help='un file di lavori, più allenamenti insieme, con il cancello e la spinta su GitHub')
    q.add_argument('--lavori', required=True)
    q.add_argument('--paralleli', default='auto', help='quanti insieme; auto: dalla prova di velocità (o 4)')
    q.add_argument('--fili', type=int, default=1)
    q.add_argument('--dispositivo', default='cuda')
    q.add_argument('--epoche', type=int, help='al posto di quelle delle configurazioni (per una prova)')
    q.add_argument('--ramo', help='il ramo di GitHub su cui spingere i risultati (per esempio risultati-gpu)')
    q.add_argument('--spingi-ogni', type=int, default=10)
    q.add_argument('--senza-cancello', action='store_true', help='anche le configurazioni che non hanno passato il cancello')
    q.add_argument('--consegna', help='la cartella dove scrivere ogni 10 lavori risultati.tgz, da ritirare per HTTP')
    q.add_argument('--dati', default=DATI)
    q.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    z = s.add_parser('velocita', help='la prova di velocità: quanti allenamenti insieme')
    z.add_argument('--conf', default='conf/transformer_kim.json,conf/gru_lu.json')
    z.add_argument('--banco', default='wikihan')
    z.add_argument('--divisione', default='ufficiale')
    z.add_argument('--paralleli', default='2,4,8,12,16')
    z.add_argument('--epoche', type=int, default=5)
    z.add_argument('--fili', type=int, default=1)
    z.add_argument('--dispositivo', default='cuda')
    z.add_argument('--dati', default=DATI)
    z.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    g = s.add_parser('spingi', help='copia i risultati su un ramo di GitHub')
    g.add_argument('--ramo', required=True)
    g.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    c2 = s.add_parser('consegna', help='i risultati in un archivio da ritirare (risultati.tgz, senza i pesi)')
    c2.add_argument('--verso', required=True, help='la cartella dell\'archivio')
    c2.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    r2 = s.add_parser('ritira', help='scarica l\'archivio dei risultati di un pod e lo spinge su un ramo di GitHub')
    r2.add_argument('--da', required=True, help='l\'indirizzo di risultati.tgz')
    r2.add_argument('--ramo', required=True)
    r2.add_argument('--remoto', default='origin')
    a = p.parse_args()
    if a.comando == 'costruisci':
        m = serie.costruisci_tutto(a.stirps, a.uscita, a.compiti.split(','))
        for nome, c in m['compiti'].items():
            print(f'{nome}: {c["serie"]} serie, {c["famiglie"]} famiglie, parti {c["parti"]}'
                  + (f', IPA {c["serie_ipa"]}' if 'serie_ipa' in c else ''))
    elif a.comando == 'wikihan':
        print(f'wikihan: {wikihan.converti(a.sorgente, a.uscita)} serie')
    elif a.comando == 'indoeuropeo':
        from . import indoeuropeo
        conti = indoeuropeo.scrivi(a.stirps, a.uscita)
        indoeuropeo.aggiorna_manifesto(a.stirps, a.uscita, conti)
        print(f'pie: {conti["righe"]} righe, {conti["per_tipo"]}, prova per blocco {conti["prova_per_blocco"]}')
    elif a.comando == 'basi':
        comando_basi(a)
    elif a.comando == 'allena':
        comando_allena(a)
    elif a.comando == 'byt5':
        import torch
        from . import byt5
        dispositivo = ('cuda' if torch.cuda.is_available() else 'cpu') if a.dispositivo == 'auto' else a.dispositivo
        byt5.tutte(coda.leggi_conf(a.conf), a.divisioni.split(',') if a.divisioni else byt5.DIVISIONI, coda.semi(a.semi), a.dati,
                   a.risultati, dispositivo, registro_su(os.path.join(os.path.abspath(a.risultati), 'coda.txt')))
    elif a.comando == 'insieme':
        comando_insieme(a)
    elif a.comando == 'riclassifica':
        comando_riclassifica(a)
    elif a.comando == 'confronta':
        comando_confronta(a)
    elif a.comando == 'concludi':
        from . import neurale
        neurale.concludi(a.risultati, a.dati)
    elif a.comando == 'riassumi':
        import json
        from . import neurale, pieghe
        print(neurale.riassumi(a.risultati))
        if os.path.isdir(os.path.join(a.risultati, 'pie')):
            with open(os.path.join(RADICE, 'conf', 'stato_arte.json'), encoding='utf-8') as f:
                fissati = pieghe.confronti_fissati(json.load(f))
            print('\n' + pieghe.riassumi(a.risultati, a.dati, fissati))
            pieghe.salva_misure(a.risultati, a.dati)
    elif a.comando == 'coda':
        comando_coda(a)
    elif a.comando == 'velocita':
        comando_velocita(a)
    elif a.comando == 'spingi':
        if not coda.spingi(os.path.abspath(a.risultati), a.ramo, registro_su(os.path.join(a.risultati, 'coda.txt'))):
            sys.exit(1)
    elif a.comando == 'consegna':
        print(coda.prepara_consegna(os.path.abspath(a.risultati), a.verso))
    elif a.comando == 'ritira':
        if not coda.ritira(a.da, a.ramo, a.remoto):
            sys.exit(1)
    else:
        comando_valuta(a)


if __name__ == '__main__':
    main()
