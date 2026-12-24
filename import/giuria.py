#!/usr/bin/env python3
"""I voti alle glosse di un lotto «sensi» di definisci.py: i modelli e la glossa di oggi, giudicati alla cieca.

  giuria.py schede CARTELLA BLOCCHI [PER_LINGUA]   le voci con le glosse mescolate, per due giudici
  giuria.py controlla CARTELLA G B                 le voci del blocco B del giudice G che mancano o sono votate male
  giuria.py salva CARTELLA                         i voti in import/claude/esiti/<lotto>.giudizi.tsv.gz
  giuria.py conti                                  le quote per modello, dai voti salvati

Il lotto è sensi_prova (tutte le 1.000 voci) o quello dato con --lotto: di un lotto grande si giudicano PER_LINGUA voci
scelte a caso per ogni lingua che ne ha almeno 400 (le 40 più grandi; cinque volte tante per tutte le altre insieme, se
sono più di un ventesimo del lotto), e le quote di tutto il lotto pesano ogni gruppo per le sue voci.

Un giudice legge voci_G_B.txt e scrive giudizi_G_B.txt, una riga per voce con un voto per ogni lettera («402 A3 B1»):
3 giusta (il significato principale, in buon italiano), 2 accettabile (resa imprecisa, o un altro significato comune quasi
alla pari), 1 fuorviante (un significato marginale, un'altra parte del discorso, un rimando vuoto quando il significato è
dato, il lemma italiano ripetuto), 0 sbagliata. Glosse uguali hanno una lettera sola. Le schede non dicono di chi è una
glossa: «salva» lega il voto al testo della glossa, letto dalla scheda, e «conti» lo confronta con gli esiti dei modelli.
"""
import collections, glob, gzip, hashlib, json, os, re, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import definisci as d

NOME = sys.argv.pop(sys.argv.index('--lotto') + 1) if '--lotto' in sys.argv else 'sensi_prova'
LOTTO = os.path.join(QUI, 'claude', NOME + '.jsonl.gz')
ESITI = os.path.join(QUI, 'claude', 'esiti', NOME + '.')
VOTI = ESITI + 'giudizi.tsv.gz'
LETTERE = 'ABCDEFGH'
impronta = lambda x: hashlib.sha1(x.encode('utf-8')).hexdigest()


def uguale(t):
    """La glossa senza le differenze di grafia che non contano."""
    return re.sub(r'\s+', ' ', t.lower().replace('’', "'").replace('«', '').replace('»', '')).strip(' .;,')


def leggi():
    """Le voci della prova, e per ogni autore (i file degli esiti, più la glossa di oggi) chiave → glossa."""
    voci = [json.loads(r) for r in gzip.open(LOTTO, 'rt', encoding='utf-8')]
    autori = {}
    for f in sorted(glob.glob(ESITI + 'claude-*.tsv.gz')):
        autori[os.path.basename(f)[len(NOME + '.claude-'):-len('.tsv.gz')]] = {k: c[1] for k, c in d.leggi_tsv(f).items()}
    if 'attuale' in voci[0]:
        autori['oggi'] = {v['chiave']: d.pulisci(v['attuale']) for v in voci}
    else:                                                      # un lotto vero non la porta: è la traduzione di OPUS-MT
        glosse = {v['chiave']: v['originale'] for v in voci}
        autori['oggi'] = {r[0]: d.pulisci(r[2]) for r in d.righe_pacchetto(os.path.join(QUI, '..', 'dati'), 'glosse_tradotte')
                          if len(r) > 2 and r[2] and r[0] in glosse and r[1] in ('', glosse[r[0]])}
    return voci, autori


ALTRE = 'altre lingue'


def per_lingua(voci):
    """Il gruppo di ogni voce nel campione, e quante voci ha ogni gruppo."""
    lingue = collections.Counter(v['lingua'] for v in voci)
    pesi = {l: n for l, n in lingue.most_common(40) if n >= 400}
    resto = len(voci) - sum(pesi.values())
    gruppo = lambda v, grandi=frozenset(pesi): v['lingua'] if v['lingua'] in grandi else ALTRE
    return gruppo, {**pesi, **({ALTRE: resto} if resto * 20 > len(voci) else {})}


def candidati(v, autori, giudice):
    """Le glosse diverse di una voce, mescolate in un modo diverso per ogni giudice."""
    diverse = {}
    for a in autori.values():
        if a.get(v['chiave']):
            diverse.setdefault(uguale(a[v['chiave']]), a[v['chiave']])
    return sorted(diverse.items(), key=lambda x: impronta(f"giudice{giudice}{v['chiave']}{x[0]}"))


def voti_di(cartella, giudice, blocco='*'):
    """numero della voce → {lettera: voto}, e le righe che non si leggono."""
    voti, male = {}, []
    for f in glob.glob(f'{cartella}/giudizi_{giudice}_{blocco}.txt'):
        for r in filter(str.strip, open(f, encoding='utf-8')):
            m = re.match(r'\s*(\d+)((?:\s+[A-H][0-3])+)\s*$', r)
            if m and int(m[1]) not in voti:
                voti[int(m[1])] = {x[0]: int(x[1]) for x in m[2].split()}
            else:
                male.append(r.strip()[:50])
    return voti, male


def schede(cartella, blocchi=4, quante=0):
    voci, autori = leggi()
    os.makedirs(cartella, exist_ok=True)
    mescolate = sorted(range(len(voci)), key=lambda i: impronta('blocco' + voci[i]['chiave']))   # ogni blocco ha voci di tutte le celle
    if quante:
        gruppo, pesi = per_lingua(voci)
        restano = {l: quante * (5 if l == ALTRE else 1) for l in pesi}
        scelte = []
        for i in mescolate:
            if restano.get(gruppo(voci[i]), 0):
                restano[gruppo(voci[i])] -= 1
                scelte.append(i)
        mescolate = scelte
    for g in '12':
        for b in range(blocchi):
            with open(f'{cartella}/voci_{g}_{b + 1}.txt', 'w', encoding='utf-8') as f:
                for i in sorted(mescolate[b::blocchi], key=lambda i: (voci[i]['lingua'], i)):
                    f.write(d.riga(voci[i], i + 1) + '\n' + ''.join(
                        f'   {l}) {t}\n' for l, (_, t) in zip(LETTERE, candidati(voci[i], autori, g))) + '\n')


def scheda(cartella, giudice, blocco='*'):
    """numero della voce → {lettera: glossa}, come le ha viste il giudice."""
    viste = {}
    for f in glob.glob(f'{cartella}/voci_{giudice}_{blocco}.txt'):
        for r in open(f, encoding='utf-8'):
            if m := re.match(r'\[(\d+)\] ', r):
                viste[n := int(m[1])] = {}
            elif m := re.match(r'   ([A-H])\) (.*)', r):
                viste[n][m[1]] = m[2]
    return viste


def controlla(cartella, giudice, blocco):
    viste = scheda(cartella, giudice, blocco)
    voti, male = voti_di(cartella, giudice, blocco)
    print('voci', len(viste), 'da votare', sum(map(bool, viste.values())), 'mancano o hanno le lettere sbagliate',
          [n for n, l in viste.items() if l and set(voti.get(n, {})) != set(l)][:40], 'righe da rifare', male[:20])


def salva(cartella):
    voci, _ = leggi()
    voto, saltate = collections.defaultdict(lambda: ['', '']), 0
    for g in (0, 1):
        voti = voti_di(cartella, g + 1)[0]
        for n, viste in scheda(cartella, g + 1).items():
            if set(voti.get(n, {})) != set(viste):
                saltate += 1
                continue
            if not viste:                                      # nessuna glossa, neanche oggi: conta come mancata per tutti
                voto[voci[n - 1]['chiave'], ''] = ['', '']
            for l, glossa in viste.items():
                voto[voci[n - 1]['chiave'], uguale(glossa)][g] = str(voti[n][l])
    righe = ['\t'.join([k, glossa.replace('\\', '\\\\'), *x]) for (k, glossa), x in sorted(voto.items())]
    d.scrivi_gz(''.join(r + '\n' for r in righe).encode('utf-8'), VOTI)
    print(f'{len(righe)} glosse votate, {saltate} schede saltate')


def conti():
    voci, autori = leggi()
    voto = {(c[0], c[1].replace('\\\\', '\\')): [int(x) if x else None for x in c[2:4]] for c in d.righe_tsv(VOTI)}
    # una voce senza glossa conta come mancata (−1); una glossa mai votata resta fuori
    di = {a: {v['chiave']: voto.get((v['chiave'], uguale(g[v['chiave']])), [None, None]) if g.get(v['chiave']) else [-1, -1]
              for v in voci} for a, g in autori.items()}
    gruppo, pesi = (None, {}) if 'cella' in voci[0] else per_lingua(voci)
    votate = {k for k, _ in voto}
    voci = [v for v in voci if v['chiave'] in votate]
    gruppi = {'tutte': lambda v: True, 'con più sensi': lambda v: len(v['sensi']) > 1, 'italiane': lambda v: v['chiave'].startswith('enwikt:it:')}
    gruppi.update({l: (lambda v, l=l: gruppo(v) == l) for l in pesi} or
                  {c: (lambda v, c=c: v['cella'].startswith(c)) for c in ('comuni', 'altre', 'rifare', 'riferimento')})
    largo = max(map(len, autori)) + 2
    for soglia, titolo in ((3, 'giuste'), (2, 'giuste o accettabili')):
        print(f'\n{titolo}, primo e secondo giudice'.ljust(16 + len(titolo)) + '\n' + ' ' * 20 + ''.join(a.rjust(largo) for a in autori))
        for nome, dentro in gruppi.items():
            scelte = [v['chiave'] for v in voci if dentro(v)]
            quota = lambda a, g: (lambda q: f'{sum(x >= soglia for x in q) / max(1, len(q)):.0%}')([di[a][k][g] for k in scelte if di[a][k][g] is not None])
            if pesi and nome in ('tutte', 'con più sensi'):    # la media del lotto: ogni lingua pesa per le sue voci
                quante = collections.Counter(gruppo(x) for x in voci if dentro(x))
                peso = {v['chiave']: pesi[gruppo(v)] / quante[gruppo(v)] for v in voci if dentro(v)}
                quota = lambda a, g: f"{sum(p for k, p in peso.items() if (di[a][k][g] or 0) >= soglia) / sum(peso.values()):.0%}"
            print(f'{nome:14}{len(scelte):5} ' + ''.join(f'{quota(a, 0)}/{quota(a, 1)}'.rjust(largo) for a in autori))
    print('\nvoci in cui la riga è meglio della colonna (somma dei due giudici)\n' + ' ' * 20 + ''.join(a.rjust(largo) for a in autori))
    somma = {a: {k: sum(x) for k, x in q.items() if None not in x} for a, q in di.items()}
    for a in autori:
        print(a.ljust(20) + ''.join(str(sum(x > somma[b][k] for k, x in somma[a].items() if k in somma[b])).rjust(largo) for b in autori))
    if pesi:
        return
    # le voci con una glossa scritta da persone (Wikizionario): quante volte c'è una parola piena in comune
    vuote = set('della delle dello degli dell nella nelle come cosa qualcosa qualcuno essere fare una uno che con per non più '
                'molto anche alla allo agli alle dal dalla parte modo tipo persona azione relativo relativa'.split())
    radici = lambda t: {x[:5] for x in re.findall(r'[a-zàèéìòù]{4,}', t.lower().replace('’', ' ')) if x not in vuote}
    umane = [v for v in voci if v['cella'].startswith('riferimento') and radici(v['attuale'])]
    print(f'\nd’accordo con la glossa umana, su {len(umane)}: ' + ', '.join(
        f"{a} {sum(bool(radici(g.get(v['chiave'], '')) & radici(v['attuale'])) for v in umane) / len(umane):.0%}" for a, g in autori.items() if a != 'oggi'))


if __name__ == '__main__':
    comandi = {'schede': schede, 'controlla': controlla, 'salva': salva, 'conti': conti}
    if len(sys.argv) < 2 or sys.argv[1] not in comandi:
        sys.exit(__doc__)
    comandi[sys.argv[1]](*(int(x) if sys.argv[1] == 'schede' and i else x
                           for i, x in enumerate(x for x in sys.argv[2:] if x != '--lotto')))
