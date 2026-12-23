#!/usr/bin/env python3
"""I pesi dei modelli da un pod a un altro. I pesi (modello.pt) non vanno su GitHub: restano sul volume del pod che li ha
fatti, e il volume sta su una macchina sola, che può non avere una scheda libera per giorni. Un pod in pausa però si
riaccende anche senza scheda (SENZA_SCHEDA=1 scripts/riprendi_pod.sh), solo per leggere il suo disco: allora
scripts/runpod.sh chiama la prima di queste due righe, e il pod nuovo (scripts/crea_pod.py --pesi-da) la seconda.

    python3 scripts/pesi.py consegna --verso /workspace/consegna/pesi lavori/blocco4c.txt
    python3 scripts/pesi.py prendi --da https://<vecchio pod>-8000.proxy.runpod.net/pesi lavori/blocco4c.txt

Contano i pesi che gli insiemi e le riclassificazioni di quei lavori usano. Con i file va un indice con le loro impronte
SHA-256: chi li prende cerca solo i percorsi che si aspetta e controlla ogni file. Serve solo Python, senza pacchetti."""
import argparse
import hashlib
import os
import shutil
import sys
import time
import urllib.request

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from ricostruzione import coda  # noqa: E402


def servono(lavori):
    """I percorsi, relativi alla cartella dei risultati, dei pesi che usano gli insiemi e le riclassificazioni."""
    out = set()
    for file in lavori:
        for l in coda.leggi_lavori(file):
            if not isinstance(l, coda.Lavoro):
                modelli = coda.membri(l) + ([coda.riflesso(l)] if isinstance(l, coda.Riclassifica) else [])
                out |= {coda.pesi('', m, coda.leggi_conf(m.conf)['nome']) for m in modelli}
    return sorted(out)


def impronta(percorso):
    h = hashlib.sha256()
    with open(percorso, 'rb') as f:
        for pezzo in iter(lambda: f.read(1 << 20), b''):
            h.update(pezzo)
    return h.hexdigest()


def consegna(lavori, risultati, verso):
    """Mette in verso/ i pesi che ci sono qui (collegamenti, non copie) e, per ultimo, l'indice. Quanti sono."""
    righe = []
    for p in servono(lavori):
        qui, li = os.path.join(risultati, p), os.path.join(verso, p)
        if not os.path.exists(qui):
            continue
        os.makedirs(os.path.dirname(li), exist_ok=True)
        if os.path.exists(li):
            os.remove(li)
        try:
            os.link(qui, li)
        except OSError:
            shutil.copyfile(qui, li)
        righe.append(f'{impronta(li)}\t{os.path.getsize(li)}\t{p}\n')
    if righe:
        with open(os.path.join(verso, 'indice.tsv.tmp'), 'w', encoding='utf-8') as f:
            f.writelines(righe)
        os.replace(os.path.join(verso, 'indice.tsv.tmp'), os.path.join(verso, 'indice.tsv'))
    return len(righe)


def scarica(url, destinazione, tentativi=4, attesa=10):
    richiesta = urllib.request.Request(url, headers={'User-Agent': 'stirps-ricostruzione/1.0'})
    for n in range(1, tentativi + 1):
        try:
            with urllib.request.urlopen(richiesta, timeout=120) as r, open(destinazione, 'wb') as f:
                shutil.copyfileobj(r, f)
            return
        except OSError:                                 # anche URLError e i tempi scaduti
            if n == tentativi:
                raise
            time.sleep(attesa)


def prendi(lavori, risultati, da):
    """Scarica i pesi che qui mancano e che l'indice ha, ciascuno controllato con la sua impronta e messo al suo posto solo
    quando è intero. (presi, già qui, che non ci sono nemmeno là)."""
    da, tutti = da.rstrip('/'), servono(lavori)
    if all(os.path.exists(os.path.join(risultati, p)) for p in tutti):
        return 0, len(tutti), []                                            # non serve nemmeno chiedere l'indice
    os.makedirs(risultati, exist_ok=True)
    indice = os.path.join(risultati, 'indice_pesi.tmp')
    scarica(f'{da}/indice.tsv', indice, tentativi=20, attesa=30)            # l'altro pod può partire dopo di questo
    with open(indice, encoding='utf-8') as f:
        la = {p: h for h, _, p in (r.rstrip('\n').split('\t') for r in f)}
    os.remove(indice)
    presi = qui = 0
    mancano = []
    for p in tutti:
        finale = os.path.join(risultati, p)
        if os.path.exists(finale):
            qui += 1
        elif p not in la:
            mancano.append(p)
        else:
            os.makedirs(os.path.dirname(finale), exist_ok=True)
            scarica(f'{da}/{p}', finale + '.tmp')
            if impronta(finale + '.tmp') != la[p]:
                os.remove(finale + '.tmp')
                raise SystemExit(f'{p}: l’impronta non corrisponde, mi fermo')
            os.replace(finale + '.tmp', finale)
            presi += 1
    return presi, qui, mancano


def main():
    p = argparse.ArgumentParser()
    p.add_argument('azione', choices=('consegna', 'prendi'))
    p.add_argument('lavori', nargs='+')
    p.add_argument('--verso')
    p.add_argument('--da')
    p.add_argument('--risultati', default=os.path.join(RADICE, 'risultati'))
    a = p.parse_args()
    if a.azione == 'consegna':
        if not a.verso:
            p.error('serve --verso')
        n = consegna(a.lavori, a.risultati, a.verso)
        print(f'{n} pesi in {a.verso}')
        sys.exit(0 if n else 1)
    if not a.da:
        p.error('serve --da')
    presi, qui, mancano = prendi(a.lavori, a.risultati, a.da)
    print(f'pesi presi {presi}, già qui {qui}' + (f'; {len(mancano)} non ci sono nemmeno là, per esempio {mancano[0]}' if mancano else ''))


if __name__ == '__main__':
    main()
