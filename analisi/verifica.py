"""Controllo indipendente dei risultati su WikiHan e sul latino: non importa niente dal progetto e rifà tutto dai file
grezzi (le forme giuste, le previsioni, le candidate con i riflessi), compresi b e w dei sistemi riclassificati (con la
quota di figlie ridate, e dove c'è con la loro probabilità, «~p»), le gare e i confronti appaiati dei blocchi 4 e 6a. Le statistiche sono di SciPy, che il progetto non usa.
uso: python analisi/verifica.py <cartella dei risultati, dal ramo risultati-gpu>"""
import csv, glob, gzip, hashlib, json, math, os, random, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy import stats

R = sys.argv[1]
DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dati')
BANCHI = {('wikihan', 'ufficiale'): ('wikihan.tsv', 'divisione'), ('latino', 'famiglia'): ('latino.tsv', 'div_famiglia')}
FUORI = {'chiave', 'famiglia', 'divisione', 'div_famiglia', 'div_casuale', 'protoforma'}


def leggi_oro(file, colonna):
    """{parte: {chiave: (protoforma, figlie attestate, famiglia, segmenti delle figlie con la fine)}}"""
    out = {'dev': {}, 'test': {}, 'train': {}}
    with open(os.path.join(DATI, file), encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            out[r[colonna]][r['chiave']] = (r['protoforma'], sum(r[c] != '-' for c in r if c not in FUORI),
                                            r.get('famiglia') or r['chiave'],
                                            sum(len(r[c].split(' ')) + 1 for c in r if c not in FUORI and r[c] != '-'))
    return out


ORO = {k: leggi_oro(*v) for k, v in BANCHI.items()}


def lev(a, b):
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


def misure(oro, prev):
    """(ACC, TED media, {chiave: esatta})"""
    esatte = {k: prev.get(k, '') == v[0] for k, v in oro.items()}
    ted = sum(0 if esatte[k] else lev(v[0].split(), prev.get(k, '').split()) for k, v in oro.items()) / len(oro)
    return sum(esatte.values()) / len(oro), ted, esatte


def controlla(file):
    """Un risultati.json con le sue previsioni: rifà ACC e TED e li confronta."""
    d, r = os.path.dirname(file), json.load(open(file, encoding='utf-8'))
    b = (r['banco'], r['divisione'])
    if b not in ORO or (r.get('conf') or {}).get('compito') == 'riflessi':
        return None
    e = {'banco': b, 'file': file, 'diverso': 0, 'nome': r['conf']['nome'] if 'conf' in r else r['tipo'],
         'fascio': r.get('fascio', 1), 'semi': (r['seme'],) if 'conf' in r else
         tuple(sorted({s for _, s in (r.get('base') or r)['membri']})), 'epoca': r.get('epoca_migliore'),
         'n_modelli': 1 if 'conf' in r else len(r['membri'])}
    for p in ('dev', 'test'):
        acc, ted, esatte = misure(ORO[b][p], previsioni(os.path.join(d, f'previsioni_{p}.tsv')))
        e[p], e[p + '_ted'], e[p + '_esatte'] = acc, ted, esatte
        e['diverso'] += abs(acc - r['misure'][p]['ACC']) > 1e-9 or abs(ted - r['misure'][p]['TED']) > 1e-6
    e['incrociato_json'] = r.get('sviluppo_incrociato')
    e['bw_json'] = (r['candidate'], r['peso']) if 'candidate' in r else None
    return e


def leggi_riflessi(p):
    out = defaultdict(list)
    with gzip.open(p, 'rt', encoding='utf-8') as f:
        for x in f:
            k, posto, n, _, g, a, lp, seg = x.rstrip('\n').split('\t')
            out[k].append((int(posto), float(n), int(g), int(a), float(lp), seg))
    return {k: sorted(v) for k, v in out.items()}


def scelta(v, b, w, seg=None):
    """La candidata scelta: con la quota di figlie ridate o, se seg (i segmenti delle figlie) c'è, con la probabilità."""
    if not v:
        return ''
    return max(v[:b], key=lambda x: (x[1] + w * (x[2] / x[3] if seg is None else x[4] / seg), -x[0]))[5]


def ottimo(v, oro, chiavi, coppie, prob):
    """(b, w) con l'esattezza più alta sulle chiavi; a pari esattezza b e poi w più piccoli."""
    voti = [(sum(scelta(v.get(k), b, w, oro[k][3] if prob else None) == oro[k][0] for k in chiavi), -b, -w) for b, w in coppie]
    m = max(voti)
    return -m[1], -m[2]


def media(oo):
    return math.floor(sum(o[0] for o in oo) / len(oo) + 0.5 + 1e-9), sum(o[1] for o in oo) / len(oo)


def riclassificato(arg):
    """Un sistema riclassificato, dalle candidate con i riflessi: b e w, sviluppo, sviluppo incrociato e prova."""
    (b, nome, prob), cartelle = arg
    oro, rr, griglie = ORO[b], [], []
    for d in cartelle:
        g = json.load(open(os.path.join(d, 'griglia.json'), encoding='utf-8'))
        rr.append({p: leggi_riflessi(os.path.join(d, f'riflessi_{p}.tsv.gz')) for p in ('dev', 'test')})
        griglie.append(g)
    coppie = [(x[0], x[1]) for x in griglie[0]['griglia']]
    fascio = f'fascio{griglie[0]["fascio"]}' + ('-p' if prob else '')
    if prob:
        coppie = [(c, w) for c in (2, 4, 6, 8, 10) for w in (.25, .5, .75, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8)]
    ott = [ottimo(r['dev'], oro['dev'], oro['dev'], coppie, prob) for r in rr]
    suoi = [json.load(open(os.path.join(d, fascio, 'risultati.json')))['ottimo'] if prob else g['ottimo'] for d, g in zip(cartelle, griglie)]
    diversi = sum(tuple(g[:2]) != o for g, o in zip(suoi, ott))
    bb, ww = media(ott)
    meta = {k: hashlib.sha256(v[2].encode()).digest()[0] < 128 for k, v in oro['dev'].items()}
    giuste = [0] * len(rr)
    for lato in (True, False):
        qui, la = [k for k in meta if meta[k] == lato], [k for k in meta if meta[k] != lato]
        bm, wm = media([ottimo(r['dev'], oro['dev'], qui, coppie, prob) for r in rr])
        for i, r in enumerate(rr):
            giuste[i] += sum(scelta(r['dev'].get(k), bm, wm, oro['dev'][k][3] if prob else None) == oro['dev'][k][0] for k in la)
    out = {'banco': b, 'nome': nome + ('~p' if prob else ''), 'b': bb, 'w': ww, 'ottimi_diversi': diversi, 'gruppi': []}
    for i, (d, g, r) in enumerate(zip(cartelle, griglie, rr)):
        e = {'semi': tuple(sorted({s for _, s in g['base']['membri']})), 'incrociato': giuste[i] / len(oro['dev']), 'd': d}
        for p in ('dev', 'test'):
            prev = {k: scelta(r[p].get(k), bb, ww, oro[p][k][3] if prob else None) for k in oro[p]}
            e[p], e[p + '_ted'], e[p + '_esatte'] = misure(oro[p], prev)
            f = os.path.join(d, fascio, f'previsioni_{p}.tsv')
            if os.path.exists(f):
                scr = previsioni(f)
                e[p + '_diverse'] = sum(prev[k] != scr.get(k, '') for k in oro[p])
            primo = {k: (r[p].get(k) or [(0, 0, 0, 1, 0, '')])[0][5] for k in oro[p]}
            e[p + '_corrette'] = sum(prev[k] == oro[p][k][0] != primo[k] for k in oro[p])
            e[p + '_rotte'] = sum(primo[k] == oro[p][k][0] != prev[k] for k in oro[p])
            e[p + '_top10'] = sum(oro[p][k][0] in [x[5] for x in r[p].get(k, [])[:10]] for k in oro[p]) / len(oro[p])
            caso, mis = random.Random(0), {}                        # controllo: i riflessi rimescolati dentro la serie
            for k, v in r[p].items():
                hh = [(x[2], x[4]) for x in v]
                caso.shuffle(hh)
                mis[k] = [x[:2] + (h[0], x[3], h[1], x[5]) for x, h in zip(v, hh)]
            e[p + '_rimescolati'] = sum(scelta(mis.get(k), bb, ww, oro[p][k][3] if prob else None) == oro[p][k][0]
                                        for k in oro[p]) / len(oro[p])
        out['gruppi'].append(e)
    return out


def ms(v):
    return 100 * np.mean(v), 100 * (np.std(v, ddof=1) if len(v) > 1 else 0)


def famiglie(a, b, oro, giri=20000, seme=1):
    """Il bootstrap delle famiglie: a e b sono liste di {chiave: esatta}; (differenza, basso, alto, p a due code)."""
    ch = sorted(oro)
    d = np.array([np.mean([x[k] for x in a]) - np.mean([x[k] for x in b]) for k in ch])
    nomi = {f: i for i, f in enumerate(sorted({oro[k][2] for k in ch}))}
    idx = np.array([nomi[oro[k][2]] for k in ch])
    somme, numeri = np.bincount(idx, d), np.bincount(idx)
    g = np.random.default_rng(seme)
    est = g.integers(0, len(nomi), (giri, len(nomi)))
    m = somme[est].sum(1) / numeri[est].sum(1)
    p = 2 * min((np.sum(m <= 0) + 1) / (giri + 1), (np.sum(m >= 0) + 1) / (giri + 1))
    return 100 * d.mean(), *(100 * np.quantile(m, [0.025, 0.975])), min(1, p)


if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex:
        ee = [e for e in ex.map(controlla, sorted(glob.glob(os.path.join(R, '**', 'risultati.json'), recursive=True)), chunksize=8) if e]
        sistemi = defaultdict(list)
        for g in sorted(glob.glob(os.path.join(R, '**', 'griglia.json'), recursive=True)):
            q = json.load(open(g, encoding='utf-8'))
            if (q['banco'], q['divisione']) not in ORO:
                continue
            sistemi[((q['banco'], q['divisione']), q['tipo'], False)].append(os.path.dirname(g))
            if os.path.isdir(os.path.join(os.path.dirname(g), f'fascio{q["fascio"]}-p')):
                sistemi[((q['banco'], q['divisione']), q['tipo'], True)].append(os.path.dirname(g))
        ric = list(ex.map(riclassificato, sorted(sistemi.items())))
    print(f'{len(ee)} risultati con le loro previsioni: {sum(bool(e["diverso"]) for e in ee)} con ACC o TED diverse dalle mie')
    tutti = defaultdict(list)
    for e in ee:
        if e['bw_json'] is None:
            tutti[(e['banco'], e['nome'], e['fascio'])].append(e)
    for r in ric:
        gg = r['gruppi']
        print(f"{r['banco'][0]} {r['nome']}: {len(gg)} gruppi, b {r['b']} w {r['w']:.4f}; ottimi diversi {r['ottimi_diversi']}; "
              f"previsioni diverse dal progetto {sum(e.get(p + '_diverse', 0) for e in gg for p in ('dev', 'test'))}"
              f"{'' if all('test_diverse' in e for e in gg) else ' (concludi non ancora fatto per tutti)'}")
        tutti[(r['banco'], r['nome'], 10)] = gg
    print()
    for (b, nome, k), v in sorted(tutti.items(), key=lambda x: (x[0][0], x[0][2], len(x[0][1]), x[0][1])):
        d, t = ms([e['dev'] for e in v]), ms([e['test'] for e in v])
        testo = (f"{b[0]:8s} fascio {k:2d} n {len(v):3d}  sviluppo {d[0]:.2f}  prova {t[0]:.2f} ± {t[1]:.2f}  TED "
                 f"{np.mean([e['test_ted'] for e in v]):.3f}")
        if 'incrociato' in v[0]:
            testo += (f"  incrociato {ms([e['incrociato'] for e in v])[0]:.2f}  corrette {np.mean([e['test_corrette'] for e in v]):.1f} "
                      f"rotte {np.mean([e['test_rotte'] for e in v]):.1f}  nelle dieci {ms([e['test_top10'] for e in v])[0]:.1f}  "
                      f"rimescolati {ms([e['test_rimescolati'] for e in v])[0]:.2f}")
        print(testo, ' ', nome)

    def prova(b, nome, k=10): return [e['test'] for e in sorted(tutti.get((b, nome, k), []), key=lambda e: e['semi'])]
    def appaia(b, x, y, titolo):
        a, c = ({e['semi']: e['test'] for e in tutti.get((b, n, 10), [])} for n in (x, y))
        s = sorted(set(a) & set(c))
        if len(s) > 1:
            d = [a[i] - c[i] for i in s]
            t = stats.ttest_1samp(d, 0)
            print(f"  {titolo}: {len(s)} gruppi, {100 * np.mean([a[i] for i in s]):.2f} contro {100 * np.mean([c[i] for i in s]):.2f}, "
                  f"{100 * np.mean(d):+.2f} punti, t {t.statistic:.2f}, p {t.pvalue:.2g}")
    W, L = ('wikihan', 'ufficiale'), ('latino', 'famiglia')
    print('\nWikiHan, un modello solo:')
    for nome, k in (('dpd_trans_pi', 1), ('dpd_trans_pi_x1', 10), ('dpd_trans_pi_x1+dpd_trans_pi', 10)):
        v = prova(W, nome, k)
        for chi, m, s, n in (('57,63 (1,22 per prudenza)', .5763, .0122, 10), ('57,63 (0,77, la loro vera)', .5763, .0077, 10), ('58,58', .5858, .0070, 20)):
            if len(v) > 1:
                t = stats.ttest_ind_from_stats(np.mean(v), np.std(v, ddof=1), len(v), m, s, n, equal_var=False)
                print(f"  {nome} fascio {k} ({100 * np.mean(v):.2f}, n {len(v)}) contro {chi}: {100 * (np.mean(v) - m):+.2f}, t {t.statistic:.2f}, p {t.pvalue:.2g}")
    T = 'transformer_kim_x{0}+gru_lu_x{0}'
    appaia(W, 'dpd_trans_pi_x1+dpd_trans_pi', 'dpd_trans_pi_x1', 'il DPD riclassificato da sé')
    appaia(W, T.format(1) + '+dpd_trans_pi_x1+riflessi_jambu', T.format(1) + '+riflessi_jambu', 'un DPD in più nella terna')
    appaia(W, T.format(5) + '+dpd_trans_pi_x5+riflessi_jambu', T.format(5) + '+riflessi_jambu', 'cinque DPD in più')
    for nome in ('dpd_trans_pi_x1+dpd_trans_pi', 'gru_lu_x1+riflessi_jambu', T.format(1) + '+dpd_trans_pi_x1+riflessi_jambu',
                 T.format(5) + '+riflessi_jambu'):
        v = prova(W, nome + '~p')
        if len(v) > 1:
            appaia(W, nome + '~p', nome, 'blocco 6a, la probabilità contro la quota: ' + nome)
            for chi, m, s, n in (('57,63 ± 0,77', .5763, .0077, 10), ('58,58', .5858, .0070, 20)):
                t = stats.ttest_ind_from_stats(np.mean(v), np.std(v, ddof=1), len(v), m, s, n, equal_var=False)
                print(f"    contro {chi}: {100 * (np.mean(v) - m):+.2f}, t {t.statistic:.2f}, p {t.pvalue:.2g}")
    if any(b == L and k == 10 for b, _, k in tutti):
        print('\nLatino, la gara (sviluppo; dei riclassificati quello incrociato):')
        gara = []
        for (b, nome, k), v in tutti.items():
            if b == L and k == 10 and not nome.endswith('~p'):         # la gara del blocco 4
                gara.append((np.mean([e.get('incrociato', e['dev']) for e in v]), -np.mean([e['dev_ted'] for e in v]), nome, v))
        for dv, _, nome, v in sorted(gara, reverse=True, key=lambda x: x[:2]):
            print(f"  {100 * dv:.2f}  prova {ms([e['test'] for e in v])[0]:.2f} ± {ms([e['test'] for e in v])[1]:.2f}  n {len(v)}  {nome}")
        _, _, nome, v = max(gara, key=lambda x: x[:2])
        base = tutti[(L, 'gru_lu', 1)]
        x, y = [e['test'] for e in v], [e['test'] for e in base]
        t = stats.ttest_ind(x, y, equal_var=False)
        print(f"  scelto: {nome}: prova {100 * np.mean(x):.2f} contro gru_lu {100 * np.mean(y):.2f} (n {len(y)}): {100 * (np.mean(x) - np.mean(y)):+.2f}, "
              f"Welch t {t.statistic:.2f} p {t.pvalue:.2g}")
        print('  famiglie: differenza %+.2f, intervallo al 95%% da %+.2f a %+.2f, p %.2g' % famiglie([e['test_esatte'] for e in v], [e['test_esatte'] for e in base], ORO[L]['test']))
        s7 = 'lat_gru_lu_x1+lat_gru_pi_x1+lat_gru_dpd_x1+lat_gru_dpd_pi_x1+lat_trans_pi_x1+lat_trans_dpd_x1+lat_trans_dpd_pi_x1'
        appaia(L, 'lat_gru_dpd_x1+lat_gru_dpd_pi_x1+lat_trans_dpd_pi_x1', 'lat_gru_lu_x1+lat_gru_pi_x1+lat_trans_pi_x1', 'gli stessi tre con il DPD e senza')
        appaia(L, s7 + '+lat_riflessi', s7, 'la riclassificazione dei sette')
        appaia(L, s7 + '+lat_riflessi~p', s7 + '+lat_riflessi', 'blocco 6a, la probabilità contro la quota')
        v = tutti.get((L, s7 + '+lat_riflessi~p', 10))
        if v:
            t = stats.ttest_ind([e['test'] for e in v], y, equal_var=False)
            print(f"    contro gru_lu: {100 * (np.mean([e['test'] for e in v]) - np.mean(y)):+.2f}, t {t.statistic:.2f}, p {t.pvalue:.2g}")
            print('    famiglie: differenza %+.2f, intervallo al 95%% da %+.2f a %+.2f, p %.2g' % famiglie([e['test_esatte'] for e in v], [e['test_esatte'] for e in base], ORO[L]['test']))
