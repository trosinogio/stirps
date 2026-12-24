"""Il banco «pie»: le parole indoeuropee con tutte le loro figlie, le protolingue intermedie, e le serie d'aiuto.

Il banco «indoeuropeo» di serie.py prende le parole con almeno due figlie in 14 lingue: 902, e un terzo ha le figlie in un
ramo solo (*steh₂ros dal solo germanico), dove il metodo comparativo non ha che cosa confrontare. Qui, dallo stesso
pacchetto dati di Stirps:

- **la prova** è fatta delle parole attestate in almeno due rami («prova» nella colonna «tipo»). Le figlie sono le lingue
  attestate di FIGLIE, al massimo tante per ramo (POSTI), le più antiche prima: dieci lingue slave non dicono più di tre;
- **l'addestramento** ha in più le altre parole indoeuropee («pie»): con un ramo solo, con le sole forme intermedie
  (*wulfaz per *wĺ̥kʷos), o senza figlie, da cui il modello può imparare com'è fatta una parola indoeuropea; e le serie
  d'aiuto («aiuto»): le protolingue intermedie dalle loro figlie (protogermanico, protoslavo, protoindoiranico…), con lo
  stesso tipo di riga e la colonna «bersaglio» che dice quale lingua si ricostruisce;
- **le forme intermedie** stanno in colonne a parte (INTERMEDIE). Sono ricostruzioni degli studiosi, spesso fatte
  conoscendo già la forma indoeuropea: servono in addestramento, e nella prova non entrano mai tra le figlie.

La protoforma si semplifica (protoforma()): senza i trattini tra i morfemi, che un terzo delle forme ha e le altre no, senza
le parentesi dei segmenti facoltativi (che restano), con y e w per i̯ e u̯. I segni dubbi escludono la parola.

La divisione è per famiglia di parole (la cima della catena di etimi) e la decide un'impronta: le famiglie con almeno una
parola di prova vanno nel blocco «D» (sviluppo, 15%) o in uno dei cinque blocchi 0–4. Nella piega k si prova sul blocco k, si
sceglie sempre su D, e si addestra sul resto; ogni parola è nella prova una volta sola, e quelle di D mai. Le righe di ogni
tipo della stessa famiglia, o che hanno in comune una figlia con una parola di prova, stanno nel suo blocco: fuori
dall'addestramento quando il blocco è la prova o lo sviluppo. Le altre («-») ci sono sempre.

Wiktionary ha spesso la stessa parola in due pagine, con due notazioni (*bʰr̥s-tí-s e *bʰr̥stís, *wiHrós e *wih₁rós): 125 parole
di prova ne avevano una copia tra quelle di addestramento, e il modello le avrebbe imparate a memoria. Due parole
indoeuropee uguali a meno dell'accento e di quale laringale (lasca()) stanno quindi nello stesso blocco, e le parole senza
figlie che distano un segmento da una parola di prova non entrano affatto."""
import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict

from . import serie as S
from .segmenti import segmenta

# le lingue attestate per ramo, nell'ordine in cui occupano i posti del ramo (le più antiche e le più informative prima)
RAMI = {
    'indoiranico': ['sa', 'ae', 'peo', 'fa', 'os'],
    'ellenico': ['grc', 'gmy'],
    'italico': ['la', 'osc', 'xum', 'xfa'],
    'celtico': ['sga', 'owl', 'cy', 'kw', 'br'],
    'germanico': ['got', 'non', 'ang', 'goh', 'osx', 'ofs', 'odt'],
    'baltoslavo': ['lt', 'cu', 'ru', 'sh', 'lv', 'prg', 'orv', 'sl', 'cs', 'pl', 'bg'],
    'anatolico': ['hit', 'xlu'],
    'armeno': ['xcl'],
    'tocario': ['txb', 'xto'],
    'albanese': ['sq'],
    'frigio': ['xpg'],
}
POSTI = {'indoiranico': 3, 'germanico': 4, 'baltoslavo': 4, 'celtico': 2, 'italico': 2, 'ellenico': 2}      # gli altri tutti
FIGLIE = [l for ll in RAMI.values() for l in ll]
RAMO = {l: r for r, ll in RAMI.items() for l in ll}
# le protolingue intermedie: colonne d'ingresso dell'addestramento e bersagli delle serie d'aiuto (con le figlie di queste)
INTERMEDIE = ['iir-pro', 'ira-pro', 'grk-pro', 'itc-pro', 'cel-pro', 'gem-pro', 'ine-bsl-pro', 'sla-pro', 'ine-toc-pro',
              'sqj-pro', 'ine-ana-pro']
AIUTI = ['iir-pro', 'ira-pro', 'grk-pro', 'itc-pro', 'cel-pro', 'gem-pro', 'ine-bsl-pro', 'sla-pro']
PROTO = 'ine-pro'
PROFONDITA = 7
PIEGHE = 5
FILE = 'pie.tsv'

AVESTICO = dict(zip('𐬀𐬁𐬂𐬃𐬄𐬅𐬆𐬇𐬈𐬉𐬊𐬋𐬌𐬍𐬎𐬏𐬐𐬑𐬒𐬓𐬔𐬕𐬖𐬗𐬘𐬙𐬚𐬛𐬜𐬝𐬞𐬟𐬠𐬡𐬢𐬣𐬤𐬥𐬦𐬧𐬨𐬩𐬪𐬫𐬬𐬭𐬮𐬯𐬰𐬱𐬲𐬳𐬴𐬵',
                    ['a', 'ā', 'å', 'ā̊', 'ą', 'ą̇', 'ə', 'ə̄', 'e', 'ē', 'o', 'ō', 'i', 'ī', 'u', 'ū', 'k', 'x', 'x́', 'xᵛ', 'g',
                     'ġ', 'γ', 'c', 'j', 't', 'θ', 'd', 'δ', 't̰', 'p', 'f', 'b', 'β', 'ŋ', 'ŋ́', 'ŋᵛ', 'n', 'ń', 'ṇ', 'm', 'm̨', 'ẏ',
                     'y', 'v', 'r', 'l', 's', 'z', 'š', 'ž', 'š́', 'ṣ̌', 'h']))
SIMBOLI_PIE = set('aeiouwymnrlptkbdgsH')
SEGNI_PIE = {'\u0301', '\u0304', '\u0325'}                 # accento, lunga, sillabica
PEDICI = {'₁', '₂', '₃'}


def protoforma(lemma):
    """La protoforma indoeuropea semplificata, in segmenti; None se ha segni dubbi. Di due forme («tr̥tyós ~ *tritós») la
    prima."""
    f = unicodedata.normalize('NFD', lemma.split(' ~ ')[0].strip().lstrip('*'))
    f = re.sub('[-‑–()]', '', f).replace('i\u032f', 'y').replace('u\u032f', 'w').replace('\u033b', '\u0325').replace('ɡ', 'g')
    f = f.translate(str.maketrans('еоοΗ', 'eooH'))          # lettere cirilliche e greche al posto delle latine
    base = None
    for c in f:
        if c in SIMBOLI_PIE or c == 'h':
            base = c
        elif not (c in SEGNI_PIE or c == 'ʰ' and base in set('bdgkpt') or c == 'ʷ' and base in set('gk') or c in PEDICI and base == 'h'):
            return None
    seg = segmenta(f)
    return seg if seg and 'h' not in seg else None          # una h senza pedice non è un segmento indoeuropeo


def lasca(segmenti):
    """Una protoforma senza accenti e con le laringali tutte uguali: due notazioni della stessa parola, o due ipotesi vicine.
    Serve a costruire il banco, e lì è meglio larga: toglie anche l'acuto di ḱ e ǵ. Per misurare c'è quasi()."""
    f = unicodedata.normalize('NFD', ' '.join(segmenti)).replace('\u0301', '')
    return re.sub('h̥?[₁₂₃]|H', 'H', f)


def quasi(segmenti):
    """Una protoforma a meno dell'accento e di quale laringale, come dicono le regole: ḱ resta diversa da k."""
    fuori = []
    for x in segmenti:
        d = unicodedata.normalize('NFD', x)
        d = d if d[0] in 'kg' else d.replace('\u0301', '')
        fuori.append(re.sub('^(?:h̥?[₁₂₃]|H)', 'H', d))
    return ' '.join(fuori)


def vicine(segmenti):
    """Le forme a cui una protoforma somiglia per un segmento: lei senza un segmento, e con un segmento coperto. Due forme a
    distanza 0 o 1 ne hanno almeno una in comune."""
    t = tuple(lasca(segmenti).split(' '))
    return {t} | {t[:i] + t[i + 1:] for i in range(len(t))} | {t[:i] + ('*',) + t[i + 1:] for i in range(len(t))}


def sillabico(translit):
    """Una traslitterazione sillabica del cuneiforme in una grafia continua: a-ša-a-an-za → ašānza (la vocale scritta da sola
    allunga; CV-VC è una sillaba)."""
    out = ''
    for s in translit.lower().split('-'):
        v = s[:1]
        if out and v in 'aeiu' and out[-1:] == v or out and v in 'aeiu' and out[-2:] == v + '\u0304':
            if len(s) == 1 and out[-1:] != '\u0304':
                out += '\u0304'
            out += s[1:]
        else:
            out += s
    return unicodedata.normalize('NFC', out)


def figlia(lingua, testo):
    """La forma di una figlia in segmenti, o None se non è una forma usabile (affissi, locuzioni, scritture non
    traslitterate, logogrammi)."""
    t = testo.strip()
    if lingua == 'peo' and '/' in t:                        # n-a-v /nāva/: la seconda è la lettura
        t = t.split('/')[1].strip('\u2060 ')
    if lingua in INTERMEDIE:                                # lettere cirilliche al posto delle latine; la H iniziale è una
        t = t.translate(str.maketrans('аеоьъ', 'aeoĭŭ'))    # laringale, non un nome proprio; gli jer come nello slavo antico
    if not S.valida(t[1:] if lingua in INTERMEDIE and t[:1] == 'H' else t) or t.startswith('*'):
        return None
    if lingua == 'ae':                                      # la vocale epentetica (baraⁱti) come nella scrittura avestica
        t = ''.join(AVESTICO.get(c, c) for c in t).replace('ⁱ', 'i').replace('ᵘ', 'u')
    if lingua in ('hit', 'xlu'):
        if any(c.isupper() for c in t):
            return None
        t = sillabico(t)
    t = re.sub('[-()\u2060\u034f]', '', t)
    for c in unicodedata.normalize('NFD', t):
        if unicodedata.category(c)[0] == 'L' and not unicodedata.name(c, '').startswith(('LATIN', 'MODIFIER', 'GREEK SMALL')):
            return None
    seg = segmenta(t)
    return seg if 1 <= len(seg) <= 20 else None


def discendenti(pacchetto, sorgente, attestate, intermedie):
    """({lingua attestata: (chiave, segmenti)}, {protolingua: (chiave, segmenti)}): il riflesso più vicino per lingua lungo i
    passaggi ereditari, a pari distanza il lemma che viene prima in ordine alfabetico. Sotto una forma attestata non si
    scende; sotto una protolingua sì."""
    trovate = {}
    livello, visti = [sorgente], {sorgente}
    for profondita in range(1, PROFONDITA + 1):
        sotto = []
        for k in livello:
            for f in pacchetto.figli.get(k, ()):
                if f in visti or f not in pacchetto.voci:
                    continue
                visti.add(f)
                lingua, lemma, ricostruita, _ = pacchetto.voci[f]
                if lingua in (intermedie if ricostruita else attestate):
                    seg = figlia(lingua, pacchetto.testo(f))
                    cand = (profondita, lemma, f)
                    if seg and (lingua not in trovate or cand < trovate[lingua][0]):
                        trovate[lingua] = (cand, seg)
                    if not ricostruita:
                        continue
                sotto.append(f)
        livello = sotto
    return ({l: (c[2], s) for l, (c, s) in trovate.items() if l in attestate},
            {l: (c[2], s) for l, (c, s) in trovate.items() if l in intermedie})


def posti(att):
    """Le figlie che entrano: per ogni ramo le prime dell'ordine, quante ne dice POSTI."""
    out = {}
    for r, ll in RAMI.items():
        qui = [l for l in ll if l in att][:POSTI.get(r)]
        out.update({l: att[l] for l in qui})
    return out


def costruisci(pacchetto):
    """Le righe del banco: dizionari con chiave, famiglia, tipo, bersaglio, protoforma, figlie, intermedie e «parenti» (le
    chiavi di tutte le voci toccate, per la divisione)."""
    righe, viste = [], set()
    for chiave in sorted(pacchetto.voci):
        lingua, lemma, ricostruita, _ = pacchetto.voci[chiave]
        if not ricostruita or lingua != PROTO and lingua not in AIUTI:
            continue
        if lemma.startswith('-') or lemma.endswith('-') or '/' in lemma:
            continue
        if lingua == PROTO:
            proto = protoforma(lemma)
        else:
            proto = figlia(lingua, pacchetto.testo(chiave))
        if not proto or len(proto) < 2:
            continue
        att, inter = discendenti(pacchetto, chiave, set(FIGLIE), set(INTERMEDIE) - {lingua})
        att = posti(att)
        if lingua != PROTO and not att:
            continue                                        # un aiuto senza figlie attestate non insegna niente
        rami = {RAMO[l] for l in att}
        righe.append({'chiave': chiave, 'famiglia': pacchetto.capo(chiave), 'bersaglio': lingua, 'rami': len(rami),
                      'tipo': 'aiuto' if lingua != PROTO else 'prova' if len(rami) > 1 else 'pie', 'protoforma': proto,
                      'figlie': {l: s for l, (_, s) in att.items()}, 'intermedie': {l: s for l, (_, s) in inter.items()},
                      'parenti': {k for k, _ in list(att.values()) + list(inter.values())} | {chiave}})
    # due voci con la stessa protoforma semplificata e le stesse figlie (varianti di notazione) contano una volta
    uniche = []
    for r in righe:
        firma = (r['bersaglio'], ' '.join(r['protoforma']), tuple(sorted((l, ' '.join(s)) for l, s in r['figlie'].items())))
        if firma not in viste:
            viste.add(firma)
            uniche.append(r)
    # le parole senza figlie troppo vicine a una parola di prova: possono esserne un'altra notazione
    prova = [(tuple(lasca(r['protoforma']).split(' ')), vicine(r['protoforma'])) for r in uniche if r['tipo'] == 'prova']
    intere, simili = {t for t, _ in prova}, set().union(*(v for _, v in prova))
    return [r for r in uniche if r['tipo'] != 'pie' or r['figlie'] or r['intermedie']
            or not (tuple(lasca(r['protoforma']).split(' ')) in simili or vicine(r['protoforma']) & intere
                    or {v for v in vicine(r['protoforma']) if '*' in v} & simili)]


def blocchi(righe):
    """Il blocco di ogni riga: «D», «0»…«4», o «-» se niente la lega a una parola di prova. Le righe legate da una famiglia, da
    una voce in comune o (tra parole indoeuropee) dalla stessa forma a meno di accento e laringale stanno insieme; il blocco
    viene dall'impronta della famiglia che viene prima in ordine alfabetico tra quelle con una parola di prova."""
    padre = {}

    def capo(x):
        while padre.setdefault(x, x) != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x
    for i, r in enumerate(righe):
        stessa = [f'forma:{lasca(r["protoforma"])}'] if r['bersaglio'] == PROTO else []
        for k in [f'famiglia:{r["famiglia"]}'] + stessa + [f'voce:{p}' for p in sorted(r['parenti'])]:
            a, b = capo(i), capo(k)
            if a != b:
                padre[b] = a
    prove = defaultdict(set)
    for i, r in enumerate(righe):
        if r['tipo'] == 'prova':
            prove[capo(i)].add(r['famiglia'])
    out = []
    for i in range(len(righe)):
        f = prove.get(capo(i))
        if not f:
            out.append('-')
            continue
        h = int(hashlib.sha256(f'pie|{min(f)}'.encode()).hexdigest()[:8], 16) % 100
        out.append('D' if h < 15 else str((h - 15) // 17))
    return out


def scrivi(cartella_stirps, uscita):
    """dati/pie.tsv dal pacchetto dati di Stirps, e i conti."""
    pacchetto = S.Pacchetto(os.path.join(cartella_stirps, 'dati'))
    righe = costruisci(pacchetto)
    bb = blocchi(righe)
    colonne = ['chiave', 'famiglia', 'tipo', 'bersaglio', 'rami', 'blocco', 'protoforma'] + FIGLIE + INTERMEDIE
    with open(os.path.join(uscita, FILE), 'w', encoding='utf-8') as f:
        f.write('\t'.join(colonne) + '\n')
        for r, b in zip(righe, bb):
            forme = [' '.join(r['figlie'].get(l) or r['intermedie'].get(l) or ['-']) for l in FIGLIE + INTERMEDIE]
            f.write('\t'.join([r['chiave'], r['famiglia'], r['tipo'], r['bersaglio'], str(r['rami']), b,
                               ' '.join(r['protoforma'])] + forme) + '\n')
    prova = [(r, b) for r, b in zip(righe, bb) if r['tipo'] == 'prova']
    return {'righe': len(righe), 'per_tipo': dict(Counter(r['tipo'] for r in righe)),
            'aiuti': dict(Counter(r['bersaglio'] for r in righe if r['tipo'] == 'aiuto')),
            'pie_per_rami': dict(sorted(Counter(r['rami'] for r in righe if r['bersaglio'] == PROTO).items())),
            'prova_per_blocco': dict(sorted(Counter(b for _, b in prova).items())),
            'famiglie_di_prova': len({r['famiglia'] for r, _ in prova}),
            'righe_per_blocco': dict(sorted(Counter(bb).items())),
            'figlie_per_lingua': dict(Counter(l for r, _ in prova for l in r['figlie']).most_common())}


def aggiorna_manifesto(cartella_stirps, uscita, conti):
    """I conti e le impronte del banco in dati/manifesto.json, accanto agli altri compiti."""
    p = os.path.join(uscita, 'manifesto.json')
    with open(p, encoding='utf-8') as f:
        m = json.load(f)
    qui = {x: S.impronta(os.path.join(cartella_stirps, 'dati', x)) for x in ('ipotesi.tsv.gz', 'lessemi.tsv.gz', 'relazioni.tsv.gz')}
    if any(m['impronte'].get(k) != v for k, v in qui.items()):
        raise ValueError('il pacchetto dati non è quello degli altri banchi: vanno costruiti dallo stesso')
    m['pie'] = {**conti, 'impronta': S.impronta(os.path.join(uscita, FILE))}
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(m, f, ensure_ascii=False, indent=1, sort_keys=True)


def leggi_righe(cartella):
    """Le righe del banco come dizionari, con le forme in segmenti: per dati.py."""
    with open(os.path.join(cartella, FILE), encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            yield r
