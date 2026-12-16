#!/usr/bin/env python3
"""La parte del discorso di ogni parola nel suo contesto, per l'analisi di un testo (analizza_testo()): un etichettatore
a modello di Markov nascosto con trigrammi di parti del discorso e un modello dei suffissi per le parole che non conosce
(lo schema di TnT, Brants 2000), allenato sulle frasi annotate dei treebank Universal Dependencies italiani.

Il modello lavora sulle parole come le vede l'analisi (della, dirlo, l'), non sulle parti in cui UD le divide: l'etichetta
di una parola composta è quella delle sue parti (della: ADP+DET). La parte del discorso sceglie poi l'omografo nel
database (voci_analisi(): da preposizione è da¹, non da² «grafia errata di dà»; la articolo non è la nota).

Riproducibile: i treebank sono fissati a un rilascio (RILASCIO), la divisione è quella di UD (train, dev, test), il
conteggio non dipende dall'ordine degli insiemi né da PYTHONHASHSEED (si ordina tutto ciò che si scrive), i pareggi
del Viterbi vanno all'etichetta con l'indice più basso, e il modello compresso non porta la data (gzip senza mtime).

La soglia (decisione di Giovanni del 16 dicembre 2026) vale sull'omografo giusto, non sulla classe grammaticale: il
modello si scrive solo se, sulla parte di prova di ciascun treebank di allenamento, l'analisi del database con le sue
etichette dà all'omografo giusto almeno SOPRA punti più dell'analisi senza contesto ed è al più DAL_TETTO punti sotto
il tetto, l'analisi con le etichette d'oro di UD (supera_soglia()). Si misura sul database, che va dato: senza, il
modello non si scrive; sotto la soglia l'analisi resta senza contesto.

    python3 apprendi_contesto.py allena PGURL [--allenamento markit,twittiro] [--modello ../lib/modelli/contesto-it.json.gz]
        [--rapporto rapporto.md] [--cache /tmp/ud]
    python3 apprendi_contesto.py misura PGURL [--modello …] [--prova isdt,markit,…]   # l'analisi del database, prima e dopo

Le licenze dei treebank sono diverse (LICENZE): il modello pubblicato si allena solo su quelli compatibili con la
CC BY-SA 4.0 dei dati del sito; gli altri servono solo a misurare.
"""
import argparse, gzip, json, math, os, re, subprocess, sys, unicodedata
from collections import Counter, defaultdict

RILASCIO = 'r2.19'
# treebank italiani di UD, con la licenza dei dati (README di ciascuno, rilascio r2.19)
LICENZE = {
    'isdt': 'CC BY-NC-SA 3.0', 'vit': 'CC BY-NC-SA 3.0', 'partut': 'CC BY-NC-SA 4.0', 'postwita': 'CC BY-NC-SA 4.0',
    'twittiro': 'CC BY-SA 4.0', 'markit': 'CC BY 4.0', 'valico': 'CC BY-SA 4.0', 'old': 'CC BY-SA 4.0',
}
NOMI = {'isdt': 'ISDT', 'vit': 'VIT', 'partut': 'ParTUT', 'postwita': 'PoSTWITA', 'twittiro': 'TWITTIRO',
        'markit': 'MarkIT', 'valico': 'Valico', 'old': 'Old'}
COMPATIBILI = ('markit', 'twittiro')     # italiano di oggi con una licenza compatibile con la CC BY-SA 4.0
# chi ha fatto i treebank (README di ciascuno): l'attribuzione che il modello porta con sé
AUTORI = {'markit': 'Teresa Paccosi, Alessio Palmero Aprosio, Sara Tonelli',
          'twittiro': 'Alessandra Teresa Cignarella, Cristina Bosco, Manuela Sanguinetti'}
SOPRA = 0.10             # l'omografo giusto con il modello: almeno 10 punti sopra l'analisi senza contesto
DAL_TETTO = 0.025        # e al più 2,5 punti sotto il tetto (le etichette d'oro di UD)
SOGLIA_CLASSE = 0.95     # la classe giusta: solo per il rapporto (era la soglia fino al 16 dicembre 2026)
SUFFISSO = 6             # lunghezza massima dei suffissi
RARE = 10                # il modello dei suffissi impara dalle parole viste al massimo tante volte
CANDIDATE = 8            # etichette tenute per una parola sconosciuta
INIZIO, FINE = '<s>', '</s>'
PAROLA = re.compile(r"^[^\W\d_]+'?$")      # la parola come la conta l'analisi (lib/parole.ts): lettere, e l'apostrofo


def chiave(forma):
    """La chiave del lessico: i numeri sono tutti uguali (UD li etichetta NUM), il resto è la forma com'è scritta."""
    forma = forma.replace('’', "'")
    return '<NUM>' if forma[:1].isdigit() else forma


# ---- i treebank ----

def scarica(nome, cache):
    d = os.path.join(cache, f'UD_Italian-{NOMI[nome]}-{RILASCIO}')
    if not os.path.isdir(d):
        subprocess.run(['git', 'clone', '-q', '--depth', '1', '--branch', RILASCIO,
                        f'https://github.com/UniversalDependencies/UD_Italian-{NOMI[nome]}', d], check=True)
    return d


def leggi_conllu(percorso):
    """Le frasi come liste di parole (forma, etichetta, lemmi, etichette delle parti): una parola composta di UD
    (3-4 della = di + la) è una parola sola, con le etichette delle parti unite (ADP+DET)."""
    frasi, frase, composta = [], [], None
    with open(percorso, encoding='utf-8') as f:
        for riga in f:
            riga = riga.rstrip('\n')
            if not riga:
                if frase:
                    frasi.append(frase)
                frase, composta = [], None
                continue
            if riga.startswith('#'):
                continue
            c = riga.split('\t')
            if '.' in c[0]:
                continue
            if '-' in c[0]:
                a, b = map(int, c[0].split('-'))
                composta = {'fine': b, 'forma': c[1], 'parti': []}
                continue
            if composta and int(c[0]) <= composta['fine']:
                composta['parti'].append((c[2], c[3]))
                if int(c[0]) == composta['fine']:
                    frase.append((composta['forma'], '+'.join(p[1] for p in composta['parti']),
                                  tuple(p[0] for p in composta['parti']), tuple(p[1] for p in composta['parti'])))
                    composta = None
                continue
            frase.append((c[1], c[3], (c[2],), (c[3],)))
    if frase:
        frasi.append(frase)
    return frasi


def corpus(nomi, parte, cache):
    out = []
    for n in nomi:
        d = scarica(n, cache)
        f = [x for x in sorted(os.listdir(d)) if x.endswith(f'-ud-{parte}.conllu')]
        for x in f:
            out += leggi_conllu(os.path.join(d, x))
    return out


# ---- il modello ----

def allena(frasi):
    """I conteggi del modello (TnT): unigrammi, bigrammi e trigrammi delle etichette, le parole per etichetta, e i
    suffissi delle parole rare; le λ dell'interpolazione con la cancellazione di Brants. Tutto ordinato."""
    uni, bi, tri = Counter(), Counter(), Counter()
    lessico = defaultdict(Counter)
    for frase in frasi:
        tags = [INIZIO, INIZIO] + [p[1] for p in frase] + [FINE]
        for i in range(2, len(tags)):
            uni[tags[i]] += 1
            bi[(tags[i - 1], tags[i])] += 1
            tri[(tags[i - 2], tags[i - 1], tags[i])] += 1
        bi[(INIZIO, INIZIO)] += 1
        for p in frase:
            lessico[chiave(p[0])][p[1]] += 1
    uni[INIZIO] = len(frasi)
    etichette = sorted(t for t in uni if t not in (INIZIO, FINE))
    # le λ (Brants 2000, deleted interpolation): ogni trigramma vota per la stima che lo prevede meglio senza di sé
    l1 = l2 = l3 = 0
    n = sum(v for k, v in uni.items() if k != INIZIO)
    for (a, b, c), f in sorted(tri.items()):
        c3 = (f - 1) / (bi[(a, b)] - 1) if bi[(a, b)] > 1 else 0
        c2 = (bi[(b, c)] - 1) / (uni[b] - 1) if uni[b] > 1 else 0
        c1 = (uni[c] - 1) / (n - 1)
        m = max(c1, c2, c3)
        if m == c3:
            l3 += f
        elif m == c2:
            l2 += f
        else:
            l1 += f
    s = l1 + l2 + l3
    lam = (l1 / s, l2 / s, l3 / s)
    # i suffissi delle parole rare, separati per maiuscola iniziale
    suffissi = {True: defaultdict(Counter), False: defaultdict(Counter)}
    for w, conti in sorted(lessico.items()):
        if w == '<NUM>' or sum(conti.values()) > RARE:
            continue
        maiu = w[:1].isupper()
        wl = w.lower()
        for t, k in conti.items():
            for i in range(0, min(SUFFISSO, len(wl)) + 1):
                suffissi[maiu][wl[len(wl) - i:] if i else ''][t] += k
    return {'uni': uni, 'bi': bi, 'tri': tri, 'lessico': lessico, 'etichette': etichette, 'lam': lam,
            'suffissi': suffissi, 'n': n}


def esporta(c):
    """Il modello in JSON per lib/contesto.ts: probabilità in logaritmi arrotondati, chiavi ordinate."""
    et = c['etichette']
    idx = {t: i for i, t in enumerate(et)}
    r = lambda x: round(x, 4)
    lessico = {}
    for w in sorted(c['lessico']):
        conti = c['lessico'][w]
        lessico[w] = [[idx[t], r(math.log(k / c['uni'][t]))] for t, k in sorted(conti.items(), key=lambda x: idx[x[0]])]
    suff = {}
    for maiu in (False, True):
        base = c['suffissi'][maiu]['']
        tot = sum(base.values())
        if not tot:
            suff['M' if maiu else 'm'] = {'theta': 0, 'pt': [], 's': {}}
            continue
        pt = {t: base[t] / tot for t in base}
        media = 1 / len(et)
        theta = math.sqrt(sum((pt.get(t, 0) - media) ** 2 for t in et) / (len(et) - 1))
        tab = {}
        for s in sorted(c['suffissi'][maiu]):
            if not s:
                continue
            conti = c['suffissi'][maiu][s]
            n = sum(conti.values())
            tab[s] = [[idx[t], k / n] for t, k in sorted(conti.items(), key=lambda x: idx[x[0]])]
        # le probabilità ricorsive (P(t|suf) = (P̂ + θ·P(t|suf più corto)) / (1 + θ)) si calcolano qui, per suffissi
        # interi: il lettore cerca il suffisso più lungo che c'è
        piene = {}
        for s in sorted(tab, key=lambda x: (len(x), x)):
            prima = piene.get(s[1:]) if len(s) > 1 else {i: p for i, p in ((idx[t], pt[t]) for t in sorted(pt, key=idx.get))}
            if prima is None:
                continue
            q = dict(tab[s])
            piene[s] = {i: (q.get(i, 0) + theta * prima.get(i, 0)) / (1 + theta) for i in sorted(set(q) | set(prima))}
        suff['M' if maiu else 'm'] = {
            'theta': r(theta),
            'pt': [[idx[t], r(math.log(pt[t]))] for t in sorted(pt, key=idx.get)],
            # per ogni suffisso le etichette più probabili, in log(P(t|suf) / P(t))
            's': {s: [[i, r(math.log(p / pt[et[i]]))] for i, p in sorted(v.items(), key=lambda x: (-x[1], x[0]))[:CANDIDATE] if p > 0]
                  for s, v in sorted(piene.items())}}
    tri = sorted(((a, b, x), k) for (a, b, x), k in c['tri'].items())
    nomi = [INIZIO, FINE] + et
    j = {t: i for i, t in enumerate(nomi)}
    return {
        'versione': 1, 'rilascio': RILASCIO, 'etichette': et, 'stati': nomi,
        'lam': [r(x) for x in c['lam']], 'n': c['n'],
        'uni': [c['uni'].get(t, 0) for t in nomi],
        'bi': [[j[a], j[b], k] for (a, b), k in sorted(c['bi'].items(), key=lambda x: (j[x[0][0]], j[x[0][1]]))],
        'tri': [[j[a], j[b], j[x], k] for (a, b, x), k in sorted(tri, key=lambda y: (j[y[0][0]], j[y[0][1]], j[y[0][2]]))],
        'lessico': lessico, 'suffissi': suff,
    }


class Etichettatore:
    """Il Viterbi a trigrammi sulle sole etichette possibili di ogni parola: lo stesso calcolo di lib/contesto.ts."""

    def __init__(self, m):
        self.m = m
        self.et = m['etichette']
        st = m['stati']
        self.s = {t: i for i, t in enumerate(st)}
        self.uni = m['uni']
        self.bi = {(a, b): k for a, b, k in m['bi']}
        self.tri = {(a, b, c): k for a, b, c, k in m['tri']}
        self.lam = m['lam']
        self.n = m['n']
        self.cache = {}

    def trans(self, a, b, c):
        k = (a, b, c)
        if k in self.cache:
            return self.cache[k]
        l1, l2, l3 = self.lam
        p1 = self.uni[c] / self.n
        p2 = self.bi.get((b, c), 0) / self.uni[b] if self.uni[b] else 0
        ab = self.bi.get((a, b), 0)
        p3 = self.tri.get((a, b, c), 0) / ab if ab else 0
        v = math.log(l1 * p1 + l2 * p2 + l3 * p3) if (l1 * p1 + l2 * p2 + l3 * p3) > 0 else -1e9
        self.cache[k] = v
        return v

    def emissioni(self, forma, classi=None):
        """Le etichette possibili di una parola con log P(parola|etichetta), o il modello dei suffissi. Per una parola
        che l'allenamento non ha visto, se il dizionario ha le sue voci (classi: le loro parti del discorso, da
        classi_forme()), solo le etichette compatibili."""
        w = chiave(forma)
        lx = self.m['lessico']
        e = lx.get(w) or lx.get(w.lower()) or (lx.get(w[:1].upper() + w[1:].lower()) if w.isupper() else None)
        if e:
            return [(i + 2, p) for i, p in e]
        sm = self.m['suffissi']['M' if w[:1].isupper() else 'm']
        wl = w.lower()
        cand = None
        for i in range(min(SUFFISSO, len(wl)), 0, -1):
            v = sm['s'].get(wl[len(wl) - i:])
            if v:
                cand = [(t + 2, p) for t, p in v]
                break
        if cand is None:
            cand = [(t + 2, 0.0) for t, _ in sm['pt']] or [(i + 2, 0.0) for i in range(len(self.et))]
        pos = (classi or {}).get(wl)
        if pos:
            ammesse = [i for i, t in enumerate(self.et) if any(compatibile(p, t) for p in pos)]
            if ammesse:
                filtrate = [c for c in cand if c[0] - 2 in ammesse]
                cand = filtrate or [(i + 2, 0.0) for i in ammesse]
        return cand

    def etichetta(self, forme, classi=None):
        if not forme:
            return []
        I, F = 0, 1
        # stato: (etichetta precedente, etichetta) → (punteggio, cammino all'indietro)
        prec = {(I, I): (0.0, None)}
        storia = []
        for forma in forme:
            em = self.emissioni(forma, classi)
            nuovo = {}
            for (a, b), (sc, _) in sorted(prec.items()):
                for c, pe in em:
                    v = sc + self.trans(a, b, c) + pe
                    k = (b, c)
                    if k not in nuovo or v > nuovo[k][0]:
                        nuovo[k] = (v, (a, b))
            storia.append(nuovo)
            prec = nuovo
        migliore, fine = None, None
        for (a, b), (sc, _) in sorted(prec.items()):
            v = sc + self.trans(a, b, F)
            if migliore is None or v > migliore:
                migliore, fine = v, (a, b)
        out = []
        k = fine
        for t in range(len(forme) - 1, -1, -1):
            out.append(k[1])
            k = storia[t][k][1]
        return [self.m['stati'][x] for x in reversed(out)]


# ---- le misure ----

# le classi che scelgono l'omografo (pos_compatibile() nel database): ausiliare e verbo, articolo e pronome, nome comune
# e proprio, congiunzione coordinante e subordinante sono la stessa scelta
CLASSE = {'NOUN': 'N', 'PROPN': 'N', 'VERB': 'V', 'AUX': 'V', 'ADJ': 'A', 'ADV': 'R', 'ADP': 'P', 'CCONJ': 'C',
          'SCONJ': 'C', 'PRON': 'D', 'DET': 'D', 'NUM': 'M', 'INTJ': 'I'}


# le etichette UD compatibili con la parte del discorso di una voce del dizionario (come pos_compatibile() nel database)
def compatibile(pos, et):
    return any({'NOUN': pos.startswith('s.'), 'PROPN': pos == 'np' or pos.startswith('s.'), 'VERB': pos == 'v.',
                'AUX': pos == 'v.', 'ADJ': pos == 'agg.', 'ADV': pos == 'avv.', 'ADP': pos == 'prep.',
                'CCONJ': pos == 'cong.', 'SCONJ': pos == 'cong.', 'PRON': pos in ('pron.', 'det.'),
                'DET': pos in ('det.', 'pron.', 'agg.'), 'NUM': pos in ('num.', 'agg.'), 'INTJ': pos == 'inter.'}.get(t, False)
               for t in et.split('+'))


def classe(et):
    return '+'.join(CLASSE.get(x, 'X') for x in (et or '').split('+'))


def parola(forma):
    return bool(PAROLA.match(forma.replace('’', "'")))


def valuta(et, frasi, lessico):
    tot = giuste = tp = gp = ign = gign = gc = 0
    for frase in frasi:
        pred = et.etichetta([p[0] for p in frase])
        for p, t in zip(frase, pred):
            tot += 1
            giuste += t == p[1]
            if parola(p[0]):
                tp += 1
                gp += t == p[1]
                gc += classe(t) == classe(p[1])
                if chiave(p[0]) not in lessico and chiave(p[0]).lower() not in lessico:
                    ign += 1
                    gign += t == p[1]
    return {'parole': tp, 'giuste_parole': gp, 'acc_parole': gp / tp if tp else 0, 'giuste_classe': gc,
            'acc_classe': gc / tp if tp else 0, 'acc': giuste / tot if tot else 0,
            'sconosciute': ign, 'acc_sconosciute': gign / ign if ign else 0}


def pct(x):
    return f'{100 * x:.1f}%'.replace('.', ',')


def supera_soglia(senza, modello, tetto):
    """La soglia sull'omografo giusto: il modello fa almeno SOPRA meglio dell'analisi senza contesto, e resta al più
    DAL_TETTO sotto il tetto delle etichette d'oro."""
    return modello - senza >= SOPRA - 1e-9 and tetto - modello <= DAL_TETTO + 1e-9


def scrivi_json(percorso, dati):
    """JSON con le chiavi ordinate; compresso se il nome finisce in .gz, senza data né nome nel file (come gzip -9 -n)."""
    testo = json.dumps(dati, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')
    if percorso.endswith('.gz'):
        with open(percorso, 'wb') as f, gzip.GzipFile(filename='', mode='wb', compresslevel=9, fileobj=f, mtime=0) as g:
            g.write(testo)
    else:
        with open(percorso, 'wb') as f:
            f.write(testo)


def leggi_json(percorso):
    with (gzip.open(percorso, 'rt', encoding='utf-8') if percorso.endswith('.gz') else open(percorso, encoding='utf-8')) as f:
        return json.load(f)


def comando_allena(a):
    nomi = [x for x in a.allenamento.split(',') if x]
    for n in nomi:
        if n not in COMPATIBILI and not a.anche_non_compatibili:
            sys.exit(f'{n} ({LICENZE[n]}) non è compatibile con la CC BY-SA 4.0 dei dati: per una prova, --anche-non-compatibili')
    prove = [x for x in a.prova.split(',') if x]
    allenamento = corpus(nomi, 'train', a.cache)
    c = allena(allenamento)
    m = esporta(c)
    et = Etichettatore(m)
    righe = [f'# La parte del discorso nel contesto (apprendi_contesto.py, UD {RILASCIO})', '',
             f'Allenamento: {", ".join(f"{NOMI[n]} ({LICENZE[n]})" for n in nomi)}, {len(allenamento)} frasi, '
             f'{sum(len(f) for f in allenamento)} parole; {len(c["etichette"])} etichette; λ = {", ".join(f"{x:.3f}" for x in c["lam"])}.', '',
             '| prova | parole | etichetta giusta | classe giusta | tutti i segni | sconosciute | etichetta giusta delle sconosciute |',
             '|---|---|---|---|---|---|---|']
    tot_p = tot_g = 0
    misure = {}
    for n in prove:
        for parte in ('dev', 'test'):
            fr = corpus([n], parte, a.cache)
            if not fr:
                continue
            v = valuta(et, fr, m['lessico'])
            misure[(n, parte)] = v
            if parte == 'test':
                tot_p += v['parole']
                tot_g += v['giuste_parole']
            righe.append(f'| {NOMI[n]} {parte} | {v["parole"]} | {pct(v["acc_parole"])} | {pct(v["acc_classe"])} | {pct(v["acc"])} | '
                         f'{v["sconosciute"]} | {pct(v["acc_sconosciute"])} |')
    nostri = [misure[(n, 'test')] for n in nomi if (n, 'test') in misure]
    acc = sum(v['giuste_classe'] for v in nostri) / max(1, sum(v['parole'] for v in nostri))
    righe += ['', f'Sulla prova tenuta da parte dei treebank di allenamento la classe giusta è {pct(acc)} '
              f'(fino al 16 dicembre 2026 la soglia era {pct(SOGLIA_CLASSE)} sulla classe). '
              f'Su tutte le prove (test) l’etichetta giusta è {pct(tot_g / max(1, tot_p))} di {tot_p} parole.']
    # la soglia: sull'omografo giusto, sulla parte di prova di ciascun treebank di allenamento, con l'analisi del database
    passa, esiti = False, {}
    if not a.pgurl:
        righe += ['', 'Senza il database la soglia sull’omografo giusto non si misura: il modello non si scrive.']
    else:
        righe += ['', f'La soglia, sull’omografo giusto (almeno {round(100 * SOPRA)} punti sopra l’analisi senza contesto, '
                  f'al più {pct(DAL_TETTO)[:-1]} punti sotto le etichette d’oro), sulla parte di prova di ciascun treebank di allenamento:', '',
                  '| prova | parole | senza contesto | con il modello | etichette d’oro | supera la soglia |', '|---|---|---|---|---|---|']
        passa = True
        for n in nomi:
            fr = corpus([n], 'test', a.cache)
            if not fr:
                continue
            r = misura_prova(a.pgurl, fr, et, dizionario=False)
            sc, mo, oro = (r['modi'][k]['omografo'] for k in ('senza contesto', 'modello', 'etichetta d’oro'))
            ok = supera_soglia(sc, mo, oro)
            passa = passa and ok
            esiti[NOMI[n]] = {'parole': r['parole'], 'senza contesto': round(sc, 4), 'modello': round(mo, 4), 'etichette d’oro': round(oro, 4)}
            righe.append(f'| {NOMI[n]} test | {r["parole"]} | {pct(sc)} | {pct(mo)} | {pct(oro)} | {"sì" if ok else "no"} |')
        passa = passa and bool(esiti)
        scrive = passa and a.modello and all(n in COMPATIBILI for n in nomi)
        righe += ['', 'Il modello supera la soglia' + (f' e si scrive in {os.path.relpath(a.modello)}.' if scrive else
                  (': si scrive solo se è allenato sui treebank di licenza compatibile.' if passa else
                   ': no, il modello non si scrive e l’analisi resta senza contesto.'))]
    testo = '\n'.join(righe) + '\n'
    print(testo)
    if a.rapporto:
        open(a.rapporto, 'w', encoding='utf-8').write(testo)
    if a.scrivi_comunque:
        scrivi_json(a.scrivi_comunque, m)
        scrivi_prova(et, m, nomi, a.cache, a.scrivi_comunque.replace('.json', '.prova.json', 1))
    if passa and a.modello and all(n in COMPATIBILI for n in nomi):
        os.makedirs(os.path.dirname(a.modello) or '.', exist_ok=True)
        m['allenamento'] = [f'UD_Italian-{NOMI[n]} {RILASCIO} ({LICENZE[n]})' for n in nomi]
        m['licenza'] = 'CC BY-SA 4.0'
        m['attribuzione'] = ('Allenato su Universal Dependencies ' + RILASCIO + ': '
                             + '; '.join(f'UD_Italian-{NOMI[n]} di {AUTORI[n]} ({LICENZE[n]})' for n in nomi)
                             + '. Distribuito con licenza CC BY-SA 4.0 (Stirps).')
        m['misura'] = {'passa': True, 'soglia': {'sopra': SOPRA, 'dal_tetto': DAL_TETTO}, 'omografo giusto': esiti}
        scrivi_json(a.modello, m)
        print(f'modello: {a.modello} ({os.path.getsize(a.modello) // 1024} KB)', file=sys.stderr)
        scrivi_prova(et, m, nomi, a.cache, a.modello.replace('.json', '.prova.json', 1))


def scrivi_prova(et, m, nomi, cache, percorso):
    """Le frasi e le etichette che lib/contesto.ts deve ridare uguali (scripts/collauda-contesto.mjs): le prime 100
    frasi di prova di ogni treebank di allenamento, senza e con classi del dizionario finte per le parole che il
    modello non conosce (un verbo se finisce in -re, se no un nome: serve solo a provare lo stesso cammino)."""
    casi = []
    for n in nomi:
        for frase in corpus([n], 'test', cache)[:100]:
            forme = [p[0] for p in frase]
            ignote = sorted({f.lower() for f in forme if chiave(f) not in m['lessico'] and chiave(f).lower() not in m['lessico']})
            classi = {f: ['v.'] if f.endswith('re') else ['s.m.'] for f in ignote}
            casi.append({'forme': forme, 'etichette': et.etichetta(forme), 'classi': classi,
                         'con_classi': et.etichetta(forme, classi)})
    scrivi_json(percorso, casi)


# ---- la misura dell'analisi del database ----

# i lemmi di UD che il dizionario conta come un'altra voce: gli articoli (UD: il, uno) e le forme eufoniche, che UD tiene
# come lemmi (ed, ad, od) e l'analisi conta per e, a, o (stessa parola, stessa origine: latino et, ad, aut)
EQUIVALENTI = {'il': {'il', 'lo', 'la', 'i', 'gli', 'le', "l'"}, 'uno': {'un', 'uno', 'una', "un'"},
               'ed': {'e'}, 'ad': {'a'}, 'od': {'o'}}


def lemma_giusto(lemma_voce, lemmi_oro):
    for l in lemmi_oro:
        if lemma_voce == l or lemma_voce in EQUIVALENTI.get(l, ()):
            return True
    return False


def sql(pgurl, testo):
    """Le righe di una query (psql, come definisci.py: nessuna dipendenza in più), colonne separate da tabulazioni."""
    out = subprocess.run(['psql', '-X', '-q', '-At', '-F', '\t', '-v', 'ON_ERROR_STOP=1', pgurl], input=testo,
                         capture_output=True, text=True, check=True).stdout
    return [r.split('\t') for r in out.split('\n') if r]


def arr(valori):
    """Un array di testo per la query, ordinato come in Python (i null restano null)."""
    j = json.dumps(valori, ensure_ascii=False).replace("'", "''")
    return f"(select array_agg(x order by i) from json_array_elements_text('{j}'::json) with ordinality as t(x, i))"


def misura_prova(pgurl, frasi, et, dizionario=True):
    """L'analisi del database sulle frasi di prova di un treebank: per ogni parola, la quota del suo peso che va al
    lemma giusto e all'omografo giusto, senza contesto, con le etichette d'oro di UD (il tetto: un etichettatore
    perfetto) e con il modello (e, se dizionario, con le classi del dizionario per le parole che non conosce); la parte
    senza origine (analizza_testo); la classe giusta del modello."""
    tutte = sorted({p[0].replace('’', "'").lower() for f in frasi for p in f if parola(p[0])})
    classi = {f: json.loads(p) for f, p in sql(pgurl, f"select forma, to_json(pos) from classi_forme('it', {arr(tutte)})")} \
        if (et and dizionario) else {}
    parole = []      # (forma minuscola, etichetta d'oro, prevista, prevista con il dizionario, lemmi d'oro)
    giuste = [0, 0]
    for frase in frasi:
        forme = [p[0] for p in frase]
        pred = et.etichetta(forme) if et else [None] * len(frase)
        pred_d = et.etichetta(forme, classi) if (et and dizionario) else pred
        for p, t, td in zip(frase, pred, pred_d):
            if parola(p[0]):
                parole.append((p[0].replace('’', "'").lower(), p[1], t, td, p[2]))
                giuste[0] += classe(t) == classe(p[1])
                giuste[1] += classe(td) == classe(p[1])
    # le voci di ogni lemma d'oro: l'omografo giusto è la voce del lemma giusto compatibile con l'etichetta d'oro, o,
    # se il lemma non ne ha (una voce di Wiktionary ha una sola parte del discorso: uno «num.», come «avv.»), tutte
    lemmi_oro = sorted({l for x in parole for l in x[4]} | {v for x in parole for l in x[4] for v in EQUIVALENTI.get(l, ())})
    del_lemma = defaultdict(list)
    for i, lemma, pv in sql(pgurl, f"""select id, lemma, coalesce(pos, '') from lessema
            where lingua = 'it' and not ricostruito and lemma = any(({arr(lemmi_oro)})::text[])"""):
        del_lemma[lemma].append((int(i), pv))

    def voci_giuste(x):
        tutte = [(i, pv) for l in x[4] for v in sorted({l} | EQUIVALENTI.get(l, set())) for i, pv in del_lemma.get(v, [])]
        comp = {i for i, pv in tutte if pv and compatibile(pv, x[1])}
        return comp or {i for i, _ in tutte}
    modi = [('senza contesto', lambda x: None), ('etichetta d’oro', lambda x: x[1])]
    if et:
        modi.append(('modello', lambda x: x[2]))
        if dizionario:
            modi.append(('modello e dizionario', lambda x: x[3]))
    out = {'parole': len(parole), 'modi': {}, 'classe': (giuste[0] / max(1, len(parole)), giuste[1] / max(1, len(parole)))}
    for nome, scegli in modi:
        coppie = sorted({(x[0], scegli(x)) for x in parole}, key=lambda y: (y[0], y[1] or ''))
        voci = defaultdict(list)
        for forma, pos, i, lemma, pos_voce, quota in sql(pgurl, f"""select forma, coalesce(pos, ''), id, lemma, coalesce(pos_voce, ''), quota
                from voci_analisi('it', {arr([c[0] for c in coppie])}, {arr([c[1] for c in coppie])}, false)"""):
            voci[(forma, pos or None)].append((lemma, int(i), float(quota)))
        ric = lem = omo = 0.0
        for x in parole:
            v = voci.get((x[0], scegli(x)), [])
            if not v:
                continue
            ric += 1
            lem += sum(q for l, i, q in v if lemma_giusto(l, x[4]))
            g = voci_giuste(x)
            omo += sum(q for l, i, q in v if i in g)
        conta = Counter((x[0], scegli(x)) for x in parole)
        ch = sorted(conta, key=lambda y: (y[0], y[1] or ''))
        r = json.loads(sql(pgurl, f"""select analizza_testo('it', {arr([c[0] for c in ch])},
                {arr([str(conta[c]) for c in ch])}::int[], 'it', false, {arr([c[1] for c in ch])})""")[0][0])
        out['modi'][nome] = {'riconosciute': ric / max(1, len(parole)), 'lemma': lem / max(1, ric),
                             'omografo': omo / max(1, ric),
                             'senza': float(r['senza_origine']['peso']) / max(1, float(r['riconosciute']))}
    return out


def comando_misura(a):
    """L'analisi del database sulle frasi di prova di ogni treebank (misura_prova()), in una tabella."""
    prove = [x for x in a.prova.split(',') if x]
    modello = a.scrivi_comunque or a.modello
    et = Etichettatore(leggi_json(modello)) if modello and os.path.exists(modello) else None
    testo = ['| prova | analisi | parole | riconosciute | lemma giusto | omografo giusto | senza origine |',
             '|---|---|---|---|---|---|---|']
    for n in prove:
        r = misura_prova(a.pgurl, corpus([n], 'test', a.cache), et)
        for nome, v in r['modi'].items():
            testo.append(f'| {NOMI[n]} | {nome} | {r["parole"]} | {pct(v["riconosciute"])} | {pct(v["lemma"])} | '
                         f'{pct(v["omografo"])} | {pct(v["senza"])} |')
        if et:
            testo.append(f'| {NOMI[n]} | classe giusta: modello {pct(r["classe"][0])}, con il dizionario {pct(r["classe"][1])} | '
                         f'{r["parole"]} | | | | |')
    print('\n'.join(testo))
    if a.rapporto:
        open(a.rapporto, 'a', encoding='utf-8').write('\n'.join(testo) + '\n')


def main():
    a = argparse.ArgumentParser()
    a.add_argument('comando', choices=['allena', 'misura'])
    a.add_argument('pgurl', nargs='?')
    a.add_argument('--allenamento', default=','.join(COMPATIBILI))
    a.add_argument('--anche-non-compatibili', action='store_true')
    a.add_argument('--prova', default='markit,twittiro,valico,isdt,vit,partut,postwita')
    a.add_argument('--modello', default=os.path.join(os.path.dirname(__file__), '..', 'lib', 'modelli', 'contesto-it.json.gz'))
    a.add_argument('--rapporto')
    a.add_argument('--scrivi-comunque', help='scrive il modello anche sotto la soglia, per misurarlo (mai in lib/)')
    a.add_argument('--cache', default=os.environ.get('UD_CACHE', '/tmp/ud'))
    a = a.parse_args()
    if a.comando == 'allena':
        comando_allena(a)
    else:
        comando_misura(a)


if __name__ == '__main__':
    main()
