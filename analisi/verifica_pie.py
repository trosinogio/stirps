"""Controllo indipendente dell'indoeuropeo a rotazione (blocco 6): non importa niente dal progetto e rifà tutto dai file
grezzi. Le parole di ogni piega dal banco, l'esattezza e la distanza da ogni file di previsioni, candidate e peso dei sistemi
riclassificati dagli ottimi sullo sviluppo (con la quota di figlie ridate e con la loro probabilità, «~p»), le cinque pieghe
messe insieme, e i confronti fissati nelle regole. Le statistiche sono di SciPy, che il progetto non usa.
uso: python analisi/verifica_pie.py <cartella dei risultati, dopo «concludi»>"""
import csv
import glob
import gzip
import json
import math
import os
import sys
from collections import defaultdict

import numpy as np
from scipy import stats

R = os.path.join(sys.argv[1], 'pie')
BANCO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dati', 'pie.tsv')
PIEGHE = 5
PROPOSTA = 'pie_gru_x1+pie_gru2_x1+pie_trans_x1'
PESI_P = [(b, w) for b in (2, 4, 6, 8, 10) for w in (.25, .5, .75, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8)]


def leggi_oro():
    """{blocco: {chiave: (protoforma, famiglia, segmenti delle figlie attestate con la fine di ognuna)}} delle parole di prova"""
    oro = defaultdict(dict)
    with open(BANCO, encoding='utf-8', newline='') as f:
        righe = csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        attestate = [c for c in righe.fieldnames[7:] if not c.endswith('-pro')]
        for r in righe:
            if r['tipo'] == 'prova':
                seg = sum(len(r[c].split(' ')) + 1 for c in attestate if r[c] != '-')
                oro[r['blocco']][r['chiave']] = (r['protoforma'], r['famiglia'], seg)
    return oro


ORO = leggi_oro()


def distanza(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1):
            q.append(min(p[j] + 1, q[-1] + 1, p[j - 1] + (x != y)))
        p = q
    return p[-1]


def previsioni(p):
    with open(p, encoding='utf-8') as f:
        return dict((x.rstrip('\n').split('\t') + [''])[:2] for x in f)


def candidate(p):
    out = defaultdict(list)
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        for x in f:
            k, posto, n, _, g, a, lp, seg = x.rstrip('\n').split('\t')
            out[k].append((int(posto), float(n), int(g) / int(a), float(lp), seg))
    return {k: sorted(v) for k, v in out.items()}


def scelta(v, b, w, seg):
    if not v:
        return ''
    return max(v[:b], key=lambda x: (x[1] + w * (x[2] if seg is None else x[3] / seg), -x[0]))[4]


def riclassificato(nome, prob):
    """{gruppo: {chiave: forma}} sulle cinque pieghe, con candidate e peso rifatti; e quante previsioni sono diverse."""
    fuori, diverse, scelti = defaultdict(dict), 0, []
    for k in range(PIEGHE):
        cartelle = sorted(glob.glob(os.path.join(R, f'piega{k}', 'insiemi', glob.escape(nome), 'semi*')))
        dev = [candidate(os.path.join(d, 'riflessi_dev.tsv.gz')) for d in cartelle]
        coppie = PESI_P if prob else [(x[0], x[1]) for x in json.load(open(os.path.join(cartelle[0], 'griglia.json')))['griglia']]
        ott = []
        for r in dev:
            voti = [(sum(scelta(r.get(c), b, w, o[2] if prob else None) == o[0] for c, o in ORO['D'].items()), -b, -w) for b, w in coppie]
            m = max(voti)
            ott.append((-m[1], -m[2]))
        b = math.floor(sum(x[0] for x in ott) / len(ott) + 0.5 + 1e-9)
        w = sum(x[1] for x in ott) / len(ott)
        scelti.append((b, round(w, 3)))
        for d in cartelle:
            rr = candidate(os.path.join(d, 'riflessi_test.tsv.gz'))
            qui = {c: scelta(rr.get(c), b, w, o[2] if prob else None) for c, o in ORO[str(k)].items()}
            loro = previsioni(os.path.join(d, 'fascio10' + ('-p' if prob else ''), 'previsioni_test.tsv'))
            diverse += sum(qui[c] != loro.get(c, '') for c in qui)
            fuori[os.path.basename(d)].update(qui)
    return dict(fuori), diverse, scelti


def diretto(nome, insieme):
    """{gruppo: {chiave: forma}} dalle previsioni di un allenamento (decodifica avida) o di un insieme (fascio 10)."""
    fuori = defaultdict(dict)
    for k in range(PIEGHE):
        dove = os.path.join('insiemi', glob.escape(nome), 'semi*', 'fascio10') if insieme else os.path.join(nome, 'seme*')
        for f in sorted(glob.glob(os.path.join(R, f'piega{k}', dove, 'previsioni_test.tsv'))):
            gruppo = f.split(os.sep)[-3 if insieme else -2].replace('semi', '').replace('seme', '')
            p = previsioni(f)
            fuori[gruppo].update({c: p.get(c, '') for c in ORO[str(k)]})
    return dict(fuori)


def esatte(gruppo):
    return {c: gruppo[c] == ORO[str(k)][c][0] for k in range(PIEGHE) for c in ORO[str(k)]}


def riga(nome, gruppi):
    n = sum(len(ORO[str(k)]) for k in range(PIEGHE))
    acc = [100 * sum(esatte(g).values()) / n for g in gruppi.values()]
    ted = [sum(distanza(ORO[str(k)][c][0].split(), g[c].split()) for k in range(PIEGHE) for c in ORO[str(k)]) / n for g in gruppi.values()]
    sd = np.std(acc, ddof=1) if len(acc) > 1 else 0
    print(f'{nome}: {len(acc)} gruppi, ACC {np.mean(acc):.2f}% ± {sd:.2f}, TED {np.mean(ted):.3f}')
    return acc


def confronto(titolo, a, b, appaiato=True, giri=20000):
    n = [100 * np.mean(list(esatte(g).values())) for _, g in sorted(a.items())], [100 * np.mean(list(esatte(g).values())) for _, g in sorted(b.items())]
    t = stats.ttest_rel(*n) if appaiato else stats.ttest_ind(*n, equal_var=False)
    ea, eb = [esatte(g) for g in a.values()], [esatte(g) for g in b.values()]
    chiavi = sorted(ea[0])
    d = np.array([np.mean([x[c] for x in ea]) - np.mean([x[c] for x in eb]) for c in chiavi])
    fam = {c: o[1] for k in range(PIEGHE) for c, o in ORO[str(k)].items()}
    nomi = {f: i for i, f in enumerate(sorted(set(fam.values())))}
    idx = np.array([nomi[fam[c]] for c in chiavi])
    somme, numeri = np.bincount(idx, d), np.bincount(idx)
    est = np.random.default_rng(20261224).integers(0, len(nomi), (giri, len(nomi)))
    m = somme[est].sum(1) / numeri[est].sum(1)
    basso, alto = 100 * np.quantile(m, [.025, .975])
    print(f'{titolo}: {np.mean(n[0]) - np.mean(n[1]):+.2f} punti; t {t.statistic:.2f}, p {t.pvalue:.2g}; famiglie da {basso:+.2f} a {alto:+.2f}; '
          f'{"conta" if t.pvalue < .05 and (basso > 0 or alto < 0) else "non conta"}')


if __name__ == '__main__':
    print('parole di prova per piega', [len(ORO[str(k)]) for k in range(PIEGHE)], 'di sviluppo', len(ORO['D']))
    sistemi = {}
    for nome in ('gru_lu', 'pie_gru', 'pie_gru2', 'pie_trans', 'pie_gru_senza', 'byt5_base'):
        g = diretto(nome, False)
        if g:
            sistemi[nome] = g
            riga(nome, g)
    for nome in sorted({os.path.basename(d) for d in glob.glob(os.path.join(R, 'piega0', 'insiemi', '*'))}):
        if nome.endswith('riflessi'):
            for prob in (False, True):
                g, diverse, scelti = riclassificato(nome, prob)
                sistemi[nome + ('~p' if prob else '')] = g
                riga(nome + ('~p' if prob else ''), g)
                print(f'   candidate e peso {scelti}; previsioni diverse dal progetto: {diverse}')
        else:
            sistemi[nome] = diretto(nome, True)
            riga(nome, sistemi[nome])
    p = PROPOSTA + '+pie_riflessi~p'
    print()
    confronto('(1) la proposta contro il punto di partenza', sistemi[p], sistemi['gru_lu'])
    if 'byt5_base' in sistemi:
        confronto('(2) la proposta contro ByT5', sistemi[p], sistemi['byt5_base'], appaiato=False)
    confronto('(3) lo stesso GRU con tutti i dati', sistemi['pie_gru'], sistemi['gru_lu'])
    confronto('(4) le serie d’aiuto', sistemi['pie_gru'], sistemi['pie_gru_senza'])
    confronto('(5) i riflessi', sistemi[p], sistemi[PROPOSTA])
