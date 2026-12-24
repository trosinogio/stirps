"""Quando il sistema è sicuro, ha ragione? (descrittivo: non entra in nessuna scelta)
Per ogni gruppo di un sistema riclassificato: la forma scelta (con le candidate e il peso scritti da «concludi»), quattro
segni di sicurezza (la log-probabilità della forma scelta, il distacco dalla migliore delle altre candidate, la quota di
figlie ridate, la log-probabilità delle figlie vere), una regressione logistica stimata sullo SVILUPPO e misurata sulla
PROVA. Accanto alle giuste conta anche quelle quasi giuste: per il latino le forme regolari del latino tardo
(latino_tardo.py), per l'indoeuropeo quelle uguali a meno dell'accento e di quale laringale.
uso: python analisi/affidabilita.py <risultati> <banco/divisione> <sistema> [...]     (l'indoeuropeo: pie/pieghe)"""
import csv, glob, gzip, json, os, sys
from collections import defaultdict
import numpy as np
from latino_tardo import schema

R, BD = sys.argv[1], sys.argv[2]
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from ricostruzione import dati as banchi, indoeuropeo  # noqa: E402

BANCO, _, DIVISIONE = BD.partition('/')
DIVISIONI = [f'piega{k}' for k in range(indoeuropeo.PIEGHE)] if BANCO == 'pie' else [DIVISIONE]
oro, segmenti = {}, {}
for d in DIVISIONI:
    serie = banchi.leggi(os.path.join(RADICE, 'dati'), BANCO, d)[1]
    oro[d] = {p: {s.chiave: ' '.join(s.proto) for s in serie if s.parte == p} for p in ('dev', 'test')}
    segmenti.update({s.chiave: sum(len(f) + 1 for f in s.figlie.values()) for s in serie if s.parte in ('dev', 'test')})
QUASI = {'latino': lambda o: (lambda f, q=schema(o): bool(q.match(f.replace(' ', '')))),
         'pie': lambda o: (lambda f, q=indoeuropeo.lasca(o.split(' ')): indoeuropeo.lasca(f.split(' ')) == q)}.get(BANCO)


def leggi(p, probabilita):
    """{chiave: [(posto, punteggio, log-probabilità, quota di figlie ridate, log-probabilità delle figlie, segmenti)]}; quella
    delle figlie per segmento con il criterio «~p», che la usa, e per figlia con l'altro (come nel rapporto della fase 4)."""
    out = defaultdict(list)
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        for x in f:
            k, posto, n, lp, g, a, lpr, seg = x.rstrip('\n').split('\t')
            out[k].append((int(posto), float(n), float(lp), int(g) / int(a), float(lpr) / (segmenti[k] if probabilita else int(a)), seg))
    return {k: sorted(v) for k, v in out.items()}


def segni(v, b, w, probabilita):
    """(forma scelta, [log-probabilità, distacco, quota di figlie ridate, log-probabilità delle figlie vere])"""
    if not v:
        return '', [-30., 0., 0., -30.]
    voti = sorted(((x[1] + w * x[4 if probabilita else 3], -x[0]), x) for x in v[:b])[::-1]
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
    probabilita, nome = sistema.endswith('~p'), sistema.removesuffix('~p')
    cartelle = [(v, os.path.dirname(f)) for v in DIVISIONI
                for f in sorted(glob.glob(os.path.join(R, BANCO, v, 'insiemi', glob.escape(nome), '*', 'griglia.json')))]
    tutti_p, tutti_y, brier, base, tarde, coppie = [], [], [], [], [], set()
    for divisione, d in cartelle:
        fine = glob.glob(os.path.join(glob.escape(d), 'fascio*[0-9]' + ('-p' if probabilita else ''), 'risultati.json'))[0]
        fine = json.load(open(fine, encoding='utf-8'))
        b, w = fine['candidate'], fine['peso']
        coppie.add((b, round(w, 3)))
        dati = {}
        for parte in ('dev', 'test'):
            rr = leggi(os.path.join(d, f'riflessi_{parte}.tsv.gz'), probabilita)
            X, y = [], []
            for k, o in sorted(oro[divisione][parte].items()):
                forma, s = segni(rr.get(k), b, w, probabilita)
                X.append(s)
                y.append(forma == o)
                if parte == 'test' and QUASI:
                    tarde.append(QUASI(o)(forma))
            dati[parte] = np.array(X), np.array(y, float)
        p = logistica(*dati['dev'])(dati['test'][0])
        tutti_p.append(p)
        tutti_y.append(dati['test'][1])
        brier.append(((p - dati['test'][1]) ** 2).mean())
        base.append(((dati['dev'][1].mean() - dati['test'][1]) ** 2).mean())
    P, Y = np.concatenate(tutti_p), np.concatenate(tutti_y)
    T = np.array(tarde, float) if QUASI else None
    print(f'\n{sistema}: {len(cartelle)} gruppi, candidate e peso {sorted(coppie)}, prova {100 * Y.mean():.2f}%; Brier '
          f'{np.mean(brier):.3f} (senza segni {np.mean(base):.3f})')
    fasce = [(0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)]
    for a, z in fasce:
        q = (P >= a) & (P < z)
        if q.sum():
            print(f'  sicurezza {100 * a:3.0f}–{100 * min(z, 1):3.0f}%: {100 * q.mean():5.1f}% delle parole, attesa {100 * P[q].mean():5.1f}%, '
                  f'giuste {100 * Y[q].mean():5.1f}%' + (f', con le quasi giuste {100 * T[q].mean():5.1f}%' if QUASI else ''))
    # la quota di parole, dalla più sicura in giù, per cui le giuste restano almeno il 90, 80, 70 e 60%
    ordine = np.argsort(-P)
    giuste = np.cumsum(Y[ordine]) / np.arange(1, len(Y) + 1)
    for t in (.9, .8, .7, .6):
        n = np.flatnonzero(giuste >= t)
        print(f'  le più sicure con almeno il {100 * t:.0f}% di giuste: il {100 * (n[-1] + 1) / len(Y) if len(n) else 0:.1f}% delle parole')
