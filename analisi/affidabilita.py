"""Quando il sistema è sicuro, ha ragione? (descrittivo: non entra in nessuna scelta)
Per ogni gruppo di un sistema riclassificato: la forma scelta (b e w del sistema, dagli ottimi di sviluppo come in
«concludi»), quattro segni di sicurezza (la log-probabilità della forma scelta, il distacco dalla migliore delle altre
candidate, la quota di figlie ridate, la log-probabilità delle figlie vere), una regressione logistica stimata sullo
SVILUPPO e misurata sulla PROVA. Per il latino conta anche le forme regolari del latino tardo (latino_tardo.py).
uso: python analisi/affidabilita.py <risultati> <banco/divisione> <sistema> [...]"""
import csv, glob, gzip, json, math, os, sys
from collections import defaultdict
import numpy as np
from latino_tardo import schema

R, BD = sys.argv[1], sys.argv[2]
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dati')
FILE = {'wikihan/ufficiale': ('wikihan.tsv', 'divisione'), 'latino/famiglia': ('latino.tsv', 'div_famiglia')}[BD]
oro = {'dev': {}, 'test': {}}
with open(os.path.join(DATI, FILE[0]), encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
        if r[FILE[1]] in oro:
            oro[r[FILE[1]]][r['chiave']] = r['protoforma']


TARDE = {k: schema(o) for k, o in oro['test'].items()} if BD.startswith('latino') else None


def leggi(p):
    out = defaultdict(list)
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        for x in f:
            k, posto, n, lp, g, a, lpr, seg = x.rstrip('\n').split('\t')
            out[k].append((int(posto), float(n), float(lp), int(g) / int(a), float(lpr) / int(a), seg))
    return {k: sorted(v) for k, v in out.items()}


def segni(v, b, w):
    """(forma scelta, [log-probabilità, distacco, quota di figlie ridate, log-probabilità delle figlie vere])"""
    if not v:
        return '', [-30., 0., 0., -30.]
    voti = sorted(((x[1] + w * x[3], -x[0]), x) for x in v[:b])[::-1]
    x = voti[0][1]
    altri = [y[2] for y in v if y is not x]
    distacco = x[2] - max(altri) if altri else 10.
    return x[5], [x[2], distacco, x[3], x[4]]


def logistica(X, y, l2=1e-2, giri=60):
    m, s = X.mean(0), X.std(0) + 1e-9
    Z = np.c_[np.ones(len(X)), (X - m) / s]
    t = np.zeros(Z.shape[1])
    for _ in range(giri):
        p = 1 / (1 + np.exp(-Z @ t))
        g = Z.T @ (p - y) + l2 * np.r_[0, t[1:]] * len(y)
        H = (Z * (p * (1 - p))[:, None]).T @ Z + l2 * len(y) * np.diag(np.r_[0, np.ones(len(t) - 1)]) + 1e-9 * np.eye(len(t))
        t -= np.linalg.solve(H, g)
    return lambda X: 1 / (1 + np.exp(-np.c_[np.ones(len(X)), (X - m) / s] @ t))


for sistema in sys.argv[3:]:
    cartelle = sorted(os.path.dirname(f) for f in glob.glob(os.path.join(R, BD, 'insiemi', glob.escape(sistema), '*', 'griglia.json')))
    gr = [json.load(open(os.path.join(d, 'griglia.json'), encoding='utf-8')) for d in cartelle]
    b = math.floor(sum(g['ottimo'][0] for g in gr) / len(gr) + 0.5 + 1e-9)
    w = sum(g['ottimo'][1] for g in gr) / len(gr)
    tutti_p, tutti_y, brier, base, tarde = [], [], [], [], []
    for d in cartelle:
        dati = {}
        for parte in ('dev', 'test'):
            rr = leggi(os.path.join(d, f'riflessi_{parte}.tsv.gz'))
            X, y = [], []
            for k, o in sorted(oro[parte].items()):
                forma, s = segni(rr.get(k), b, w)
                X.append(s)
                y.append(forma == o)
                if parte == 'test' and TARDE:
                    tarde.append(bool(TARDE[k].match(forma.replace(' ', ''))))
            dati[parte] = np.array(X), np.array(y, float)
        p = logistica(*dati['dev'])(dati['test'][0])
        tutti_p.append(p)
        tutti_y.append(dati['test'][1])
        brier.append(((p - dati['test'][1]) ** 2).mean())
        base.append(((dati['dev'][1].mean() - dati['test'][1]) ** 2).mean())
    P, Y = np.concatenate(tutti_p), np.concatenate(tutti_y)
    T = np.array(tarde, float) if TARDE else None
    print(f'\n{sistema}: {len(cartelle)} gruppi, b {b}, w {w:.3f}, prova {100 * Y.mean():.2f}%; Brier {np.mean(brier):.3f} '
          f'(senza segni {np.mean(base):.3f})')
    fasce = [(0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)]
    for a, z in fasce:
        q = (P >= a) & (P < z)
        if q.sum():
            print(f'  sicurezza {100 * a:3.0f}–{100 * min(z, 1):3.0f}%: {100 * q.mean():5.1f}% delle parole, attesa {100 * P[q].mean():5.1f}%, '
                  f'giuste {100 * Y[q].mean():5.1f}%' + (f', con le forme tarde {100 * T[q].mean():5.1f}%' if TARDE else ''))
    # la quota di parole, dalla più sicura in giù, per cui le giuste restano almeno il 90, 80, 70 e 60%
    ordine = np.argsort(-P)
    giuste = np.cumsum(Y[ordine]) / np.arange(1, len(Y) + 1)
    for t in (.9, .8, .7, .6):
        n = np.flatnonzero(giuste >= t)
        print(f'  le più sicure con almeno il {100 * t:.0f}% di giuste: il {100 * (n[-1] + 1) / len(Y) if len(n) else 0:.1f}% delle parole')
