"""La lettura delle parole figlie indoeuropee (`dati/letture_pie.tsv`) e quanto pesano sul modello quelle non regolari.

Nove letture separate di Claude hanno dato un codice a ogni figlia, con le note di Wiktionary della sua catena e senza vedere
né la forma attesa dal modello né i suoi risultati: R regolare; F un'altra forma della stessa parola (grado, caso, tema); A
rifatta per analogia o incrocio, o con un esito irregolare; D derivata o composta; S figlia di un'altra protoforma; P
prestito; T trascrizione che non si può usare; I etimologia incerta. Chi non ha codice non è stato letto (18 parole).
Non sono il giudizio di un linguista: le segnalazioni più gravi (colonna `scheda`) aspettano il suo.

Descrittivo: non entra in nessuna scelta dei blocchi già fatti. Stampa i codici, l'esattezza per quota di figlie non
regolari, e quanto vale un ramo in più secondo che abbia o no una figlia regolare (minimi quadrati, con la lunghezza della
parola, riestraendo le famiglie).

uso: python analisi/letture.py <risultati> <sistema> [...]"""
import collections
import csv
import os
import random
import statistics
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analisi import limiti  # noqa: E402

FASCE = (('nessuna', 0, 0), ('fino a un terzo', 0, 1 / 3), ('da un terzo a metà', 1 / 3, 1 / 2), ('più di metà', 1 / 2, 1))


def leggi():
    """{chiave: [(ramo, codice), ...]}; il codice è vuoto se la figlia non è stata letta."""
    d = collections.defaultdict(list)
    with open(os.path.join(limiti.RADICE, 'dati', 'letture_pie.tsv'), encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            d[r['chiave']].append((r['ramo'], r['codice']))
    return d


def quota(figlie):
    return sum(c != 'R' for _, c in figlie) / len(figlie)


def rami(figlie):
    """Quanti rami hanno almeno una figlia regolare, e quanti nessuna."""
    tutti, regolari = {r for r, _ in figlie}, {r for r, c in figlie if c == 'R'}
    return len(regolari), len(tutti - regolari)


def fascia(q):
    return next(n for n, da, a in FASCE if (q == 0 if a == 0 else da < q <= a))


def pendenze(kk, esatte, letture, serie):
    x = np.array([[1, *rami(letture[k]), len(serie[k][1])] for k in kk], float)
    return 100 * np.linalg.lstsq(x, np.array([esatte[k] for k in kk]), rcond=None)[0]


def main(risultati, sistemi):
    letture, serie = leggi(), limiti.leggi_serie('pie')
    conto = collections.Counter(c or 'non lette' for v in letture.values() for _, c in v)
    print('figlie:', ', '.join(f'{c} {n}' for c, n in conto.most_common()))
    for s in sistemi:
        prove = collections.defaultdict(list)
        for k, p in limiti.previsioni(limiti.file_di(risultati, 'pie', s)):
            prove[k].append(p == serie[k][1])
        esatte = {k: statistics.mean(v) for k, v in prove.items() if all(c for _, c in letture[k])}
        gruppi, famiglie = collections.defaultdict(list), collections.defaultdict(list)
        for k in sorted(esatte):
            gruppi[fascia(quota(letture[k]))].append(esatte[k])
            famiglie[serie[k][0]].append(k)
        print(f'{s}, {len(esatte)} parole lette per intero. Esatte per quota di figlie non regolari: '
              + ', '.join(f'{n} {100 * statistics.mean(gruppi[n]):.1f}% ({len(gruppi[n])})' for n, _, _ in FASCE if gruppi[n]))
        caso, elenco = random.Random(2), sorted(famiglie.values())
        b = np.array([pendenze([k for f in caso.choices(elenco, k=len(elenco)) for k in f], esatte, letture, serie)
                      for _ in range(1000)])
        centro, (basso, alto) = pendenze(sorted(esatte), esatte, letture, serie), np.percentile(b, [2.5, 97.5], axis=0)
        for i, n in ((1, 'un ramo in più con una figlia regolare'), (2, 'un ramo in più senza figlie regolari')):
            print(f'   {n}: {centro[i]:+.1f} punti, da {basso[i]:+.1f} a {alto[i]:+.1f}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
