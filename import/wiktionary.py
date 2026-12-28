#!/usr/bin/env python3
"""Import delle etimologie di Wiktionary (via Kaikki/wiktextract) nello schema del dizionario.

Legge un JSONL filtrato (vedi filtra.py) e scrive file TSV per le tabelle di appoggio:
lingue, lessemi, ipotesi, relazioni, doppioni dichiarati, radici dichiarate.
Solo libreria standard. Uso:

    python3 wiktionary.py it_lemmi.jsonl cartella_uscita/ it_glosse.tsv

Regole principali
- Le catene si leggono dal testo: «From A, from B» è una catena; «or», «compare», «cf.» la interrompono.
- Quello che Wiktionary afferma vale al massimo «probabile» (3); «perhaps/possibly» abbassano a 2 l'anello
  che segue, «uncertain» a 1. La certezza 4 è un giudizio di redazione.
- Un etimo che finisce con il trattino è una radice: l'arco diventa una formazione, non un'eredità.
- Per gli etimi intermedi spiegati in più voci vince la spiegazione più frequente; le altre sono alternative.
- Gli affissi restano testo dell'arco (relazione.affisso), non diventano lessemi.
"""
import gzip, json, re, sys, os, unicodedata

# lingua delle voci da importare (codice Wiktionary): LINGUA=fr python3 wiktionary.py …
LINGUA = os.environ.get('LINGUA', 'it')
# radici omografe precisate dalla glossa citata: almeno quante prove, e quale accordo con le dichiarazioni {{root}}
OMOGRAFE_PER_GLOSSA = (50, 0.9)
# Le parole omografe (ὄψ «voce» e ὄψ² «occhio»): la stessa misura, sugli archi che citano già l'omografo preciso
OMOGRAFI_PER_GLOSSA = (50, 0.9)
# Le radici omografe precisate dal campo di senso della radice (dati/campi_radici.tsv.gz): la stessa misura
OMOGRAFE_PER_CAMPO = (50, 0.9)
# Le parole omografe precisate dal campo della radice da cui ciascuna viene (ὄψ² < *h₃ekʷ- «eye, face, look»)
OMOGRAFI_PER_CAMPO = (50, 0.9)
# Le parole omografe precisate dai «Derived terms» che la pagina elenca per etimologia (boil², il verbo, elenca boiler):
# la stessa misura. Le regole sugli omografi si misurano solo sugli archi in cui l'omografo l'ha deciso un identificativo o
# un numero dichiarato dalla citazione (BANCO_OMOGRAFI), non la scelta per difetto o le forme di risolvi()
OMOGRAFI_PER_DERIVATI = (50, 0.9)
BANCO_OMOGRAFI = ('identificativo', 'numero')
# Le parole omografe precisate dai sensi del derivato (devolo «to fly down» < volo² «to fly», non volo «to want»): un arco
# di derivazione o composizione passa all'omografo con più parole piene in comune con la glossa e i sensi del derivato.
# La stessa misura, a parte per l'inglese e per le altre lingue (la lingua della base); per l'inglese la regola resta
# spenta anche se la misura passasse: l'audit del 16 dicembre 2026 la dava giusta nel 92% dei cambi fuori dall'inglese
# (it 14/15, la 13/15, grc 9/10, altre 24/25) e nel 65% in inglese
OMOGRAFI_PER_DERIVATO = (50, 0.9)
OMOGRAFI_PER_DERIVATO_SPENTA = frozenset({'en'})
# Lo stesso confronto per le parole ereditate o prese in prestito (feo «ugly» < foedus² «filthy, ugly», non foedus «treaty»;
# mondo «world» < mundus² «world», non mundus «clean»; steed < stede², non stede «place»): una citazione senza glossa andava
# al primo omografo. Misurata a parte, anche per l'inglese
OMOGRAFI_PER_TRASMESSO = (50, 0.9)
from controlla_sensi import legate, parole, radice, VUOTE
from filtra import LINGUE_TITOLI, glossa_di_titolo
from array import array
from itertools import islice
from collections import Counter, defaultdict, namedtuple
from functools import lru_cache

# parole che nelle glosse dei derivati non dicono il senso della base («one who», «capable of», «small», «a species of»)
VUOTE_DERIVATO = VUOTE | set('''various one any contain containing resembling capable full instance small little again agent
practice able other given male female use used when has have been similar though how species'''.split())


@lru_cache(maxsize=1 << 18)
def radice_piena(w):
    """La riduzione delle desinenze ripetuta finché cambia: wandering e wander, boilers e boil. Con una cache: la regola
    dei sensi del derivato la chiede per ogni parola di ogni glossa e per i due lemmi di ogni arco."""
    while True:
        x = radice(w)
        if x == w:
            return w
        w = x


def parole_piene(glossa, parentesi=False):
    """Le parole piene di una glossa inglese, ridotte (radice_piena), senza VUOTE_DERIVATO e, se non si chiedono, senza le
    parentesi."""
    g = (glossa or '').lower()
    if not parentesi:
        g = re.sub(r'\([^)]*\)', ' ', g)
    return {radice_piena(w) for w in re.findall(r"[a-z]+", g) if w not in VUOTE_DERIVATO and len(w) >= 3}


def traduce_con(senso, parola):
    """Il senso di una pagina è la parola inglese stessa: «trap (device for catching or restraining)», «a glacier»."""
    s = re.sub(r'\([^()]*\)', '', senso or '').strip()
    return bool(re.match(r'(?:(?:an?|the|to)\s+)?' + re.escape(parola) + r'\s*(?:[,;.]|$)', s))


def simile_al_lemma(w, lemma):
    """Una parola della glossa che è il lemma stesso, o quasi (prefisso comune lungo almeno la lunghezza meno 1, e
    almeno 3): «boil» nella glossa di boiler, «fly» no in quella di devolo."""
    l = radice_piena((lemma or '').lower().strip('-'))
    if len(l) < 3:
        return w == l
    n = 0
    for a, b in zip(w, l):
        if a != b:
            break
        n += 1
    return n >= max(3, min(len(w), len(l)) - 1)


def campi_radici(percorso=None):
    """Il campo di senso di ogni radice (*kap-@head «head, cap, hat, cloak, cover», *kap-@seize «seize, grasp, take»):
    le parole chiave che Claude ha proposto dalle glosse e dai discendenti (lotto «campi» di definisci.py), come insiemi
    di parole piene. Vuoto se il registro non c'è."""
    percorso = percorso or os.environ.get('CAMPI_RADICI') or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', 'dati', 'campi_radici.tsv.gz')
    campi = {}
    if not os.path.exists(percorso):
        return campi
    with gzip.open(percorso, 'rt', encoding='utf-8') as f:
        for riga in f:
            c = riga.rstrip('\n').split('\t')
            if len(c) > 2 and c[2].strip() and parole(c[2]):
                campi[c[0]] = parole(c[2])
    return campi


# Un'etimologia della pagina di una forma ricostruita, dall'elenco delle pagine (glosse.tsv, carica_chiusura): gli
# identificativi che si dà ({{etymon}}, {{ety}}), quelli dei suoi sensi ({{etymid}}, {{senseid}}), la glossa, la parte del
# discorso
Sezione = namedtuple('Sezione', 'etimologia sensi glossa pos')


CATENA = {'inh': 'eredita', 'inh+': 'eredita', 'bor': 'prestito', 'bor+': 'prestito', 'ubor': 'prestito', 'obor': 'prestito',
          'lbor': 'prestito_dotto', 'slbor': 'semidotto', 'der': 'generico', 'der+': 'generico', 'uder': 'generico',
          'cal': 'calco', 'calque': 'calco', 'sl': 'calco_semantico', 'psm': 'calco',
          # la parola semitica e la sua radice triconsonantica (filtra.py, radice_semitica): كِتَاب < ك ت ب
          'radice': 'derivazione'}
LOCALI = {'bf': 'retroformazione', 'back-form': 'retroformazione', 'clipping': 'accorciamento', 'ellipsis': 'accorciamento',
          'named-after': 'deonimico', 'deverbal': 'derivazione',
          # una voce senza etimologia che è la variante di un'altra (filtra.py, variante_di): ὄνυμα < ὄνομα
          'variante': 'variante'}
AFFISSI = {'af', 'affix', 'suffix', 'prefix', 'confix', 'compound', 'blend'}
POS = {'verb': 'v.', 'adj': 'agg.', 'adv': 'avv.', 'name': 'np', 'prep': 'prep.', 'pron': 'pron.', 'conj': 'cong.',
       'intj': 'inter.', 'num': 'num.', 'det': 'det.', 'phrase': 'loc.', 'suffix': 'suff.', 'prefix': 'pref.'}
PREFISSI_ESPANSIONE = ('Inherited from ', 'Borrowed from ', 'Derived from ', 'Learned borrowing from ',
                       'Unadapted borrowing from ', 'Semi-learned borrowing from ', 'Orthographic borrowing from ',
                       'Calque of ', 'Semantic loan from ', 'Phono-semantic matching of ')
# «similar to Proto-Semitic *šabʕ-, from which it may be a borrowing» (*septḿ̥): un confronto, non un etimo
DUBBIO_FORTE = re.compile(r'\b(uncertain|unknown|obscure|unclear|disputed|similar|resembl\w*)\b', re.I)
# (anche la proposta impersonale: «Has been suggested to derive from *sewH-» (*suH-) non è un etimo sicuro)
PROPOSTA_IMPERSONALE = re.compile(r'\b(?:has|have|had)\s+been\s+(?:suggested|proposed|hypothesi[sz]ed|conjectured)\b|'
                                  r'\bit\s+(?:is|was|has\s+been)\s+(?:suggested|proposed|conjectured)\b', re.I)
DUBBIO = re.compile(r'\b(perhaps|possibly|maybe|conceivably|(?-i:may|might|could))\b|' + PROPOSTA_IMPERSONALE.pattern, re.I)
PROBABILE = re.compile(r'\b(probably|likely)\b', re.I)
INTERROMPE = re.compile(r'\b(or|compare|cf|cognates?|related|see|akin|influenced|contamination|alongside|versus|vs)\b', re.I)
# «a reduplicated derivative of *keh₂n-» (*kekoh₂n-, ciconia), «a causative of *h₂erk-» (*arkeō): la catena prosegue come
# con «from»
PROSEGUE = re.compile(r'\b(from|via|through|ultimately)\b|\b(?:derivative|causative|denominative|iterative|frequentative|'
                      r'intensive|desiderative)\s+of\b|'
                      # «through Spanish cornizo < Vulgar Latin *corniceus» (corniso): «<» è «from»
                      r'^\s*<\s*$', re.I)
DERIVATO_DI = re.compile(r'\b(?:derivative|causative|denominative|iterative|frequentative|intensive|desiderative)\s+of\b', re.I)
# le altre ipotesi di un'etimologia discussa: «or maybe from French page», «Alternatively from Latin patiēns» (pazzo)
ALTERNATIVA = re.compile(r'\b(or|alternatively|otherwise|another|others|other\s+(?:scholars|sources|theor\w+|views?|hypothes\w+)|'
                         # «Older theories derived the word from *pleh₂k-» (plaudo): una teoria superata, accanto alla catena
                         r'(?:older|earlier|previous)\s+(?:theor\w+|etymolog\w+|explanations?|hypothes\w+|views?|scholars|proposals?)|'
                         # «Traditionally viewed as a δύο + -τερος, but possibly from *dews-» (δεύτερος); non «but possibly
                         # ultimately from», che prosegue la catena
                         r'but(?=\s+(?:possibly|perhaps|probably|maybe)\s+(?:from|an?)\s)|'
                         r'(?:alternative|different)\s+(?:theor\w+|etymolog\w+|explanations?|hypothes\w+|derivations?|views?|proposals?|origins?))\b', re.I)
# un'altra ipotesi dichiarata come tale («De Vaan offers an alternative etymology where portiō would instead be a
# … compound of prō + ratiō»; «A different theory relates it to *s(w)okʷós», αἷμα): vale anche quando l'ipotesi
# principale è scritta solo a parole
ALTERNATIVA_FORTE = re.compile(r'\b(?:alternatively|(?:alternative|different)\s+(?:theor|etymolog|explanation|hypothes|derivation|view|proposal|origin)\w*|'
                               r'another\s+(?:theor|etymolog|explanation|hypothes|view|possibilit|suggestion|proposal)\w*|'
                               r'other\s+(?:scholars|sources|theor\w+|views?|hypothes\w+)|according\s+to\s+others|'
                               r'(?:older|earlier|previous)\s+(?:theor\w+|etymolog\w+|explanations?|hypothes\w+|views?|scholars|proposals?))\b', re.I)
# le parole che fanno di una frase un'ipotesi sull'origine («perhaps an alteration of newie», «related to … pars»)
IPOTESI = re.compile(r'\b(?:from|related|alteration|blend|compound|derived?|derivation|borrow\w*|shortening|clipping|'
                     r'variant|connected|connection|akin|root|reflex\w*)\b', re.I)
# l'etimologia discussa: la pagina elenca proposte diverse, nessuna accolta («Of uncertain origin; proposed derivations
# include: * … * …», laedo; «Etymology proposals * Pinault … * Szemerényi …», *bʰréh₂tēr)
PROPOSTE = re.compile(r'\bproposed\s+(?:derivations?|etymolog(?:y|ies)|explanations?|origins?|sources?|connections?)\s+include|'
                      r'\betymolog(?:y|ical)\s+proposals?\b|\b(?:proposals|theories|hypotheses|suggestions|explanations)\s+include\b|'
                      r'\b(?:multiple|several|various|numerous|competing)\s+(?:attempts|proposals|theories|etymologies|hypotheses|'
                      r'explanations|suggestions)\b|'
                      # «Attempts for native etymology include: * …» (*duma)
                      r'\battempts\s+(?:for|at|of)\b[^.:\n]{0,60}\binclude\b|'
                      # «Uncertain; multiple origins have been suggested, but none has received widespread approval» (*-astrijā)
                      r'\b(?:multiple|several|various|numerous|different)\s+origins\s+have\s+been\s+(?:suggested|proposed)\b|'
                      # un elenco introdotto da «possibly:» (Κολάξαϊς: «Borrowed from Proto-Scythian, possibly:\n* …\n* …»)
                      r'\b(?:possibly|perhaps|probably)\s*:(?=[ \t]*\n[ \t]*\*)|'
                      # il dubbio seguito da un elenco a punti: «The exact derivation is uncertain.\n* Ostensibly from *ulbanduz.
                      # * … * Lehmann … *elpanduz» (𐌿𐌻𐌱𐌰𐌽𐌳𐌿𐍃)
                      r'\b(?:exact|precise)\s+(?:derivation|origin|etymology)\s+is\s+(?:uncertain|unclear|unknown|disputed|debated)\b'
                      r'(?=[^\n]*\n[ \t]*\*)|'
                      # «Disputed; two etymologies are plausible: * From *polnos … * From *put-» (pullus)
                      r'\b(?:two|three|four|several|multiple)\s+(?:etymologies|theories|explanations|hypotheses|derivations)\s+'
                      r'(?:are|have\s+been|exist)\b', re.I)
# le proposte scritte in prosa all'inizio di un'etimologia incerta: «Uncertain. Some sources say the interjection … derives
# ultimately from German autsch … However, others say …» (ouch), «Of unclear origin. Thought to derive either from
# dialectal охи́нить … or from … афинейский» (ахинея). Valgono solo subito dopo il dubbio, prima di ogni etimo: altrove
# «Some sources say» segue la catena principale e ne apre un'alternativa (ALTERNATIVA, «others»)
PROPOSTE_IN_PROSA = re.compile(r'^\W*(?:(?:of\s+)?(?:uncertain|unclear|unknown|obscure|disputed|debated)(?:\s+(?:origin|etymology))?|'
                               r'origin\s+(?:uncertain|unclear|unknown|obscure|disputed))\s*[.;:,]\s*'
                               r'(?=(?:some|several|many|various)\s+(?:sources|scholars|authors|linguists|etymologists|researchers)\s+'
                               r'(?:say|suggest|claim|derive|propose|believe|connect|consider|think)\b|'
                               r'(?:it\s+is\s+|is\s+)?(?:thought|said|believed|claimed|supposed|considered)\s+to\s+(?:derive|come|be\s+derived|'
                               r'stem)\s+(?:either\s+)?from\b)', re.I)
# «none of the speculation regarding its origin is convincing»: nessuna proposta vale più di «incerta»
NESSUNA_CONVINCE = re.compile(r'\bnone\s+of\s+the\b[^.]{0,120}?\b(?:is|are|seems?|appears?)\s+(?:entirely\s+|wholly\s+|fully\s+|very\s+)?'
                              r'(?:convincing|satisfactory|compelling|certain|generally\s+accepted)|'
                              r'\bno\s+(?:convincing|satisfactory|generally\s+accepted)\s+(?:etymology|explanation|proposal|derivation)|'
                              r'\bnone\s+(?:of\s+them\s+)?has\s+(?:received|gained|found)\s+(?:widespread|general|wide|universal)\s+'
                              r'(?:approval|acceptance|support)', re.I)
# la coda di un composto che spiega un etimo più lontano: «from Latin chamūlcus, from χαμουλκός, from χθών + ἑλκέω»
# (camion), «*deh₂y-dʰeh₁-e/o-, a compound of *deh₂y- + *dʰeh₁-» (laedo), «*prōrāre < *prō ōrāre, i.e. from prō + ōrō»
CODA_LONTANA = re.compile(r'(?:,\s*(?:(?:ultimately|probably|possibly|perhaps|itself)\s+)?(?:from|(?:a\s+)?(?:compound|blend|univerbation|'
                          r'combination)\s+of)|\bi\.\s?e\.,?\s*(?:from|(?:a\s+)?(?:compound|blend)\s+of)?|<)\s*$', re.I)
# una voce di elenco: «* From …», e anche «\n*From …» senza lo spazio (degë), ma solo davanti a una maiuscola: una forma
# ricostruita a inizio riga («\n*dwi- …») non è una voce di elenco
# (e «# …», l'elenco numerato: pelandrone «Proposed derivations include: # A Northern blend … # A derivative of …»)
SEGNO_LISTA = re.compile(r'(?:^|(?<=\s))[*#]\s|\n[ \t]*\*(?=[A-Z])')
# un'analisi della parola stessa, non un'altra ipotesi sulla sua origine: «from Old French deshoneste, equivalent to
# dis- + honesty or dishonest + -y» (dishonesty), «By surface analysis, ob- + audiō», «synchronically», «structurally»
ANALISI = re.compile(r'\b(?:equivalent|equal)\s+to\b|\bsurface\s+analysis\b|\bsynchronic(?:al(?:ly)?)?\b|\bstructurally\b|'
                     r'\banaly[sz](?:ed|able)\s+as\b', re.I)
# la proposta che la pagina preferisce («This is tentatively favored by De Vaan», nuntius; «The first (and more
# probable) one», suka lettone) e quelle che scarta («Less likely, from Gothic …», amainar; «rejected by De Vaan»)
PREFERITA = re.compile(r'\b(?:more|most)\s+(?:probable|likely|plausible|convincing)\b|\b(?:favou?red|preferred|preferable)\b', re.I)
# la preferenza detta con un verbo: «Beekes appears to favor this derivation» (οὐρανός)
PREFERITA_VERBO = re.compile(r'\b(?:appears?|seems?|tends?)\s+to\s+(?:favou?r|prefer)\b|\bfavou?rs\s+this\b', re.I)
# la preferenza negata: «This is not favored by Beekes» (οὐρανός) scarta la proposta, non la preferisce
PREFERITA_NEGATA = re.compile(r'\bnot\s+(?:be\s+)?(?:\w+\s+)?(?:favou?red|preferred|preferable|accepted)\b', re.I)
SCARTATA = re.compile(r'\b(?:less|least)\s+(?:probable|likely|plausible|convincing)\b|'
                      r'\b(?:unlikely|improbable|implausible|rejected|discarded|doubtful|disfavou?red)\b|' + PREFERITA_NEGATA.pattern, re.I)
# un etimo che il testo smentisce: «Erroneously perceived as …», «not from X», «unrelated to X» (non «not directly from»,
# né «folk etymology», che spesso è la storia vera della parola)
# (non «erroneously for araracanga» (aracanga): l'avverbio qualifica la grafia della forma citata, non la derivazione)
GRAFIA_ERRATA = re.compile(r'\b(?:erroneously|wrongly|mistakenly|incorrectly|falsely)\s+(?:for|spelled|spelt|written|transcribed|printed|copied)\b', re.I)
NEGATA = re.compile(r'\b(?:erroneously|wrongly|mistakenly|incorrectly|falsely)\b(?!\s+(?:for|spelled|spelt|written|transcribed|printed|copied)\b)|'
                    r'\bnot\s+(?:derived\s+)?from\b|'
                    r'\b(?:unrelated|not\s+related|not\s+connected)\s+(?:to|with)\b', re.I)
# una parola condivisa da più lingue, di cui il testo confronta le forme (affini_non_etimi)
PAROLA_CONDIVISA = re.compile(r'\bwanderw[oö]rt|\bculture\s+word|\bKulturwort', re.I)
# una parola d'esempio nella pagina di un affisso
ESEMPIO = re.compile(r'\b(?:such\s+as|e\.\s?g\.|for\s+(?:example|instance)|analy[sz]\w*\s+of)\b', re.I)
# il dubbio di alcuni non scarta la proposta: «One possibility is from *seh₂y- …, although some sources reject this as
# phonologically improbable. A different theory …» (αἷμα): la prima resta la principale
DUBBIO_DI_ALCUNI = re.compile(r'\b(?:although|though|but|while|whereas)\s+(?:some|certain|several|other)\s+'
                              r'(?:sources|scholars|authors|linguists|researchers)\b[^.;]*', re.I)


def negata(t):
    """Il testo smentisce l'etimo che segue (NEGATA), ma non con un condizionale: «If not from an unknown stratum,
    perhaps … from *pignari» (pignata), «If not from Latin ante, otherwise retained from antae» (antu) propongono
    l'etimo, «unless from X» pure."""
    for m in NEGATA.finditer(t):
        if not re.search(r'\b(?:if|unless)\s+$', t[:m.start()], re.I):
            return True
    return False


def scartata(t):
    return bool(SCARTATA.search(DUBBIO_DI_ALCUNI.sub(' ', t)))


# una forma più antica della stessa parola: «From earlier Feldweibel», «From an unattested earlier *κουρόγιδο, itself
# from …», «Shift from older reading ebōshi, itself a compound of …»
# Solo «from (an) (unattested) earlier/older …»: «Attested earlier in sailors' slang, from …» non nomina una forma più
# antica, e «from unattested Vulgar Latin *X, from A + B» è il composto di *X, un'altra parola
PIU_ANTICA = re.compile(r'\bfrom\s+(?:an?\s+)?(?:unattested\s+)?(?:earlier|older)\b', re.I)
# «Identical as above, but alternatively reconstructed as …»: la proposta ripete quella di prima
COME_SOPRA = re.compile(r'\b(?:identical|same)\s+as\s+above\b|^\s*as\s+above\b', re.I)
DERIVA = re.compile(r'\b(from|borrow\w*|deriv\w*|loan\w*)\b', re.I)
# un etimo proposto per una forma della catena, senza «from»: «From Proto-Italic *aptos, which has been connected to the
# root Proto-Indo-European *h₂ep- … or to …» (aptus). È un'ipotesi su *aptos, con certezza al massimo 2, e la catena finisce
COLLEGATO = re.compile(r'\b(?:has|have|had)\s+been\s+(?:connected|linked|traced|derived)\s+(?:to|with|from|back\s+to)\b|'
                       r'\b(?:connected|linked)\s+(?:to|with)\s+(?:the\s+)?(?:root|stem)\b', re.I)
CONFRONTO = re.compile(r'\b(compare|cf|cognates?|related|akin|see|influenced|contamination|alongside|versus|vs|parallel)\b', re.I)
# «First element con- derives from cum…»: da qui il testo spiega le parti del composto, non la parola
ELEMENTI = re.compile(r'\b(elements?|components?|constituents?)\b|\b(first|second|third|latter|former)\s+(part|member|half)\b', re.I)


# l'accorciamento di un composto al suo primo elemento: «Shortening of Hamburger sandwich, Hamburger steak, etc., the
# first element borrowed from German Hamburger» (hamburger): il primo elemento è l'etimo della parola
ACCORCIAMENTO_DEL_PRIMO = re.compile(r'^\W*(?:shortening|clipping|ellipsis|short\s+for)\b(?:\s+of)?(?:[^.;]|\betc\.)*\bthe\s+first\s+element\b', re.I)


def prima_forma(termine):
    """La prima di due forme ricostruite nello stesso argomento, senza il separatore: «*ahýh ~ *aíh» → «*ahýh», «*čajiti
    and *tajiti» → «*čajiti», «*h₂eḱ-i-l-o- or …» → «*h₂eḱ-i-l-o-», «*kankl-  *kantl-» → «*kankl-»."""
    prima = re.split(r'\s+(?=\*)', termine, maxsplit=1)[0]
    return re.sub(r'(?:\s*(?:[~+:/,;]|\bor\b|\band\b))+\s*$', '', prima).strip()


def composto_di_catena(t, lingua_voce):
    """Un modello di catena con due forme ricostruite unite da «+» è un composto: «Inherited from Proto-Slavic *otъ- +
    *kolě» (відкіль), «Probably from Cumbric *bluch + *-an» (bluchan). Diventa un {{af}} con le parti nella lingua
    dell'etimo, come se il composto fosse scritto così; None se il modello non è di questo tipo."""
    a = t.get('a') or {}
    termine = (a.get('3') or '').strip() or (a.get('4') or '').strip()
    lingua = codice_lingua(a.get('2'))
    if t.get('n') not in CATENA or t.get('n') == 'radice' or not lingua or not re.search(r'\s\+\s', termine):
        return None
    parti = [x.strip() for x in re.split(r'\s\+\s', senza_modificatori(termine))]
    if len(parti) < 2 or not all(re.fullmatch(r'\*\S+', x) for x in parti):
        return None
    nuovo = {'1': lingua_voce}
    for i, x in enumerate(parti, 2):
        nuovo[str(i)] = f'{lingua}:{x}'
    return {'n': 'af', 'a': nuovo, 'e': t.get('e') or ''}


def tipo_generico(tipo):
    """Il tipo meno preciso va dopo: «eredita» prima di «generico» per lo stesso etimo."""
    return tipo in ('generico', 'derivazione')


# il dubbio sull'etimo dell'ultimo anello, prima di un «but perhaps from»: la proposta è sua, non della parola
BUT_SULL_ANELLO = re.compile(r'\b(?:further|ultimate|beyond)\b|\b(?:of|with)\s+(?:uncertain|unknown|unclear|obscure|disputed|debated)\s+'
                             r'(?:derivation|origin|etymology)\b|\bitself\s+of\s+(?:uncertain|unknown|unclear|obscure)\b', re.I)


def teoria_su_un_altra_radice(connettore):
    """L'ultima frase del connettore propone un etimo («Kloekhorst derives it instead from», «argues for … from»), non
    un confronto: «From *bʰer-. Related to *bʰerǵʰ-» o «Compare *bʰerǵʰ-» accostano due radici, non sono due teorie."""
    ultima = re.split(r'[.;]\s+', connettore)[-1]
    return bool(re.search(r'\b(?:from|deriv\w*|argu\w*)\b', ultima, re.I)) and not INTERROMPE.search(ultima) \
        and not CONFRONTO.search(ultima)


def alternativa_vera(s, prima=''):
    """Il testo apre un'altra ipotesi (ALTERNATIVA), non solo due forme dello stesso passo unite da «or»: «From Middle Low
    German vorich or German vorig, from vor + -ig» (forrige), «the inconjugable verb or phrase حَبَّذَا» (حبذ), «from
    Proto-Celtic *stātlā or *stādlā (“heel”), from …» (sawdl) dicono una cosa sola sull'origine; «or from Latin chamūlcus»,
    «or maybe from French page» no."""
    for m in ALTERNATIVA.finditer(s):
        if m.group().lower() == 'but' and BUT_SULL_ANELLO.search(prima + ' ' + s[:m.start()]):
            # «from Old English croft; further etymology uncertain, but possibly from *kruftaz» (croft): il «but» parla
            # dell'etimo dell'etimo e la catena prosegue, non è un'altra ipotesi sulla parola. Anche quando il dubbio sta in
            # un modello prima del connettore («{{unc|title=Further origin uncertain}}, but possibly from λιγυρός», ligroin:
            # prima, la frase della voce) o è detto dell'anello («*malnos, of uncertain derivation, but perhaps from *mel-»)
            continue
        if m.group().lower() != 'or' or not s[m.end():].strip():
            return True             # «Umsicht + -ig or {{af|um-|sichtig}}»: dopo «or» viene il modello dell'altra ipotesi
        dopo = s[m.end():]
        # «or less likely from о- + зло́бить» (озлобить), «or simply Gottschee + -er» (Gottscheer), «or backformed from
        # Holzrechtler» (Rechtler), «or, if the alternative reconstruction … is correct» (*þakwōną), «; or * from
        # ξενηλατεῖν + -ία» in un elenco a punti (ξενηλασία), «or **vi-» (Hydarnes): un'altra ipotesi anche così.
        # «or *stādlā» (sawdl), senza il segno di elenco, resta la stessa forma in due grafie
        if re.match(r'\s*,?\s*(?:(?:less|more)\s+(?:likely|probabl[ey])|simply|equally)\b', dopo, re.I) \
                or re.match(r'\s*,?\s*(?:back-?formed|back-?formation|if)\b', dopo, re.I) \
                or re.match(r'\s*(?:\*\s|\*\*)', dopo):
            return True
        # («or compound of маст + оба», мостоба: un'altra analisi è un'altra ipotesi)
        if re.match(r'\s*,?\s*(?:else\s+)?(?:from|via|through|perhaps|possibly|maybe|probably|alternatively|borrowed|derived|'
                    r'inherited|formed|coined|created|made|built|composed|compound|blend|combination|univerbation|derivative|'
                    r'calque|clipping|shortening|contraction|by|as|rather|directly|ultimately|it|its|itself|is|was|'
                    r'a|an|the|to)\b', dopo, re.I):
            return True
    return False


def etimo_di_un_esempio(frase):
    """Nella pagina di un affisso, l'etimo che segue una parola d'esempio (ESEMPIO) spiega l'esempio: «A new formation from
    words such as ion, from Ancient Greek -ου» (-on), «diminutives such as libellus (liber + -lus)» (-ellus). Non quando
    il testo torna all'affisso: «names such as Friedrich and Heinrich, ultimately from *rīks» (-rich), «such as
    Belarusian -віч …, all from *-vъ» (-vitz), o quando l'esempio sta in un inciso chiuso prima dell'etimo, o quando gli esempi illustrano un affisso nominato prima («Germanic name
    suffix -lind, -linde, such as Sieglinde and Dietlinde, from *linþiz», -inda)."""
    m = None
    for m in ESEMPIO.finditer(frase):
        pass
    if m is None:
        return False
    dopo = frase[m.end():]
    if re.search(r'\b(?:ultimately|eventually|originally|all|both|each)\b[^.;]*\bfrom\s*$', dopo, re.I):
        return False
    prima = frase[:m.start()]
    profondita = 0
    for c in dopo:
        profondita += (c == '(') - (c == ')')
        if profondita < 0:
            break
    if profondita < 0:
        # l'esempio sta in una parentesi che si chiude prima dell'etimo: «earlier -astrī (… they see this form surviving
        # in relics such as Old English eowestre) suffixed with *-jā, from Proto-Germanic *-astriją» (*-astrijā)
        return False
    if re.search(r'\bfrom\s*$', dopo, re.I) and re.search(r'\b(?:suffix|prefix|affix|ending|infix|circumfix)\b', prima, re.I) \
            and not re.search(r'\bwords?\b', prima, re.I):
        return False
    return True


def senza_incisi(s):
    """Il testo senza le glosse tra virgolette e senza le parentesi (anche annidate)."""
    s = re.sub(r'[“"‘][^”"’]*[”"’]', ' ', s)
    while re.search(r'\([^()]*\)', s):
        s = re.sub(r'\([^()]*\)', ' ', s)
    return s


def inizio_frase(testo, pos):
    """Dove comincia la frase (o la voce di elenco, o la proposizione dopo un punto e virgola) che contiene pos. Un
    punto chiude una frase solo se dopo viene una maiuscola o una forma ricostruita: «i.e. from» non la chiude."""
    inizio = 0
    for m in re.finditer(r'\n|;|(?:^|(?<=\s))\*\s|\.\s+(?=[*“"]|[^\W\d_])', testo[:pos]):
        if m.group().startswith('.'):
            dopo = testo[m.end():m.end() + 1]
            if dopo and dopo not in '*“"' and not dopo.isupper():
                continue
        inizio = m.end()
    return inizio


def spiega_un_etimo_lontano(testo, pos, stessa_lingua=False):
    """Il composto (o la derivazione in affissi) che comincia in pos spiega un etimo più lontano della parola, non la
    parola: «… or from Latin chamūlcus, from Ancient Greek χαμουλκός, from χθών + ἑλκέω» (camion), «From *deh₂y-dʰeh₁-e/o-,
    a compound of *deh₂y- + *dʰeh₁-» (laedo), «The form *bʰréh₂ would itself derive from *bʰer- + *-éh₂» (*bʰréh₂tēr).
    «Recorded since 1579, from quag + mire» e «From out + doors» restano composti della parola. Con le parti nella lingua
    della parola (stessa_lingua) la coda «…, from A + B» non basta: «Calque of English tourist trap, from toeristen + val»,
    «From earlier Feldweibel, a compound of Feld + Weibel», «Alteration of doughnut, from dough + nut» analizzano la parola
    o una sua forma più antica, e la famiglia è quella giusta (sulla copia del 16 dicembre 2026 erano 245 dei 305
    composti accolti con quella coda); restano lontani solo con «itself», «i.e.» o «<» (ploro)."""
    s = senza_incisi(testo[inizio_frase(testo, pos):pos])
    s = re.sub(r'\b[Oo]f\s+(?:uncertain|unknown|obscure|unclear|disputed)\s+(?:origin|etymology)\b', ' ', s)
    # dopo «, or from» comincia un'altra ipotesi: «Either a noun formation of the verb avtale, itself a compound of av and
    # tale, or from av- + tale» (avtale), e conta solo il suo testo (camion: «or from Latin chamūlcus, from …, from A + B»)
    altra = None
    for altra in re.finditer(r'\bor\s+(?:else\s+)?(?:(?:perhaps|possibly|maybe|directly)\s+)?from\b', s, re.I):
        pass
    if altra:
        s = s[altra.start():]
    if re.search(r'\b(?:equivalent|equal|surface|analy[sz]\w*|literally)\b[^,;]*$', s, re.I):
        return False                    # «…, equivalent to A + B»: un'altra analisi della parola stessa
    # l'etimo vicino è una forma più antica della stessa parola («From earlier *oboizdijō, from …, from *ob- + *awizdijō»,
    # «From an unattested earlier *κουρόγιδο, itself from κουρεύω + γίδι»): il composto è della parola, come in
    # Feldwebel; non con «i.e.» o «<», che analizzano una forma di un'altra ipotesi (ploro)
    primo_tratto = re.split(r',|\bitself\b|<', s, maxsplit=1)[0]
    if PIU_ANTICA.search(primo_tratto) and not re.search(r'\bi\.\s?e\.|<', s, re.I):
        return False
    if re.search(r'\bitself\b', s, re.I):
        return True
    m = CODA_LONTANA.search(s)
    if not m or not re.search(r'(?:\bfrom\b|\bof\b|<)\s*\S', s[:m.start()], re.I):
        return False
    return not stessa_lingua or bool(re.search(r'\bi\.\s?e\.|<', m.group(), re.I))


def termine_di_catena(a):
    """Il modello di catena ha un termine ({{inh|it|la|aquila}}, {{inh|it|la-vul||*terraceus}}), non solo la lingua."""
    termine = (a.get('3') or '').strip() or (a.get('4') or '').strip()
    return bool(codice_lingua(a.get('2'))) and bool(termine) and termine != '-'


def solo_suffissi(parti):
    """Un «composto» di sole forme ricostruite che sono suffissi (*-nos + *-yos, ānniyos) non è un composto della parola.
    Le forme attestate no: -krotny + -ość (krotność), -ο- + -νόμος, -o- + -ploidy sono elementi con un senso pieno, e la
    parola sta nelle loro famiglie (elementi_di_composizione)."""
    return len(parti) >= 2 and all(p.startswith('*-') for p, _ in parti)


def analisi_della_parola(testo, pos):
    """L'etimo in pos sta in un'analisi della parola stessa («equivalent to …», «by surface analysis»), non in un'ipotesi
    sulla sua origine: dopo il segno dell'analisi la frase non torna a un etimo («…, equivalent to X, from Y» sì)."""
    s = senza_incisi(testo[inizio_frase(testo, pos):pos])
    m = None
    for m in ANALISI.finditer(s):
        pass
    # «or by surface analysis, from millar + -eiro» (milleiro): il «from» subito dopo il segno è dell'analisi; una frase
    # che comincia con il segno è tutta un'analisi («Structurally, from … compound of অ- + কম্প, or alternatively, from
    # prefixation অ- + কম্প», অকম্প)
    if m and not s[:m.start()].strip(' \n,;'):
        return True
    if m and ALTERNATIVA_FORTE.search(s[:m.start()]):
        return False                    # «Can alternatively be analysed as *new- + *-os» (*néwos): un'altra ipotesi
    return bool(m) and not DERIVA.search(re.sub(r'^[\s,]*from\b', ' ', s[m.end():], flags=re.I))


def voci_proposte(testo, inizio):
    """Le voci di un elenco di proposte, dal punto in cui comincia: il testo di ciascuna. L'ultima finisce con il suo
    capoverso: «Less likely related to *cu … is also unlikely», dopo l'elenco di *suka, parla di una terza proposta e non
    scarta la seconda."""
    pezzi = SEGNO_LISTA.split(testo[inizio:])
    return [p for p in (re.split(r'\n(?![ \t]*\*)', x, maxsplit=1)[0] for x in pezzi[1:]) if p.strip()]


def forme_di(testo):
    """Le forme ricostruite che un testo cita (*dwi-, *dȫgā-), senza la punteggiatura che le chiude."""
    return {re.sub(r'[.:;,)\]]+$', '', f) for f in re.findall(r'\*[^\s,;“”"]+', testo or '')} - {'*'}


def unici(archi, lessemi=None):
    """Gli archi di un'ipotesi senza etimi ripetuti (Φοῖνιξ, lis, snide: lo stesso etimo letto due volte), nell'ordine;
    con lessemi, anche senza gli etimi vuoti."""
    visti, out = set(), []
    for x in archi:
        if x['etimo'] in visti or (lessemi is not None and not (lessemi.get(x['etimo']) or {}).get('lemma')):
            continue
        visti.add(x['etimo'])
        out.append(x)
    return out


def nudo_per_confronto(t):
    """Minuscole, senza diacritici e senza l'asterisco: per cercare un lemma nel testo."""
    t = unicodedata.normalize('NFD', (t or '').lower().replace('*', ''))
    return ''.join(c for c in t if not unicodedata.combining(c))


def proposta_scelta(testo, inizio, elenco, viste):
    """Tra le proposte elencate, quella che resta l'ipotesi principale: (posizione in alternative, motivo) o None.
    Quella che il testo preferisce («tentatively favored by De Vaan», «the first (and more probable) one»), o l'unica che
    non scarta («Less likely, from Gothic …»); oppure la prima, se più di metà delle proposte cita la stessa forma
    ricostruita (degë: tre proposte su quattro arrivano a *dwi-; «Identical as above» ripete la proposta di prima)."""
    voci = voci_proposte(testo, inizio) if elenco else []

    def tratto(pos):
        if elenco:
            dentro = testo[inizio:pos]
            n = len(SEGNO_LISTA.findall(dentro))
            return voci[n - 1] if 0 < n <= len(voci) else ''
        fine = re.search(r'\n|\.\s+(?=[A-Z*])', testo[pos:])
        return testo[inizio_frase(testo, pos):pos + (fine.start() if fine else len(testo))]
    tratti = {num: tratto(pos) for num, (_, pos) in viste.items()}
    # la preferenza tra parentesi è di un confronto, non della proposta: «(the connection to the Balto-Slavic is
    # tentatively favored by Kroonen)» (*saiwalō) parla dei cognati, e la prima teoria resta in testa
    # («The first (and more probable) one», lv:suka, invece conta)
    def senza_confronti(t):
        return re.sub(r'\([^()]*\b(?:connection|cognates?|related|compare)\b[^()]*\)', ' ', t, flags=re.I)
    # «Beekes appears to favor this derivation» è una preferenza, «This is not favored by Beekes» no (οὐρανός: prima era
    # scelta la seconda teoria, quella che Beekes rifiuta)
    def preferita(t):
        t = senza_confronti(t)
        if PREFERITA_NEGATA.search(t):
            return None
        return 'preferita' if PREFERITA.search(t) else 'preferita_dal_verbo' if PREFERITA_VERBO.search(t) else None
    preferite = [num for num, t in tratti.items() if preferita(tratti[num]) and not scartata(t)]
    if len(preferite) == 1:
        return viste[preferite[0]][0], preferita(tratti[preferite[0]])
    tutte = voci or list(tratti.values())
    non_scartate = [j for j, t in enumerate(tutte, 1) if not scartata(t)]
    if not preferite and len(tutte) >= 2 and len(non_scartate) == 1 and non_scartate[0] in viste and \
            (elenco or tratti.get(non_scartate[0]) == tutte[non_scartate[0] - 1]):
        return viste[non_scartate[0]][0], 'unica_non_scartata'
    # senza elenco, le proposte dopo la prima dichiarate «a different theory», «another theory», «alternatively»: la
    # prima è la principale (αἷμα: *seh₂y-, e *s(w)okʷós «a different theory»)
    # (non quando dopo la prima un'altra spiegazione si dichiara più probabile: «One derives it from Albanian ljaj …
    # Other theories suggest … A more likely explanation may be a relation to the verb la», ro:lai)
    if not elenco and 1 in viste and len(viste) >= 2 and not scartata(tratti[1]) and not ALTERNATIVA_FORTE.search(tratti[1]) \
            and not re.search(r'\b(?:more|most)\s+(?:likely|probable|plausible)\b', testo[viste[1][1]:], re.I) \
            and all(ALTERNATIVA_FORTE.search(t) for num, t in tratti.items() if num != 1):
        return viste[1][0], 'prima_con_alternative'
    if elenco and 1 in viste and len(voci) >= 2:
        forme, prima = [], set()
        for t in voci:
            f = forme_di(t) | (prima if COME_SOPRA.search(t) else set())
            forme.append(f)
            prima = f
        if any(sum(1 for f in forme if x in f) * 2 > len(forme) for x in forme[0]):
            return viste[1][0], 'maggioranza'
    return None


def scrittura(t):
    """La scrittura della prima lettera di un testo (LATIN, GREEK, HANGUL, CJK…)."""
    return next((unicodedata.name(c, '').split(' ')[0] for c in t or '' if c.isalpha()), '')


def base_dal_testo(connettore, lingua_voce, parola):
    """La base di un'analisi in soli affissi che il modello non porta ma il testo sì: «Probably from manga (“sleeve”) +
    {{af|gl|-allo|-ón}}» (mangallón), «τροχ(ός) (troch(ós), “wheel”) as in τροχαία + {{af|el|-ο-|-νόμος}}» (τροχονόμος).
    La parola subito dopo «from» o all'inizio della frase, seguita solo dalle sue glosse e da «+»; nella scrittura della
    parola (agmatoploidy non prende «stem»). None se il testo non la dà."""
    m = re.search(r'(?:^|\bfrom\s+)([^\s,;:+]+)\s*((?:\([^()]*(?:\([^()]*\)[^()]*)*\)\s*)*)(?:as\s+in\s+\S+\s*(?:\([^()]*\)\s*)?)?\+\s*$',
                  connettore.strip(' \n') + ' ', re.I)
    if not m:
        return None
    b = m.group(1).replace('(', '').replace(')', '').strip('“”"\'.')
    if len(b) < 2 or b.startswith('-') or b.endswith('-') or not any(c.isalpha() for c in b):
        return None
    return b if scrittura(b) == scrittura(parola) else None


def seconda_ipotesi(testo, pos, connettore, espansione=''):
    """Il primo etimo che il parser legge è già un'ipotesi alternativa, perché quella principale è scritta solo a
    parole: «Traditionally related to … pars, possibly from *perh₂- … De Vaan offers an alternative etymology where portiō
    would instead be a … compound of prō + ratiō» (portio), o due ipotesi dubbie in fila, «perhaps an alteration of newie
    …; possibly a blend of newborn + baby» (newbie). Restituisce il segnale ('esplicita', 'dubbia') o None.
    Una seconda ipotesi dubbia che precisa la prima non è un'altra ipotesi: «probably from Germanic …. Perhaps from Old
    High German falco» (falco), «Probably from a Germanic language; perhaps from Proto-Germanic *gastiz» (gueste): la
    lingua dell'etimo (espansione) è già nominata prima, e l'etimo resta l'ipotesi principale."""
    inizio = inizio_frase(testo, pos)
    m = ALTERNATIVA_FORTE.search(senza_incisi(testo[inizio:pos]))
    if m and IPOTESI.search(senza_incisi(testo[:inizio]) + ' ' + senza_incisi(testo[inizio:pos])[:m.start()]):
        return 'esplicita'
    proposizioni = [x for x in re.split(r';|\.\s+(?=[A-Z*])', senza_incisi(connettore)) if x.strip()]
    if len(proposizioni) >= 2 and re.match(r'\s*(?:(?:or|and)\s+)?(?:perhaps|possibly|maybe|alternatively)\b', proposizioni[-1], re.I):
        dubbie = [x for x in proposizioni[:-1] if (DUBBIO.search(x) or PROBABILE.search(x)) and IPOTESI.search(x)]
        # i nomi con la maiuscola nelle ipotesi di prima (non la prima parola della proposizione: «Probably»)
        nominate = {w.lower()[:6] for x in dubbie for w in re.findall(r'(?<=[\s-])[A-Z]\w{3,}', x.strip())}
        lingua_etimo = {w.lower()[:6] for w in re.findall(r'[A-Z][\w]{3,}', re.split(r'[*(“]', espansione)[0])}
        if dubbie and not (nominate & lingua_etimo):
            return 'dubbia'
    return None

# una prima teoria scritta solo a parole: «From *(H)yeh₁- (“to throw”).» (iacio), «From earlier *agjō, from *h₁eǵ-» (*ajjō)
PRIMA_A_PAROLE = re.compile(r'^\W*(?:(?:derived|inherited)\s+)?from\s+(?:(?:an?\s+)?(?:unattested\s+)?(?:earlier|older)\s+)?\*\S', re.I)


def prima_teoria_a_parole(testo, pos):
    """Il testo prima della frase del primo etimo letto, se è una teoria sull'origine scritta senza modello e la frase
    del primo etimo ne propone un'altra («Schrijver and De Vaan, however, derive the term from Proto-Italic *jak-i-»,
    iacio; «The word may have regularly developed from Proto-Indo-European *Hǵye-», *ajjō): allora quell'etimo è una
    seconda teoria, non l'ipotesi principale. Solo con una forma ricostruita subito dopo «From», e solo se la frase dopo
    porta un contrasto o un dubbio; None altrimenti."""
    inizio = inizio_frase(testo, pos)
    if inizio == 0 or not PRIMA_A_PAROLE.match(testo[:inizio]):
        return None
    frase = senza_incisi(testo[inizio:pos])
    if not (re.search(r'\b(?:however|instead|but|alternatively|others?)\b', frase, re.I) or DUBBIO.search(frase)
            or DUBBIO_FORTE.search(frase)):
        return None
    return testo[:inizio]


# Lingue più frequenti nelle etimologie italiane: nome e sigla in italiano e inglese, genealogia, luogo indicativo.
# Le altre vengono create con il nome inglese ricavato dalle espansioni, da rivedere.
CURATE = {
    'la-lat': ('latino tardo', 'lat. tardo', 'Late Latin', 'LL', 'indoeuropea', 'italica', None, 'la', None, None),
    'la-cla': ('latino classico', 'lat. class.', 'Classical Latin', 'CL', 'indoeuropea', 'italica', None, 'la', None, None),
    'la-new': ('latino moderno', 'lat. mod.', 'New Latin', 'NL', 'indoeuropea', 'italica', None, 'la', None, None),
    'la-ecc': ('latino ecclesiastico', 'lat. eccl.', 'Ecclesiastical Latin', 'EL', 'indoeuropea', 'italica', None, 'la', None, None),
    'la-eme': ('latino altomedievale', 'lat. altomed.', 'Early Medieval Latin', 'EML', 'indoeuropea', 'italica', None, 'la', None, None),
    'la-pre': ('latino preclassico', 'lat. precl.', 'Old Latin', 'OL', 'indoeuropea', 'italica', None, 'la', None, None),
    'roa-oit': ('italiano antico', 'it. ant.', 'Old Italian', 'OIt.', 'indoeuropea', 'italica', None, 'it', None, None),
    'grc-koi': ('greco della koinè', 'gr. koinè', 'Koine Greek', 'Koine', 'indoeuropea', 'ellenica', None, 'grc', None, None),
    # le parole scritte nel sillabario cipriota (Wiktionary le mette sotto il greco antico): una varietà a sé
    'grc-arp': ('greco arcadocipriota', 'gr. arcadocipr.', 'Arcadocypriot Greek', 'Arcadocypr.', 'indoeuropea', 'ellenica', None, 'grc', 35.0, 33.0),
    'gkm': ('greco bizantino', 'gr. biz.', 'Byzantine Greek', 'ByzGk.', 'indoeuropea', 'ellenica', 'grc', None, 41.01, 28.98),
    'el': ('greco moderno', 'gr. mod.', 'Greek', 'ModGk.', 'indoeuropea', 'ellenica', 'gkm', None, 37.98, 23.73),
    'grk-pro': ('protoellenico', 'protoellen.', 'Proto-Hellenic', 'PHel.', 'indoeuropea', 'ellenica', 'ine-pro', None, None, None),
    'frm': ('francese medio', 'fr. medio', 'Middle French', 'MFr.', 'indoeuropea', 'italica', 'fro', None, 48.86, 2.35),
    'pro': ('occitano antico', 'occ. ant.', 'Old Occitan', 'OOcc.', 'indoeuropea', 'italica', 'la', None, 43.60, 1.44),
    'oc': ('occitano', 'occ.', 'Occitan', 'Occ.', 'indoeuropea', 'italica', 'pro', None, 43.60, 1.44),
    'ca': ('catalano', 'cat.', 'Catalan', 'Cat.', 'indoeuropea', 'italica', 'la', None, 41.39, 2.17),
    'scn': ('siciliano', 'sic.', 'Sicilian', 'Sic.', 'indoeuropea', 'italica', 'la', None, 38.12, 13.36),
    'vec': ('veneto', 'ven.', 'Venetan', 'Ven.', 'indoeuropea', 'italica', 'la', None, 45.44, 12.33),
    'nap': ('napoletano', 'nap.', 'Neapolitan', 'Nap.', 'indoeuropea', 'italica', 'la', None, 40.85, 14.27),
    'lmo': ('lombardo', 'lomb.', 'Lombard', 'Lmo.', 'indoeuropea', 'italica', 'la', None, 45.46, 9.19),
    'lij': ('ligure', 'lig.', 'Ligurian', 'Lij.', 'indoeuropea', 'italica', 'la', None, 44.41, 8.93),
    'fur': ('friulano', 'friul.', 'Friulian', 'Fur.', 'indoeuropea', 'italica', 'la', None, 46.06, 13.24),
    'sc': ('sardo', 'sardo', 'Sardinian', 'Srd.', 'indoeuropea', 'italica', 'la', None, 40.10, 9.00),
    'pms': ('piemontese', 'piem.', 'Piedmontese', 'Pms.', 'indoeuropea', 'italica', 'la', None, 45.07, 7.69),
    'egl': ('emiliano', 'emil.', 'Emilian', 'Egl.', 'indoeuropea', 'italica', 'la', None, 44.49, 11.34),
    'rgn': ('romagnolo', 'romagn.', 'Romagnol', 'Rgn.', 'indoeuropea', 'italica', 'la', None, 44.22, 12.04),
    'co': ('corso', 'corso', 'Corsican', 'Co.', 'indoeuropea', 'italica', 'la', None, 42.15, 9.10),
    'ro': ('romeno', 'rom.', 'Romanian', 'Rom.', 'indoeuropea', 'italica', 'la', None, 44.43, 26.10),
    'osp': ('spagnolo antico', 'sp. ant.', 'Old Spanish', 'OSp.', 'indoeuropea', 'italica', 'la', None, 40.42, -3.70),
    'itc-ola': ('latino arcaico', 'lat. arc.', 'Old Latin', 'OL', 'indoeuropea', 'italica', 'itc-pro', None, 41.89, 12.49),
    'osc': ('osco', 'osco', 'Oscan', 'Osc.', 'indoeuropea', 'italica', 'itc-pro', None, 41.00, 14.50),
    'xum': ('umbro', 'umbro', 'Umbrian', 'Umb.', 'indoeuropea', 'italica', 'itc-pro', None, 43.10, 12.39),
    'enm': ('inglese medio', 'ingl. medio', 'Middle English', 'ME', 'indoeuropea', 'germanica', 'ang', None, 51.51, -0.13),
    'xno': ('anglonormanno', 'anglonorm.', 'Anglo-Norman', 'AN', 'indoeuropea', 'italica', 'fro', None, 51.51, -0.13),
    'goh': ('alto tedesco antico', 'a. ted. ant.', 'Old High German', 'OHG', 'indoeuropea', 'germanica', 'gmw-pro', None, 49.80, 8.60),
    'gmh': ('medio alto tedesco', 'm. a. ted.', 'Middle High German', 'MHG', 'indoeuropea', 'germanica', 'goh', None, 49.80, 9.00),
    'gmw-pro': ('protogermanico occidentale', 'protogerm. occ.', 'Proto-West Germanic', 'PWG', 'indoeuropea', 'germanica', 'gem-pro', None, None, None),
    'frk': ('francone', 'franc.', 'Frankish', 'Frk.', 'indoeuropea', 'germanica', 'gmw-pro', None, 51.00, 6.50),
    'lng': ('longobardo', 'longob.', 'Lombardic', 'Lng.', 'indoeuropea', 'germanica', 'gmw-pro', None, 45.19, 9.16),
    'got': ('gotico', 'got.', 'Gothic', 'Goth.', 'indoeuropea', 'germanica', 'gem-pro', None, 43.50, 25.50),
    'non': ('norreno', 'norr.', 'Old Norse', 'ON', 'indoeuropea', 'germanica', 'gem-pro', None, 60.00, 10.00),
    'nl': ('olandese', 'oland.', 'Dutch', 'Du.', 'indoeuropea', 'germanica', 'dum', None, 52.37, 4.90),
    'dum': ('neerlandese medio', 'neerl. medio', 'Middle Dutch', 'MDu.', 'indoeuropea', 'germanica', 'gmw-pro', None, 51.05, 3.72),
    'gem': ('germanico', 'germ.', 'Germanic', 'Gmc.', 'indoeuropea', 'germanica', None, None, None, None),
    'cel-pro': ('protoceltico', 'protocelt.', 'Proto-Celtic', 'PCelt.', 'indoeuropea', 'celtica', 'ine-pro', None, None, None),
    'cel-gau': ('gallico', 'gall.', 'Gaulish', 'Gaul.', 'indoeuropea', 'celtica', 'cel-pro', None, 46.50, 3.50),
    'xtg': ('gallico transalpino', 'gall. transalp.', 'Transalpine Gaulish', 'TGaul.', 'indoeuropea', 'celtica', 'cel-pro', None, 46.50, 3.50),
    'xcg': ('gallico cisalpino', 'gall. cisalp.', 'Cisalpine Gaulish', 'CGaul.', 'indoeuropea', 'celtica', 'cel-pro', None, 45.46, 9.19),
    'he': ('ebraico', 'ebr.', 'Hebrew', 'Heb.', 'afroasiatica', 'semitica', 'hbo', None, 31.78, 35.22),
    'hbo': ('ebraico biblico', 'ebr. bibl.', 'Biblical Hebrew', 'BHeb.', 'afroasiatica', 'semitica', None, None, 31.78, 35.22),
    'arc': ('aramaico', 'aram.', 'Aramaic', 'Aram.', 'afroasiatica', 'semitica', None, None, 33.51, 36.29),
    'syc': ('siriaco', 'sir.', 'Classical Syriac', 'Syr.', 'afroasiatica', 'semitica', 'arc', None, 37.16, 38.79),
    'akk': ('accadico', 'acc.', 'Akkadian', 'Akk.', 'afroasiatica', 'semitica', None, None, 32.54, 44.42),
    'egy': ('egizio', 'eg.', 'Egyptian', 'Egy.', 'afroasiatica', 'egizia', None, None, 29.85, 31.25),
    'cop': ('copto', 'copto', 'Coptic', 'Copt.', 'afroasiatica', 'egizia', 'egy', None, 25.70, 32.64),
    'ota': ('turco ottomano', 'tur. ott.', 'Ottoman Turkish', 'Ott.', 'turca', 'oghuz', None, None, 41.01, 28.98),
    'tr': ('turco', 'turco', 'Turkish', 'Tr.', 'turca', 'oghuz', 'ota', None, 39.93, 32.86),
    'hi': ('hindi', 'hindi', 'Hindi', 'Hin.', 'indoeuropea', 'indoiranica', None, None, 28.61, 77.21),
    'ja': ('giapponese', 'giapp.', 'Japanese', 'Jpn.', 'giapponica', None, None, None, 35.68, 139.69),
    'zh': ('cinese', 'cin.', 'Chinese', 'Chi.', 'sinotibetana', None, None, None, 39.90, 116.40),
    'nah': ('nahuatl', 'nahuatl', 'Nahuatl', 'Nah.', 'uto-azteca', None, None, None, 19.43, -99.13),
    'qu': ('quechua', 'quechua', 'Quechua', 'Que.', 'quechua', None, None, None, -13.53, -71.97),
    'mul': ('translinguistico', 'transl.', 'Translingual', 'Transl.', None, None, None, None, None, None),
    'ett': ('etrusco', 'etr.', 'Etruscan', 'Etr.', 'tirrenica', None, None, None, 42.42, 11.87),
    'sq': ('albanese', 'alb.', 'Albanian', 'Alb.', 'indoeuropea', 'albanese', None, None, 41.33, 19.82),
    'hu': ('ungherese', 'ungh.', 'Hungarian', 'Hun.', 'uralica', None, None, None, 47.50, 19.04),
    'pl': ('polacco', 'pol.', 'Polish', 'Pol.', 'indoeuropea', 'slava', 'sla-pro', None, 52.23, 21.01),
    'cs': ('ceco', 'ceco', 'Czech', 'Cz.', 'indoeuropea', 'slava', 'sla-pro', None, 50.08, 14.44),
    'sl': ('sloveno', 'slov.', 'Slovene', 'Sln.', 'indoeuropea', 'slava', 'sla-pro', None, 46.06, 14.51),
    'sh': ('serbocroato', 'serbocr.', 'Serbo-Croatian', 'SC', 'indoeuropea', 'slava', 'sla-pro', None, 44.79, 20.45),
    'cu': ('slavo ecclesiastico antico', 'sl. eccl. ant.', 'Old Church Slavonic', 'OCS', 'indoeuropea', 'slava', 'sla-pro', None, 41.12, 20.80),
    'ine-bsl-pro': ('protobaltoslavo', 'protobaltosl.', 'Proto-Balto-Slavic', 'PBS', 'indoeuropea', 'slava', 'ine-pro', None, None, None),
    'iir-pro': ('protoindoiranico', 'protoindoir.', 'Proto-Indo-Iranian', 'PII', 'indoeuropea', 'indoiranica', 'ine-pro', None, None, None),
    'peo': ('antico persiano', 'ant. pers.', 'Old Persian', 'OPers.', 'indoeuropea', 'indoiranica', 'iir-pro', None, 29.94, 52.89),
    'sem-pro': ('protosemitico', 'protosem.', 'Proto-Semitic', 'PSem.', 'afroasiatica', 'semitica', None, None, None, None),
}
TRASMISSIONE = {'eredita', 'prestito', 'prestito_dotto', 'semidotto', 'calco', 'calco_semantico'}
# Prime attestazioni: template etydate e prosa («First attested in 1590», «Attested from the 1560s»)
ANNO = re.compile(r'^-?\d{3,4}$')
SECOLO = re.compile(r'(\d{1,2})(?:st|nd|rd|th)?[ -]?(?:century|c\b|c\.)', re.I)
# solo frasi che hanno per soggetto la parola: a inizio testo o di frase (non «Old French X (attested 1150)»)
PROSA_DATA = re.compile(r'(?:^|[.;]\s+)(?:first\s+)?attested\s+(?:(c\.|circa|around|about|before|after|since|from|in)\s+)*'
                        r'(?:the\s+)?(?:(\d{3,4})(s)?\b|(\d{1,2})(?:st|nd|rd|th)[ -]century)', re.I)


def data_etydate(a):
    vals = [x.strip() for x in (a.get(str(i), '') for i in range(1, 5)) if x and x.strip()]
    prec = 'esatta'
    if vals and vals[0].lower() in ('c', 'circa', 'ca'):
        prec, vals = 'circa', vals[1:]
    elif vals and vals[0].lower() in ('before', 'ante', 'bef'):
        prec, vals = 'ante', vals[1:]
    elif vals and vals[0].lower() in ('after', 'post', 'aft'):
        prec, vals = 'post', vals[1:]
    elif vals and vals[0].lower() in ('r', 'range'):
        prec, vals = 'intervallo', vals[1:]
    anni = [int(x) for x in vals if ANNO.match(x)]
    if prec == 'intervallo' and len(anni) >= 2:
        return anni[0], anni[1], 'intervallo'
    if anni:
        return anni[0], None, prec                # «1537, but in common usage only as of 1540»: conta la prima
    for x in vals:
        m = SECOLO.search(x)
        if m:
            c = int(m.group(1))
            return (c - 1) * 100 + 1, c * 100, 'secolo'
    return None


def data_prosa(testo):
    m = PROSA_DATA.search(testo or '')
    if not m:
        return None
    modo = (m.group(1) or '').lower()
    prec = {'c.': 'circa', 'circa': 'circa', 'around': 'circa', 'about': 'circa',
            'before': 'ante', 'after': 'post'}.get(modo, 'esatta')
    if m.group(4):
        c = int(m.group(4))
        return (c - 1) * 100 + 1, c * 100, 'secolo'
    anno = int(m.group(2))
    if m.group(3):                                   # «the 1560s»: un decennio
        return anno, anno + 9, 'intervallo'
    return anno, None, prec
# Forme non finite: per l'etimologia sono parole a sé (aperto viene da apertus, aprire da aperire)
FORME_DEL_VERBO = {'participle', 'gerundive', 'gerund', 'supine'}
NON_FINITE = FORME_DEL_VERBO | {'comparative', 'superlative'}   # anche fortissimus < fortis
# Codici storici di Wiktionary ancora presenti in alcune voci
ALIAS = {'LL.': 'la-lat', 'ML.': 'la-med', 'NL.': 'la-new', 'VL.': 'la-vul', 'EL.': 'la-ecc', 'CL.': 'la-cla',
         'OL.': 'la-pre', 'LL': 'la-lat', 'ML': 'la-med', 'VL': 'la-vul'}
# Famiglia e ramo per prefisso di codice (lingue non curate)
PREFISSO_FAMIGLIA = {'gem': ('indoeuropea', 'germanica'), 'gmw': ('indoeuropea', 'germanica'), 'gmq': ('indoeuropea', 'germanica'),
                     'gml': ('indoeuropea', 'germanica'), 'sla': ('indoeuropea', 'slava'), 'zlw': ('indoeuropea', 'slava'),
                     'zle': ('indoeuropea', 'slava'), 'zls': ('indoeuropea', 'slava'), 'itc': ('indoeuropea', 'italica'),
                     'roa': ('indoeuropea', 'italica'), 'grk': ('indoeuropea', 'ellenica'), 'cel': ('indoeuropea', 'celtica'),
                     'iir': ('indoeuropea', 'indoiranica'), 'ira': ('indoeuropea', 'indoiranica'), 'inc': ('indoeuropea', 'indoiranica'),
                     'sem': ('afroasiatica', 'semitica'), 'ber': ('afroasiatica', 'berbera'), 'egx': ('afroasiatica', 'egizia'),
                     'trk': ('turca', None), 'poz': ('austronesiana', None), 'sit': ('sinotibetana', None),
                     'mkh': ('austroasiatica', None), 'azc': ('uto-azteca', None)}
# Lingue singole frequenti fuori dalle curate: famiglia, ramo, varietà di
ALTRE = {'da': ('indoeuropea', 'germanica', None), 'sv': ('indoeuropea', 'germanica', None), 'no': ('indoeuropea', 'germanica', None),
         'is': ('indoeuropea', 'germanica', None), 'yi': ('indoeuropea', 'germanica', None), 'gsw': ('indoeuropea', 'germanica', 'de'),
         'bar': ('indoeuropea', 'germanica', 'de'), 'odt': ('indoeuropea', 'germanica', None), 'cim': ('indoeuropea', 'germanica', None),
         'mhn': ('indoeuropea', 'germanica', None), 'af': ('indoeuropea', 'germanica', None), 'sco': ('indoeuropea', 'germanica', None),
         'bg': ('indoeuropea', 'slava', None), 'uk': ('indoeuropea', 'slava', None), 'orv': ('indoeuropea', 'slava', None),
         'lt': ('indoeuropea', 'baltica', None), 'cy': ('indoeuropea', 'celtica', None), 'ga': ('indoeuropea', 'celtica', None),
         'gd': ('indoeuropea', 'celtica', None), 'br': ('indoeuropea', 'celtica', None), 'obt': ('indoeuropea', 'celtica', None),
         'hy': ('indoeuropea', 'armena', None), 'xcl': ('indoeuropea', 'armena', None), 'hit': ('indoeuropea', 'anatolica', None),
         'ur': ('indoeuropea', 'indoiranica', None), 'mr': ('indoeuropea', 'indoiranica', None), 'ps': ('indoeuropea', 'indoiranica', None),
         'rom': ('indoeuropea', 'indoiranica', None), 'si': ('indoeuropea', 'indoiranica', None), 'or': ('indoeuropea', 'indoiranica', None),
         'syl': ('indoeuropea', 'indoiranica', None), 'dv': ('indoeuropea', 'indoiranica', None),
         'an': ('indoeuropea', 'italica', None), 'frp': ('indoeuropea', 'italica', None), 'rm': ('indoeuropea', 'italica', None),
         'lld': ('indoeuropea', 'italica', None), 'mxi': ('indoeuropea', 'italica', None), 'sdc': ('indoeuropea', 'italica', None),
         'itk': ('indoeuropea', 'italica', 'it'), 'xil': ('indoeuropea', None, None), 'scx': ('indoeuropea', None, None),
         'mt': ('afroasiatica', 'semitica', None), 'am': ('afroasiatica', 'semitica', None), 'ti': ('afroasiatica', 'semitica', None),
         'phn': ('afroasiatica', 'semitica', None), 'so': ('afroasiatica', 'cuscitica', None),
         'arq': ('afroasiatica', 'semitica', 'ar'), 'ary': ('afroasiatica', 'semitica', 'ar'), 'arz': ('afroasiatica', 'semitica', 'ar'),
         'ayl': ('afroasiatica', 'semitica', 'ar'), 'acy': ('afroasiatica', 'semitica', 'ar'), 'xaa': ('afroasiatica', 'semitica', 'ar'),
         'fi': ('uralica', None, None), 'udm': ('uralica', None, None), 'sjd': ('uralica', None, None),
         'tk': ('turca', None, None), 'tt': ('turca', None, None), 'crh': ('turca', None, None), 'otk': ('turca', None, None),
         'cmn': ('sinotibetana', None, 'zh'), 'ltc': ('sinotibetana', None, 'zh'), 'och': ('sinotibetana', None, 'zh'),
         'nan-hbl': ('sinotibetana', None, 'zh'), 'wuu-sha': ('sinotibetana', None, 'zh'), 'bo': ('sinotibetana', None, None),
         'my': ('sinotibetana', None, None), 'ms': ('austronesiana', None, None), 'id': ('austronesiana', None, None),
         'jv': ('austronesiana', None, None), 'tl': ('austronesiana', None, None), 'mg': ('austronesiana', None, None),
         'haw': ('austronesiana', None, None), 'mi': ('austronesiana', None, None), 'ko': ('coreanica', None, None),
         'ojp': ('giapponica', None, 'ja'), 'nci': ('uto-azteca', None, 'nah')}
NOMI_MANCANTI = {'eo': 'Esperanto', 'ko': 'Korean', 'xng': 'Middle Mongolian'}
# Varietà con nome di pagina senza macron e brevi (convenzione di Wiktionary)
SENZA_QUANTITA = re.compile(r'^(la|la-\w+|grc|grc-\w+|gkm|itc-ola|osc|xum)$')
# Lingue già nel seme: non vanno ricreate, ma servono per riconoscere le ricostruite
NOTE = {'ine-pro', 'itc-pro', 'gem-pro', 'sla-pro', 'la', 'la-vul', 'la-med', 'grc', 'sa', 'it', 'fro', 'fr', 'es', 'pt',
        'ang', 'en', 'de', 'ru', 'pal', 'fa', 'ar'}


def pulisci_parte(p):
    """'cento<t:hundred>' -> ('cento', None); 'la:vitium' -> ('vitium', 'la'). I modificatori anche annidati:
    'pt:Camões<alt:Camon-><pos:stem of <i …>Camões</i>>' -> ('Camões', 'pt') (prima «CamõesCamões>», Camonian)."""
    p = senza_modificatori(p or '')
    lingua = None
    m = re.match(r'^([a-z]{2,3}(?:-[a-z]{2,4})*):(.+)$', p)
    if m and not p.startswith('http'):
        lingua, p = m.group(1), m.group(2)
    return p.strip(), lingua


def senza_modificatori(t):
    """Il termine senza i modificatori in linea dei modelli di Wiktionary, anche annidati:
    'scorciare<t:to shorten>' → 'scorciare', 'pisciare<ref:<<name:garz>>>' → 'pisciare', 'Giappone>>' → 'Giappone'."""
    t = (t or '').translate(TRATTINI)
    while True:
        u = re.sub(r'<[^<>]*>', '', t)
        if u == t:
            return u.replace('<', '').replace('>', '').strip()
        t = u


def modificatori(t):
    """I modificatori in linea di primo livello di un termine, anche con modelli annidati:
    'کرد<pos:past stem of <i …>کردن</i> (kardan)>' -> {'pos': 'past stem of <i …>کردن</i> (kardan)'}."""
    out, i = {}, 0
    while True:
        m = re.compile(r'<([a-z]+):').search(t, i)
        if not m:
            return out
        prof, j = 1, m.end()
        while j < len(t) and prof:
            prof += {'<': 1, '>': -1}.get(t[j], 0)
            j += 1
        out.setdefault(m.group(1), t[m.end():j - 1])
        i = j


def codice_lingua(c):
    c = (c or '').split(',')[0].strip()
    return ALIAS.get(c, c)


# Segni vocalici che Wiktionary toglie dai titoli delle pagine nelle scritture semitiche: punti e cantillazione
# dell'ebraico (e dell'aramaico in scrittura ebraica), harakat dell'arabo, vocali del siriaco. La hamza resta: è una lettera.
SEGNI_VOCALICI = re.compile('[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7\u064b-\u0652\u0670\u0640\u0730-\u074a]')
SENZA_VOCALI = {'ar', 'arc', 'he', 'hbo', 'syc', 'fa', 'fa-cls', 'ota', 'ur'}
# le lingue che scrivono i nomi comuni con la maiuscola: tedesco e varietà
MAIUSCOLA_DEI_NOMI = {'de', 'gsw', 'lb', 'bar', 'pdc', 'ksh'}
# i segni che Wiktionary toglie dal nome della pagina: le menzioni nelle catene li scrivono (hūs, ċild, во́дка), le voci
# no (hus, cild, водка), e senza toglierli la stessa parola diventa due nodi e la famiglia si spezza. Non si toccano i
# segni che scrivono suoni o parole diverse: il norreno háls, il francese dé, il protogermanico berô, ё e й in russo
SEGNI_DELLA_PAGINA = {'ang': '\u0304\u0306\u0307',             # macron, breve, punto: sæterdæġ → sæterdæg, iċ → ic
                      'enm': '\u0304\u0306',                     # fōtmāl → fotmal
                      'ru': '\u0301\u0300', 'uk': '\u0301\u0300', 'be': '\u0301\u0300', 'rue': '\u0301\u0300',   # accento tonico
                      # e nelle lingue che lo scrivono solo nelle citazioni (слу́жа → служа, ора́ти → орати, jézik → jezik);
                      # non in ceco, slovacco, polacco, serbocroato e macedone, dove l'acuto fa parte delle lettere (á, ó, ć, ќ)
                      'orv': '\u0301\u0300', 'zle-ort': '\u0301\u0300', 'zle-mru': '\u0301\u0300',
                      'sl': '\u0300\u0301\u0302\u030f\u0311\u0304',
                      # protoslavo: gli accenti (acuto, grave, doppio grave, breve rovesciata, circonflesso, tilde) non
                      # stanno nel titolo, che tiene invece pipa e ogonek: *šȅstь → *šestь, *pę̑tь → *pętь
                      'sla-pro': '\u0301\u0300\u030f\u0311\u0302\u0303'}


# serbocroato, macedone e bulgaro: i segni tonali e l'accento si tolgono solo sopra le vocali (e la r sillabica), perché
# ć, ќ e ѓ hanno l'acuto nella lettera stessa: rȍđen → rođen, аспира́нт → аспирант, а̀виомотор → авиомотор, ma ćuprija
# resta ćuprija; 2.323 voci serbocroate avevano il loro doppione senza segni (18 novembre 2026)
SEGNI_SU_VOCALE = {'sh': '\u0300\u0301\u030f\u0311\u0304\u0303\u0302', 'mk': '\u0300\u0301', 'bg': '\u0300\u0301'}
VOCALI_SLAVE = set('aeiouAEIOUrRаеиоуяюАЕИОУЯЮрРъЪѣѢ')   # я e ю: in bulgaro следя́, ря́зък


NOTAZIONE_SEMITICA = {'sem-pro', 'sem-wes-pro', 'afa-pro'}


# trattino, trattino che non va a capo e segno meno sono lo stesso trattino: *stebʰ‑ (U+2011) era una voce accanto a *stebʰ-
TRATTINI = dict.fromkeys(map(ord, '\u2010\u2011\u2212'), '-')


def nome_pagina(lingua, termine):
    """Il titolo della pagina: per latino e greco senza macron e brevi (carō → caro);
    per ebraico, aramaico, arabo e siriaco senza segni vocalici (אַבָּא → אבא); per inglese antico e medio e per il
    russo senza i segni che Wiktionary toglie dal titolo (SEGNI_DELLA_PAGINA)."""
    termine = termine.translate(TRATTINI)
    if lingua in NOTAZIONE_SEMITICA:
        # il protosemitico ha due notazioni per l'occlusiva glottidale e la faringale: *ʔil- e *ʾil-, *ʕayn- e *ʿayn-
        # erano voci diverse, e l'albero dei discendenti non riconosceva la parola delle catene (19 novembre 2026)
        termine = termine.replace('\u02be', '\u0294').replace('\u02bf', '\u0295')
    if SENZA_QUANTITA.match(lingua or ''):
        termine = unicodedata.normalize('NFC', ''.join(ch for ch in unicodedata.normalize('NFD', termine) if ch not in '\u0304\u0306'))
    elif (lingua or '').split('-')[0] in SENZA_VOCALI or lingua in SENZA_VOCALI:
        termine = SEGNI_VOCALICI.sub('', unicodedata.normalize('NFC', termine))
    elif lingua in SEGNI_SU_VOCALE and len(termine) > 1:      # ѝ (bulgaro, «le») è una parola con il suo accento
        segni, out = SEGNI_SU_VOCALE[lingua], []
        for ch in unicodedata.normalize('NFD', termine):
            if ch in segni and out and out[-1] in VOCALI_SLAVE:
                continue
            out.append(ch)
        termine = unicodedata.normalize('NFC', ''.join(out))
    elif lingua in SEGNI_DELLA_PAGINA:
        segni = SEGNI_DELLA_PAGINA[lingua]
        termine = unicodedata.normalize('NFC', ''.join(ch for ch in unicodedata.normalize('NFD', termine) if ch not in segni))
    return termine


# ---- traslitterazione del greco antico, per le parole che Wiktionary cita senza tr= ----
GRC = {'α': 'a', 'β': 'b', 'γ': 'g', 'δ': 'd', 'ε': 'e', 'ζ': 'z', 'η': 'ē', 'θ': 'th', 'ι': 'i', 'κ': 'k', 'λ': 'l',
       'μ': 'm', 'ν': 'n', 'ξ': 'x', 'ο': 'o', 'π': 'p', 'ρ': 'r', 'σ': 's', 'ς': 's', 'ϲ': 's', 'τ': 't', 'υ': 'u',
       'φ': 'ph', 'χ': 'kh', 'ψ': 'ps', 'ω': 'ō', 'ϝ': 'w', 'ϙ': 'q', 'ϛ': 'st'}
VOC = set('αεηιουω')
DITT = {('α', 'ι'), ('ε', 'ι'), ('ο', 'ι'), ('υ', 'ι'), ('α', 'υ'), ('ε', 'υ'), ('η', 'υ'), ('ο', 'υ')}
ASPRO, DOLCE, ACUTO, GRAVE, CIRC, DIER, SOTT, MACR, BREVE = '\u0314', '\u0313', '\u0301', '\u0300', '\u0342', '\u0308', '\u0345', '\u0304', '\u0306'

def translit_grc(parola):
    """Traslitterazione del greco antico secondo lo schema di Wiktionary (χ kh, υ u, η ē, spirito aspro h)."""
    gruppi = []
    for ch in unicodedata.normalize('NFD', parola):
        if unicodedata.combining(ch) and gruppi:
            gruppi[-1][1].add(ch)
        else:
            gruppi.append([ch, set()])
    out, n, i = [], len(gruppi), 0
    def vocale(b, segni):
        v = GRC[b]
        if MACR in segni and v in 'aiu':
            v += MACR
        if CIRC in segni:
            v = v.replace('ē', 'e').replace('ō', 'o').replace(MACR, '') + '\u0302'
        if DIER in segni: v += DIER          # la dieresi prima dell'accento: ḯ
        if ACUTO in segni: v += ACUTO
        if GRAVE in segni: v += GRAVE
        if SOTT in segni: v += 'i'
        return v
    while i < n:
        base, segni = gruppi[i]
        b = base.lower()
        maiuscola = base != b
        if b not in GRC:
            out.append(base); i += 1; continue
        inizio = i == 0 or gruppi[i - 1][0].lower() not in GRC
        if b in VOC:
            dittongo = (i + 1 < n and (b, gruppi[i + 1][0].lower()) in DITT and DIER not in gruppi[i + 1][1])
            parte = vocale(b, segni) + (vocale(gruppi[i + 1][0].lower(), gruppi[i + 1][1]) if dittongo else '')
            if inizio and (ASPRO in segni or (dittongo and ASPRO in gruppi[i + 1][1])):
                parte = 'h' + parte
            i += 2 if dittongo else 1
        elif b == 'ρ':
            if ASPRO in segni or (i > 0 and gruppi[i - 1][0].lower() == 'ρ'):
                parte = 'rh'
            else:
                parte = 'r'
            i += 1
        elif b == 'γ' and i + 1 < n and gruppi[i + 1][0].lower() in 'γκξχ':
            parte = 'n'; i += 1
        else:
            parte = GRC[b]; i += 1
        out.append(parte[:1].upper() + parte[1:] if maiuscola else parte)
    return unicodedata.normalize('NFC', ''.join(out))


GRECO = re.compile('[\u0370-\u03ff\u1f00-\u1fff]')

# Le voci del dizionario sono parole. Per latino e greco: solo lettere del loro alfabeto, con i diacritici (23 lettere
# latine, più j, u, w delle grafie moderne e medievali; 24 greche), spazi, trattini e apostrofi interni. Fuori le lettere
# isolate (A, Ϝ), i simboli (☉), le abbreviazioni (A., ꝑ), i numeri (6tus), il sillabario cipriota, le lettere
# epicoriche (ϝοῖκος, ͷοῖκος) e i frammenti di testo che una citazione può trascinare («βάλλω (bállo, “to strike”)>»).
# Le lettere epicoriche (ϝ, ϙ, ϻ, ͷ, ͱ, ͳ, ϳ) sono ammesse nelle parole (ϝοῖκος, forma attestata), che però restano fuori
# dall'indice a 24 lettere; da sole no. Il sillabario cipriota è la scrittura del greco arcadocipriota (grc-arp).
CIPRIOTA = {chr(c) for c in range(0x10800, 0x10840)}
LETTERE = {'la': set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZæœÆŒ'),
           'grc': set('αβγδεζηθικλμνξοπρσςτυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩϝϜϙϘϻϺͷͶͱͰͳͲϳͿ'),
           'grc-arp': CIPRIOTA}
# inglese, inglese medio e antico, scozzese: l'alfabeto latino con le lettere antiche (æ, þ, ð, ƿ, ȝ); i segni
# diacritici (café, ā) cadono con la normalizzazione NFD
LETTERE.update(dict.fromkeys(('en', 'enm', 'ang', 'sco'), set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
                                                             'æÆœŒþÞðÐƿǷȝȜ')))
# francese e tedesco: l'alfabeto latino (gli accenti e la dieresi cadono con NFD) con œ, æ, ß; russo: il cirillico
LETTERE['fr'] = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZæÆœŒ')
LETTERE['de'] = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZßẞ')
LETTERE['ru'] = set('абвгдежзийклмнопрстуфхцчшщъыьэюяАБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ')   # ё e й: е e и con il segno
NON_LEMMA = re.compile(r'[()\[\]{}<>“”"=|]')
# un segno di una scrittura, non una parola: i segni sillabici della lineare B (𐀆 «the Linear B syllabic letter ⟨de⟩»;
# 𐀤 qe «e» è invece una parola) e i numerali egei (𐄉 «tre»)
SEGNO_DI_SCRITTURA = re.compile(r'^the \S+(?: \S+)? syllabic (?:letter|sign)\b', re.I)
NUMERALI_EGEI = re.compile(r'^[\U00010100-\U0001013F]+$')


def etimo_esterno(lingua, v):
    """Il primo etimo è in un'altra lingua (hound < inglese medio hound, court < francese antico cort), non una
    formazione interna: composti, affissi, retroformazioni, accorciamenti (doghouse < dog + house)."""
    for t in v.get('tpl') or []:
        if (t.get('a') or {}).get('prima'):
            continue            # la prima ipotesi letta dal testo (binnacle < bittacle, stator < stationary): la voce c'era già
        if t.get('n') in AFFISSI or t.get('n') in LOCALI:
            return False
        fonte = (t.get('a') or {}).get('2')
        if fonte:
            return fonte != lingua
    return False


# Wiktionary disegna un albero etimologico prima del testo, e Kaikki lo restituisce appiattito: «Etymology tree Latin
# obstruō Proto-Indo-European *-tis … Latin obstrūctiō From obstruō + -tiō.» Il testo vero comincia con una formula fissa.
INIZIO_PROSA = re.compile(r'\b(?:Inherited from|Borrowed from|Learned borrowing|Semi-learned borrowing|Orthographic borrowing|'
                          r'Unadapted borrowing|Partial calque|Calque of|Semantic loan|Derived from|From|Back-formation|'
                          r'Clipping of|Ellipsis of|Univerbation|Compound of|Blend of|Short for|Abbreviation of|Coined|'
                          r'Named after|Possibly|Probably|Perhaps|Likely|Uncertain|Unknown|Of uncertain|Of unknown|'
                          r'Onomatopoeic|Imitative|Equivalent to|Doublet of|Alteration of|Reborrowing|Diminutive of|'
                          r'Augmentative of|Ultimately from|Variant of|Contraction of|Reduplication)\b')


def netta(glossa):
    """Una glossa senza parentesi, maiuscole e segni in fondo: «Peach (fruit).» è «peach»."""
    return re.sub(r'\s+', ' ', re.sub(r'\([^()]*\)', '', (glossa or '').lower())).strip(' .,;:')


def pezzi_di_glossa(glossa):
    """I sensi che una glossa elenca tra virgole: «filthy, foul» → {filthy, foul}."""
    return {netta(x) for x in re.split(r'[,;]', re.sub(r'\([^()]*\)', '', glossa or ''))} - {''}


PARTICIPIO_DI = re.compile(r'\bparticiples?(?:\s+forms?)?\s+(?:of|from)\s+([^,;:]{1,60})', re.I)
CONFRONTO_PRIMA = re.compile(r'\b(?:compare|cf|cognate|unlike|not|distinct|unrelated|contrast(?:ed|ing)?)\b', re.I)


def participio_di(testo, verbi, lingua, idx):
    """Il verbo, tra questi, di cui la prima frase del testo dice «participle of …», se prima non c'è un confronto: «the past
    participle of convincō (“to convict”)», «participle of the Latin verb legere» (l'infinito vale per il suo lemma)."""
    nudo = re.sub(r'[“"‘][^”"’]*[”"’]', ' ', testo)
    while re.search(r'\([^()]*\)', nudo):
        nudo = re.sub(r'\([^()]*\)', ' ', nudo)
    frase = re.split(r'\.(?:\s|$)', nudo, maxsplit=1)[0]
    cercati = {nome_pagina(lingua, v): v for v in verbi}
    for m in PARTICIPIO_DI.finditer(frase):
        if CONFRONTO_PRIMA.search(frase[:m.start()]):
            return None
        for x in re.findall(r"[^\W\d_][\w'’-]*", m.group(1)):
            p = nome_pagina(lingua, x)
            v = cercati.get(p) or cercati.get(nome_pagina(lingua, idx['forme'].get(p) or ''))
            if v:
                return v
    return None


# i prefissi del superlativo e del comparativo, senza accenti: najlepszy, nejlepší, namniej, найліпший, прескверный, по-добър, أكبر
PREFISSI_DEI_GRADI = re.compile(r'^(?:naj|nej|na|no|vis|leg|щонаи|якнаи|наи|нај|пре|по|ا)(?=.)')
# un'iniziale che cambia dentro la stessa parola: le vocali (yngre di ung, elder di old) e le semivocali indiane (वरिष्ठ di उरु)
VOCALI_INIZIALI = frozenset('aeiouyæøœəıаеиоуыэюяєіαεηιουωअआइईउऊएऐओऔयव')


def altro_tema(grado, positivo):
    """Un comparativo o un superlativo che non viene dal suo positivo, ma da un'altra parola: besser di gut, minst di weinig, лучший
    di хороший. Lo dice l'iniziale, tolto il prefisso (najświętszy di święty, no; yngre di ung nemmeno: tra due vocali è metafonia)."""
    a, b = (''.join(c for c in unicodedata.normalize('NFD', x.lower()) if unicodedata.category(c)[0] == 'L') for x in (grado, positivo))
    return bool(a and b) and b[0] not in {a[0], PREFISSI_DEI_GRADI.sub('', a)[0]} and not VOCALI_INIZIALI >= {a[0], b[0]}


def verbo_nudo(verbo):
    """Le lettere di un verbo, senza accenti né quantità, per dire se due grafie sono lo stesso verbo."""
    return ''.join(c for c in unicodedata.normalize('NFD', verbo.lower()) if unicodedata.category(c)[0] == 'L').replace('j', 'i').replace('v', 'u')


def altro_verbo(testo, lingua, idx, verbo):
    """Il verbo di cui il testo dopo la citazione dice che la forma è il participio, se non è quello delle tavole: «ἀνιόν, neuter
    present participle of ἄνειμι (áneimi)» (anion), che le tavole danno ad ἀνέρχομαι. Solo una parola che non è in alfabeto latino:
    in una frase inglese le altre non si sa quale sia. None se il testo non lo dice, se prima c'è un confronto, o se è lo stesso
    verbo, anche in un'altra forma."""
    nudo = re.sub(r'[“"‘][^”"’]*[”"’]', ' ', testo)
    while re.search(r'\([^()]*\)', nudo):
        nudo = re.sub(r'\([^()]*\)', ' ', nudo)
    m = PARTICIPIO_DI.search(re.split(r'\.(?:\s|$)', nudo, maxsplit=1)[0])
    if not m or CONFRONTO_PRIMA.search(nudo[:m.start()]):
        return None
    detto = next((x for x in re.findall(r"[^\W\d_][\w'’-]*", m.group(1)) if 'LATIN' not in unicodedata.name(x[0], '')), None)
    if not detto:
        return None
    pagina = nome_pagina(lingua, detto)
    nude = {verbo_nudo(x) for x in (pagina, idx['forme'].get(pagina) or pagina)}
    return None if verbo_nudo(verbo) in nude else pagina


def senza_albero(testo):
    """Il testo etimologico senza l'albero appiattito che lo precede, e senza l'etichetta che a volte lo introduce
    («PIE word *wisós Etymology tree …»); vuoto se c'è solo l'albero."""
    i = (testo or '').find('Etymology tree')
    if i < 0:
        return testo
    prima = testo[:i].strip() if i > 80 else ''      # in testa c'è solo un'etichetta; più avanti, prosa vera
    m = INIZIO_PROSA.search(testo, i + len('Etymology tree'))
    dopo = senza_albero(testo[m.start():]) if m else ''
    return ' '.join(x for x in (prima, dopo) if x)


def lemma_valido(lingua, lemma, ricostruito=False):
    if (lingua or '').startswith('+'):
        return False                    # «+univ», «+af»: il nome di un modello letto come codice di lingua
    if not (lemma or '').strip('*- '):
        return False                    # un lemma vuoto («itc-pro:» da un termine senza parola) non è una voce
    if '/' in lemma or lemma.startswith(('Appendix', 'Reconstruction:', 'Unsupported titles')):
        return False                    # pagine di servizio di Wiktionary (i/languages A to L), sigle (c/o), due parole
    if ricostruito:                                      # le ricostruzioni hanno la loro notazione: *(s)ker-
        return True
    if NON_LEMMA.search(lemma or ''):
        return False
    lettere = LETTERE.get(lingua) or LETTERE.get(base_lingua(lingua))
    if lettere is None:
        return True
    corpo = lemma.strip('-')
    basi = [c for c in unicodedata.normalize('NFD', corpo) if not unicodedata.combining(c)]
    if not basi or basi[0] not in lettere or basi[-1] not in lettere or any(c not in lettere and c not in " -'’" for c in basi):
        return False
    if sum(c in lettere for c in basi) == 1 and corpo == lemma:
        # una lettera sola è una parola solo con i suoi segni (ὁ, ὦ) o, in latino, minuscola (ā, ē, ō): A, α, Ϝ no
        if base_lingua(lingua) == 'grc':
            return len(unicodedata.normalize('NFD', corpo)) > 1
        return basi[0].islower() or (lingua == 'en' and corpo == 'I')     # il pronome inglese I è una parola
    return True


def norm(t):
    t = t.lower()
    for a, b in (('ß', 'ss'), ('æ', 'ae'), ('œ', 'oe'), ('þ', 'th'), ('ð', 'd'), ('ı', 'i')):
        t = t.replace(a, b)
    t = ''.join(ch for ch in unicodedata.normalize('NFKD', t) if not ('\u0300' <= ch <= '\u036f' or '\u064b' <= ch <= '\u065f' or ch == '\u0670'))
    t = t.replace('ς', 'σ').replace('ø', 'o').replace('ł', 'l').replace('đ', 'd').replace('ħ', 'h')
    t = re.sub(r"[ʿʾʼʹʺ'’‘\"*()\[\]{}<>\-‐–—.,;:!?·/]", '', t)
    return re.sub(r'\s+', ' ', t).strip()


BASE = {'roa-oit': 'it', 'grc-koi': 'grc', 'grk-ita': 'grc'}
# Periodi del latino e del greco: per Wiktionary sono la stessa voce (Late Latin pauso = Latin pauso).
# Le forme ricostruite del latino volgare restano a sé.
VARIETA_ATTESTATE = {'la-lat': 'la', 'la-med': 'la', 'la-cla': 'la', 'la-new': 'la', 'la-ecc': 'la', 'la-eme': 'la',
                     'la-pre': 'la', 'la-ren': 'la', 'grc-koi': 'grc'}
# Genealogia delle lingue indoeuropee, per i controlli di direzione: una parola non deriva da una lingua che discende
# dalla sua (*bʰoln- < longobardo *palla, laudo < italiano lodare sono archi rovesciati). Per gruppo, l'antenato
# immediato; le altre lingue usano l'antenato di CURATE, se c'è.
ROMANZE = {'it', 'fr', 'es', 'pt', 'ro', 'ca', 'oc', 'fro', 'frm', 'pro', 'gl', 'an', 'ast', 'sc', 'scn', 'nap', 'vec',
           'lmo', 'pms', 'lij', 'fur', 'rm', 'lld', 'co', 'egl', 'rgn', 'frp', 'dlm', 'ist', 'roa-opt', 'roa-oit', 'itk',
           'osp', 'roa-ole', 'wa', 'nrf', 'mfe', 'ht'}
GERMANICHE = {'en', 'ang', 'enm', 'sco', 'de', 'gmh', 'goh', 'gsw', 'lb', 'yi', 'nl', 'dum', 'odt', 'osx', 'nds', 'gml',
              'fy', 'ofs', 'lng', 'frk', 'got', 'non', 'is', 'fo', 'sv', 'da', 'no', 'nb', 'nn', 'gmw-pro', 'gmq-pro', 'gme-pro'}
# Dentro le lingue germaniche, l'antenato immediato: con tutte le lingue germaniche al protogermanico un arco rovesciato tra
# inglese e antico inglese, o tra svedese e norreno, non si vedeva, e un discendente dichiarato (inglese sotto l'antico
# inglese) non era un'eredità. Le altre germaniche discendono direttamente dal protogermanico.
ANTENATI_GERMANICI = {
    'en': 'enm', 'sco': 'gmw-msc', 'gmw-msc': 'enm', 'yol': 'enm', 'enm': 'ang', 'ang': 'gmw-pro',
    'de': 'gmh', 'gsw': 'gmh', 'bar': 'gmh', 'lb': 'gmh', 'yi': 'gmh', 'cim': 'gmh', 'pdc': 'gmh', 'ksh': 'gmh',
    'swg': 'gmh', 'wae': 'gmh', 'vmf': 'gmh', 'gmw-cfr': 'gmh', 'gmw-rfr': 'gmh', 'hrx': 'gmh', 'gmh': 'goh', 'goh': 'gmw-pro',
    'nl': 'dum', 'li': 'dum', 'zea': 'dum', 'vls': 'dum', 'af': 'nl', 'dum': 'odt', 'odt': 'frk', 'frk': 'gmw-pro',
    'nds': 'gml', 'nds-de': 'gml', 'nds-nl': 'gml', 'pdt': 'gml', 'gml': 'osx', 'osx': 'gmw-pro',
    'fy': 'ofs', 'stq': 'ofs', 'frr': 'ofs', 'ofs': 'gmw-pro', 'lng': 'gmw-pro',
    'sv': 'gmq-osw', 'gmq-osw': 'non', 'da': 'gmq-oda', 'gmq-oda': 'non',
    'nb': 'da', 'nn': 'gmq-mno', 'no': 'gmq-mno', 'gmq-mno': 'non', 'is': 'non', 'fo': 'non', 'nrn': 'non', 'ovd': 'non', 'non': 'gmq-pro',
    'gmq-pro': 'gem-pro', 'gmw-pro': 'gem-pro'}
# Dentro le lingue slave, l'antenato immediato (dai moduli di Wiktionary): russo < russo medio < antico slavo orientale,
# polacco < polacco medio < polacco antico, bulgaro < bulgaro medio < slavo ecclesiastico antico; il protoslavo discende
# dal protobaltoslavo
ANTENATI_SLAVI = {
    'ru': 'zle-mru', 'zle-mru': 'orv', 'uk': 'zle-muk', 'zle-muk': 'zle-ort', 'be': 'zle-mbe', 'zle-mbe': 'zle-ort',
    'rue': 'zle-ort', 'zle-ort': 'orv', 'orv': 'sla-pro', 'zle-ono': 'sla-pro',
    'pl': 'zlw-mpl', 'zlw-mpl': 'zlw-opl', 'szl': 'zlw-opl', 'zlw-opl': 'sla-pro', 'csb': 'sla-pro', 'pox': 'sla-pro',
    'cs': 'zlw-ocs', 'czk': 'zlw-ocs', 'zlw-ocs': 'sla-pro', 'sk': 'zlw-osk', 'rsk': 'zlw-osk', 'zlw-osk': 'sla-pro',
    'hsb': 'sla-pro', 'dsb': 'sla-pro',
    'bg': 'cu-bgm', 'cu-bgm': 'cu', 'mk': 'cu', 'zls-chs': 'cu', 'cu': 'sla-pro', 'sh': 'sla-pro', 'svm': 'sh',
    'sl': 'sla-pro', 'sla-pro': 'ine-bsl-pro'}
# Dentro le romanze le fasi antiche (francese < francese medio < francese antico, spagnolo < spagnolo antico, portoghese e
# galiziano < galego-portoghese antico, catalano < catalano antico, occitano < occitano antico); le altre dal latino
ANTENATI_ROMANZI = {
    'fr': 'frm', 'frm': 'fro', 'fro': 'la', 'nrf': 'fro', 'pcd': 'fro', 'wa': 'fro',
    'es': 'osp', 'lad': 'osp', 'osp': 'la', 'pt': 'roa-opt', 'gl': 'roa-opt', 'roa-opt': 'la',
    'ca': 'roa-oca', 'roa-oca': 'la', 'oc': 'pro', 'pro': 'la', 'ast': 'roa-ole', 'roa-ole': 'la',
    'rup': 'la', 'ruq': 'la', 'ruo': 'la', 'mxi': 'la', 'dlm': 'la', 'ist': 'la', 'frp': 'la', 'an': 'la'}
# Le altre fasi dichiarate dai moduli di Wiktionary: greco, gaelico e britonico, indoario e iranico, baltico, armeno
ANTENATI_ALTRI = {
    'el': 'gkm', 'gkm': 'grc',
    'ga': 'mga', 'gd': 'mga', 'gv': 'mga', 'mga': 'sga', 'sga': 'cel-pro',
    'cy': 'wlm', 'wlm': 'owl', 'br': 'xbm', 'xbm': 'obt', 'kw': 'cnx', 'cnx': 'oco',
    'owl': 'cel-bry-pro', 'obt': 'cel-bry-pro', 'oco': 'cel-bry-pro', 'cel-bry-pro': 'cel-pro',
    'sa': 'inc-pro', 'pi': 'sa', 'inc-pro': 'iir-pro', 'fa': 'pal', 'pal': 'peo', 'peo': 'ira-pro', 'ae': 'ira-pro',
    'ira-pro': 'iir-pro', 'lt': 'olt', 'olt': 'ine-bsl-pro', 'lv': 'ine-bsl-pro', 'prg': 'ine-bsl-pro',
    'bat-pro': 'ine-bsl-pro', 'hy': 'axm', 'axm': 'xcl', 'gmy': 'grk-pro',
    'txb': 'ine-toc-pro', 'xto': 'ine-toc-pro', 'ine-toc-pro': 'ine-pro',
    # il protoalbanese per Wiktionary è sqj-pro, non alb-pro: senza un antenato, *túh₂ «tu» poteva derivare dal
    # protoalbanese *twā, e un'eredità dell'albanese dal protoalbanese era un legame generico (24 dicembre 2026)
    'sq': 'sqj-pro', 'sqj-pro': 'ine-pro',
    'hi': 'pra-sau', 'ur': 'pra-sau', 'pra-sau': 'pra', 'pra': 'sa',
    'tr': 'ota', 'ota': 'trk-oat', 'trk-oat': 'trk-pro', 'ja': 'ojp', 'ojp': 'jpx-pro'}
# le lingue semitiche (18 novembre 2026): per Wiktionary l'ebraico biblico è una varietà dell'ebraico (etimologica),
# e le protolingue intermedie (cananaico, semitico nordoccidentale) non hanno voci; il primo antenato con voci è il
# protosemitico occidentale. Senza, he < sem-pro (inh) era un legame generico
ANTENATI_SEMITICI = {
    'he': 'he-med', 'he-med': 'he-mis', 'he-mis': 'hbo', 'hbo': 'sem-wes-pro', 'phn': 'sem-wes-pro', 'uga': 'sem-wes-pro',
    'arc': 'sem-wes-pro', 'syc': 'arc', 'jpa': 'arc', 'tmr': 'arc', 'ar': 'sem-wes-pro', 'sem-wes-pro': 'sem-pro',
    'akk': 'sem-pro'}
ANTENATI_IMMEDIATI = {**ANTENATI_ROMANZI, **ANTENATI_ALTRI, **ANTENATI_SLAVI, **ANTENATI_GERMANICI, **ANTENATI_SEMITICI}
CELTICHE = {'ga', 'sga', 'mga', 'gd', 'gv', 'cy', 'wlm', 'owl', 'br', 'xbm', 'obt', 'kw', 'xtg', 'xcg', 'xce', 'cel-bry-pro'}
SLAVE = {'ru', 'orv', 'uk', 'be', 'pl', 'cs', 'sk', 'sl', 'hr', 'sr', 'sh', 'bg', 'mk', 'cu', 'dsb', 'hsb', 'zlw-pro'}
INDOIRANICHE = {'sa', 'pi', 'pra', 'hi', 'ur', 'bn', 'inc-pro', 'fa', 'pal', 'peo', 'ae', 'xpr', 'ku', 'ps', 'os', 'ira-pro'}
FIGLIE_PIE = {'itc-pro', 'gem-pro', 'grk-pro', 'cel-pro', 'sla-pro', 'bsl-pro', 'bat-pro', 'iir-pro', 'ine-bsl-pro',
              'hyx-pro', 'sqj-pro', 'ine-ana-pro', 'ine-toc-pro', 'hy', 'xcl', 'sq', 'hit', 'txb', 'xto', 'lt', 'lv', 'prg'}


def antenato_lingua(c):
    c = base_lingua(c)
    if c in ANTENATI_IMMEDIATI:
        return ANTENATI_IMMEDIATI[c]
    if c in ROMANZE:
        return 'la'
    # con le lingue sabelliche minori (sabino, piceno meridionale, volsco, equo, marso, vestino): senza, *h₂nḗr «uomo»
    # risultava preso in prestito dal sabino nerō (dalla pagina di Nero), e la famiglia indoeuropea finiva sotto una parola sabina
    if c in ('la', 'osc', 'xum', 'xfa', 'itc-ola', 'sbv', 'spx', 'xvo', 'xae', 'xmr', 'xvs'):
        return 'itc-pro'
    if c == 'grc':
        return 'grk-pro'
    if c in GERMANICHE:
        return 'gem-pro'
    if c in CELTICHE:
        return 'cel-pro'
    if c in SLAVE:
        return 'sla-pro'
    if c in INDOIRANICHE:
        return 'iir-pro'
    if c in FIGLIE_PIE:
        return 'ine-pro'
    cur = CURATE.get(c)
    return cur[6] if cur and cur[6] != c else None


# una cima con almeno tante parole sotto non si lega a una radice per il voto di una parola sola (chiudi_su_radici)
CIMA_GRANDE = 10
# una parola con la sua pagina, che non dichiara la radice, la prende da voti lontani se ne ha la forma intera
# (ha_la_forma_intera) o se i voti sono almeno tanti. Misura del 24 dicembre 2026 sulle parole indoeuropee di radice nota,
# con almeno 10 parole sotto e due voti: con la forma intera la radice votata è giusta 408 volte su 419, senza e con meno
# di 7 voti 7 su 11, con 7 o più 6 su 6
VOTI_SENZA_LA_FORMA = 7


# i suffissi che vengono da una parola ma sono diventati grammaticali: un avverbio in -mente non sta nella famiglia di mens
ELEMENTI_GRAMMATICALI = {norm(x) for x in ('-mente', '-ment', '-ly', '-lich', '-heit', '-keit', '-schaft', '-hood', '-dom', '-ship',
                                           '-ful', '-less', '-some', '-wise', '-ward', '-wards', '-ling', '-lein', '-chen')}
POS_LESSICALI = {'s.', 's.m.', 's.f.', 'v.', 'agg.', 'avv.'}


def e_affisso(p):
    """Un elemento di {{af}} che è un affisso: -ente, ab-, e anche *-eti (l'asterisco non nasconde il trattino). Una forma
    ricostruita che finisce con il trattino è invece una radice o un tema, cioè la base: in {{af|ine-pro|*bʰer-|*-eti}}
    la base di *bʰéreti è *bʰer-, non il suffisso."""
    q = (p or '').lstrip('*')
    return q.startswith('-') or (q.endswith('-') and not (p or '').startswith('*'))


# le protolingue che hanno radici: le forme in «-» delle protolingue figlie sono temi di parole (itc-pro:*klām-, *ūmo-,
# *walso-), e la catena prosegue fino alla radice (clamo, umeo, vallum si fermavano lì)
CON_RADICI = {'ine-pro', 'sem-pro'}
# le pagine degli affissi: il titolo comincia o finisce con il trattino, con il maqaf (־ה, ־ער: ebraico, aramaico, yiddish)
# o con la tatweel (ـتر, ـنا), o non lo scrive (ة, ویه, جی, 𐭩𐭧𐭠) ma Kaikki dà la parte del discorso; il circonfisso ha
# due pezzi («ge- -te»). Una forma ricostruita con il trattino è il loro etimo (perdite del sesto pacchetto: 72 archi)
TRATTINI_AFFISSO = ('-', '\u05be', '\u0640')
POS_AFFISSI = frozenset({'suffix', 'prefix', 'infix', 'interfix', 'circumfix', 'affix'})
# le pagine delle enclitiche (τε, च, ἤ): una forma citata dalla loro catena ha per etimo l'enclitica ricostruita (*-kʷe)
POS_ENCLITICHE = frozenset({'conj', 'particle', 'postp'})
# le famiglie che scrivono con il trattino il tema lessicale legato, non un affisso: bantu (*-túnda, *-gènda: manca il
# prefisso di classe), algonchino (*-iko·tay «skirt»), irochese (*-nat- «village»), afroasiatico (*-raaʕ- «to move along»)
# un connettore che passa a un'altra forma: «borrowed early into Arabic بَشَام from», «while all other forms … are from»
ALTRA_FORMA = re.compile(r'\b(?:borrowed|passed|loaned|adopted|taken)\s+(?:\w+\s+){0,2}into\b|\b(?:while|whereas)\b', re.I)
TEMI_LEGATI = re.compile(r'(?:bnt|alg|iro|afa)-')
# il connettore che introduce una forma legata come origine: dopo «from» solo avverbi, altri connettori o il nome di una
# lingua (maiuscolo), mai la base o un «with» («From *dobrъ with *-ota»; «perhaps from inherited from *-diwo-» sì)
CONNETTORE_DELLA_FORMA = re.compile(r"\b(?i:from|inherited|borrowed|derived)\b(?:\s+(?:(?i:ultimately|probably|possibly|perhaps|"
                                    r"likely|directly|originally|eventually|from|inherited|borrowed|derived)|[A-Z][\w'’-]*))*\s*$")
# le parole con cui il testo dice che una forma ricostruita con il trattino è un pezzo della parola, non il suo etimo
# («with the suffix from *-etos», θάνατος; «The suffix represents *-mô», 𐌰𐌷𐌼𐌰; «the *-kʷu- adverbial stem», ուստ;
# «The last part is probably from *-měrъ», Витомиръ)
PEZZO_DELLA_PAROLA = re.compile(r'\b(?:suffix(?:es)?|prefix(?:es)?|affix(?:es)?|infix(?:es)?|endings?|elements?|formants?|'
                                r'stems?|parts?|segments?|clusters?|compounds?|desinences?)\b', re.I)


def e_pagina_affisso(v):
    """La pagina è di un affisso (TRATTINI_AFFISSO, POS_AFFISSI)."""
    testa = (v.get('w') or '').strip().lstrip('*')
    return v.get('p') in POS_AFFISSI or any(x[:1] in TRATTINI_AFFISSO or x[-1:] in TRATTINI_AFFISSO for x in testa.split())


def forma_ricostruita(l):
    """«radice» per una radice ricostruita (*meh₂-, *(s)ker-), «tema» per un tema con un trattino interno (*meh₂-tu-,
    *wréǵ-ye-), None per il resto. Una radice è la cima della sua famiglia; un tema deriva dalla sua radice. Solo nelle
    protolingue che hanno radici (CON_RADICI), e non i temi nominali: una forma che finisce in vocale (*kʷolso- «neck»)
    o che ha una sua pagina di nome o di aggettivo (*kekoh₂n- «stork») è una parola."""
    if not l.get('ricostruito') or not l['lemma'].endswith('-') or l.get('lingua') not in CON_RADICI:
        return None
    if '-' in l['lemma'].strip('-') or l.get('tema'):
        return 'tema'
    nudo = unicodedata.normalize('NFD', l['lemma'].rstrip('-'))
    nudo = ''.join(c for c in nudo if not unicodedata.combining(c))
    if l['lingua'] == 'ine-pro' and (nudo[-1:] in 'aeoāēō' or l.get('pos') not in (None, 'rad.')):
        return None
    return 'radice'


# con ъ e ь, che il protoslavo scrive in alfabeto latino (*mьrzěti prendeva «ě/i-conjugation» per traslitterazione)
LATINO_ESTESO = re.compile("[A-Za-zÀ-ɏḀ-ỿɐ-ʯʰ-˿ᴀ-ᶿⱠ-Ɀ꜠-ꟿ₀-₉⁰-⁹ъьЪЬ̀-ͯ'’ .·()/⁽⁾~=+*\\-]+")


def senza_lettere(t):
    """Un lemma fatto solo di cifre, segni e simboli non è una parola (it:24, sv:+, mul:++, un'emoji); i caratteri che
    Python non conosce (scritture recenti) non contano come segni."""
    return bool(t) and all(unicodedata.category(c)[0] in 'NPSZ' or unicodedata.category(c) == 'Cf' for c in t)


def scheletro(forma):
    """Le consonanti di una forma ricostruita, in ordine, per confrontare una parola con la sua radice: le laringali,
    i segmenti facoltativi («(s)», «(H)», «⁽ʷ⁾»), gli accenti e la labializzazione non contano, e nel grado zero w e y
    valgono u e i (*puH-yós e *pewH-)."""
    f = unicodedata.normalize('NFD', forma.split('@')[0].lstrip('*'))
    f = re.sub(r'\([^)]*\)|⁽[^⁾]*⁾', '', f)
    f = re.sub('[̥̩́̀̄̆͂ʷ]', '', f)
    f = re.sub(r'h[₁₂₃]|H', '', unicodedata.normalize('NFC', f)).replace('u', 'w').replace('i', 'y')
    out = []
    for ch in unicodedata.normalize('NFC', f):
        if ch in 'aeoāēōəɨ' or not (ch.isalpha() or ch == 'ʰ'):
            continue
        if ch == 'ʰ' and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


CONSONANTI_LARGHE = {**dict.fromkeys('kgqxhɣχ', 'K'), **dict.fromkeys('tdþðθ', 'T'), **dict.fromkeys('pbfɸβ', 'P'),
                     **dict.fromkeys('szšžśźćčʒ', 'S')}


def etimi_simili(a, b):
    """Due etimi citati possono essere la stessa parola, o una la base dell'altra: le consonanti in ordine, senza laringali
    né w e y, e per classe (velari, dentali, labiali, sibilanti), sono le stesse o le prime dell'altra. Le chiavi di due
    voci; serve a unisci_identificativi() per accorgersi di due omografi senza una pagina."""
    a, b = (x.split(':', 2)[2].split('@')[0] for x in (a, b))
    x, y = ([CONSONANTI_LARGHE.get(c[0], c[0]) for c in scheletro(re.sub(r':\d+$', '', t)) if c[0] not in 'wy'] for t in (a, b))
    n = min(len(x), len(y))
    return a == b or not n or x[:n] == y[:n]


def scheletro_notazione(forma):
    """Come scheletro(), ma per dire se due forme ricostruite sono la stessa forma in un'altra notazione: contano le
    laringali, i segmenti facoltativi, la labializzazione e la palatalizzazione (*h₂eǵ- e *h₃eǵ-, *gʰebʰ- e *gʰeh₁bʰ-,
    *(s)ker- e *ker-, *kʷ e *k sono teorie diverse); non contano le vocali, l'accento, la sillabicità e i trattini
    (*bʰudʰros e *bʰudʰrós, *sh₂ey-tro-m e *sh₂ey-trom, *pl̥h₂-nó-s e *pleh₂-no-s, *segisnu e *sagisnu)."""
    vocali = 'aeiouāēīōūəɨ'
    f, base = [], ''
    for ch in unicodedata.normalize('NFD', forma.split('@')[0].lstrip('*')):
        if ch in '\u0325\u0329':
            base = 'a'                  # la sillabicità (l̥, r̥): la sonante porta l'accento come una vocale (*h₂ŕ̥tḱos)
            continue
        if ch in '\u0301\u0300\u0304\u0306\u0342' and base in vocali:
            continue                    # gli accenti e la quantità delle vocali
        if not unicodedata.combining(ch):
            base = ch
        f.append(ch)
    out = []
    for m in re.finditer(r'\([^)]*\)|⁽[^⁾]*⁾|h[₁₂₃]|.', unicodedata.normalize('NFC', ''.join(f))):
        x = m.group(0)
        if len(x) > 1 or x == 'H':
            out.append(x)
            continue
        x = {'u': 'w', 'i': 'y'}.get(x, x)
        if x in vocali or not (x.isalpha() or x in 'ʰʷ'):
            continue
        if x in 'ʰʷ' and out:
            out[-1] += x
        else:
            out.append(x)
    return out


def scheletro_grafico(forma):
    """Le consonanti di una forma attestata, a meno della grafia: d, t, th, dh, þ, ð valgono uno, c, k, q uno, ʒ e ȥ
    dell'alto tedesco antico valgono z (guʒ e guz), le doppie una sola, le vocali (e w, y, h) non contano. thonarōn e donarōn hanno lo stesso scheletro; baillier e barer no."""
    f = norm(forma)
    for a, b in (('th', 'd'), ('dh', 'd'), ('t', 'd'), ('ph', 'f'), ('ch', 'k'), ('c', 'k'), ('q', 'k'), ('ʒ', 'z'), ('ȥ', 'z')):
        f = f.replace(a, b)
    out = []
    for ch in f:
        if ch.isalpha() and ch not in 'aeiouyhwāēīōū' and (not out or out[-1] != ch):
            out.append(ch)
    return out


def ha_la_forma_della_radice(parola, radice):
    """Le consonanti della radice compaiono, in ordine, nella parola (*trémti e *trem-; non *úp e *men-)."""
    p, r = scheletro(parola), scheletro(radice)
    i = 0
    for c in p:
        if i < len(r) and c == r[i]:
            i += 1
    return i == len(r)


def ha_la_forma_intera(parola, radice):
    """La parola comincia come la radice e ne ha tutti i segmenti in ordine, laringali comprese (*pénkʷtis e *penkʷ-; non
    *h₁nómn̥ e *nem-, *pótis e *peh₃-, *ǵénus e *ǵneh₃-, che per ha_la_forma_della_radice() combaciano). Una ī o una ū
    valgono la vocale breve più una laringale (*pī́ts e *peyH-), una laringale non precisata vale le altre, e la s mobile e
    i segmenti facoltativi non contano."""
    def segmenti(forma):
        f = re.sub('([iu])(\u0301?)\u0304', r'\1\2H', unicodedata.normalize('NFD', forma.split('@')[0]))
        return [x for x in scheletro_notazione(f) if x[0] not in '(⁽']

    def uguali(a, b):
        return a == b or 'H' in (a, b) and a[0] in 'hH' and b[0] in 'hH'
    p, r = segmenti(parola), segmenti(radice)
    if '(s)' in parola + radice:
        p, r = p[p[:1] == ['s']:], r[r[:1] == ['s']:]
    i = 0
    for x in p:
        i += i < len(r) and uguali(x, r[i])
    return bool(p and r) and i == len(r) and uguali(p[0], r[0])


def senza_accento(forma):
    """Una forma ricostruita senza l'accento di parola, che sta su una vocale o su una sonante sillabica (*h₁én → *h₁en);
    le palatali restano (*ḱ, *ǵ)."""
    out, base = [], ''
    for ch in unicodedata.normalize('NFD', forma):
        if ch in '\u0301\u0300' and base in 'aeiouəɨ\u0325\u0329':
            continue
        if not unicodedata.combining(ch) or ch in '\u0325\u0329':
            base = ch
        out.append(ch)
    return unicodedata.normalize('NFC', ''.join(out))


def cima_erede_della_radice(lc, lr):
    """Una cima che una parola dichiara come radice prende lo stesso la radice votata, se ne è l'erede o una formazione:
    una radice attestata (sa:क्रन्द् < *kelh₁-, sa:पलाय् < इ: la regola era per *ob-, un prefisso protoslavo che prendeva
    *delh₁- per il voto di *odolěti); la radice di una protolingua figlia con la sua forma (iir-pro:*dʰanH- < *dʰenh₂-,
    ine-bsl-pro:*plet- < *pleth₂-); un tema della stessa lingua con la sua forma (*wr̥dʰ-tó-s < *werdʰ-) o il suo nome
    radicale (*sḗh₂l < *seh₂l-). Mai una radice semitica (ق و ي non viene da ق و و), *ob- (non ha la forma di *delh₁-),
    *gʷḗn (non è un tema di *ǵneh₃-) o *úd (la stessa forma di *úd-, una variante)."""
    if any(' ' in x['lemma'] or '\u05be' in x['lemma'] for x in (lc, lr)):
        return False
    if lc['lingua'] != lr['lingua'] and not discende_da(lc['lingua'], lr['lingua']):
        return False
    if not lc['ricostruito']:
        return True
    if not lr['ricostruito'] or not ha_la_forma_della_radice(lc['lemma'], lr['lemma']):
        return False
    if lc['lingua'] != lr['lingua']:
        return True
    nuda = lr['lemma'].rstrip('-')
    return '-' in lc['lemma'].strip('-') or (norm(lc['lemma']) == norm(nuda) and lc['lemma'] != nuda)


def primo_antenato(c, presenti):
    """Il primo antenato di c che è una lingua del dizionario: le fasi che il dizionario non ha si saltano (l'ucraino,
    senza l'ucraino medio, discende dal ruteno antico)."""
    x, visti = antenato_lingua(c), {c}
    while x and x not in visti:
        if x in presenti:
            return x
        visti.add(x)
        x = antenato_lingua(x)
    return None


def discende_da(a, b):
    """La lingua a discende (strettamente) dalla lingua b."""
    b, visti = base_lingua(b), set()
    a = antenato_lingua(a)
    while a and a not in visti:
        if a == b:
            return True
        visti.add(a)
        a = antenato_lingua(a)
    return False


def base_lingua(c):
    if c in BASE:
        return BASE[c]
    if c.startswith('la-') or c in ('la', 'itc-ola'):
        return 'la'
    if c.startswith('grc-'):
        return 'grc'
    return c


def chiave(lingua, termine, omografo=1):
    return f'enwikt:{lingua}:{termine}' + (f':{omografo}' if omografo and omografo != 1 else '')


ANCORA_ETIMOLOGIA = re.compile(r'#Etymology[ _]([0-9]+)$')


def ancora_etimologia(termine):
    """«boil#Etymology 2», «inclavo#Etymology_2»: la citazione dichiara il numero dell'etimologia (l'omografo). Il termine
    senza l'ancora e il numero, o il termine com'è e None. Prima l'ancora restava nel lemma (43 voci come la-vul/inclavo#…)."""
    m = ANCORA_ETIMOLOGIA.search(termine or '')
    if m and m.start() > 0:
        return termine[:m.start()], int(m.group(1))
    return termine, None


def esc(v):
    if v is None:
        return r'\N'
    return str(v).replace('\\', '\\\\').replace('\t', ' ').replace('\n', ' ').replace('\r', ' ')


# I discendenti dichiarati (collega_discendenti) danno un'etimologia solo se, sulle parole che ne hanno già una, l'albero
# le mette nella stessa famiglia almeno in tante prove e in questa quota (il 15 novembre 2026: 90% su 108 mila)
DISCENDENTI_DICHIARATI = (500, 0.85)


# «alternative form of X», «Glagolitic spelling of X», «Epic and Ionic form of X»: la glossa di una sola variante
SOLA_VARIANTE = re.compile(r'^(?:[\w-]+,? (?:(?:and|or) )?)*(?:form|spelling|variant|romanization) of ', re.I)


class VociChiusura:
    """Le voci di una lingua di chiusura, lasciate nel loro file: in memoria restano la pagina, l'omografo, se è una
    ricostruzione e la posizione della riga, e una voce si legge quando una catena la raggiunge. Tenerle tutte lette
    (un dizionario per voce, per quaranta lingue) portava il parser a 7 GB, il limite della macchina del workflow."""

    def __init__(self, percorso):
        self.file = open(percorso, 'rb')
        self.posizioni = array('Q')
        self.pagine, self.omografi, self.ricostruite = [], array('I'), bytearray()

    def tutte(self):
        """Tutte le voci, in ordine, una alla volta (per costruire gli indici): dopo ognuna va chiamato segna()."""
        self.file.seek(0)
        pos = 0
        for riga in self.file:
            self.posizioni.append(pos)
            pos += len(riga)
            yield json.loads(riga)

    def segna(self, pagina, omografo, ricostruita):
        self.pagine.append(pagina)
        self.omografi.append(omografo)
        self.ricostruite.append(1 if ricostruita else 0)

    def leggi(self, i):
        self.file.seek(self.posizioni[i])
        return json.loads(self.file.readline())

    def __len__(self):
        return len(self.pagine)


class Importatore:
    def __init__(self):
        self.lessemi = {}            # chiave -> dict
        self.nomi_lingua = defaultdict(Counter)
        self.ipotesi = {}            # chiave -> dict (voci italiane)
        self.relazioni = []          # archi delle voci italiane
        self.intermedi = defaultdict(Counter)   # esito -> Counter((etimo, tipo, conf, forma))
        # esito -> Counter(((etimo, tipo, affisso, conf), …)): un composto a metà catena è l'etimo dell'anello di prima
        # («… -чьнии, … from Proto-Slavic *-ťь + *-ьňь», -шний)
        self.intermedi_composti = defaultdict(Counter)
        self.parti_dei_composti = set()      # le voci create dalle parti di un composto a metà catena (intermedi_composti)
        self.proposte_anelli = set()            # (forma, etimo): le ipotesi «or …» su una forma intermedia (bony < bugnon)
        self.doppioni, self.radici = set(), set()
        self.glossa_arco = {}                   # (esito, radice citata) -> la glossa con cui la pagina la cita (t=)
        self.formazioni_ambigue = set()   # voci formate con un prefisso o da più basi (Εὔβοια = εὐ- + βοῦς)
        self.chiusura = {}           # lingua -> indici delle voci di chiusura
        self.participi = set()       # (lingua, pagina) dei participi citati come etimi
        self.omografi_attestati = None      # (lingua, lemma) -> le voci con una loro pagina (glossa_di_un_omografo)
        self.dopo_citazione = ''     # il testo dopo il modello che si sta leggendo, fino alla fine della frase
        self.voce_in_lettura = None  # la voce che si sta leggendo (voce())
        self.parte_in_lettura = None        # la sua parte del discorso, come in Kaikki
        self.radici_in_lettura = set()      # (lingua, pagina) delle radici che dichiara
        self.campi_letti = None      # i campi di senso del registro, per radice_del_senso()
        self.verbi_detti = defaultdict(set)         # (lingua, participio) → i verbi, non quello delle tavole, che dice chi lo cita
        self.participi_non_legati = set()   # i participi di un altro verbo e i gradi di un altro tema (collega_participi)
        self.participi_al_verbo = []        # (voce, lingua, participio, verbo): gli archi passati dal lemma al verbo, per il registro
        self.participi_muti = set()         # (lingua, pagina, omografo, verbo): i lemmi che la loro pagina non spiega e che una
                                            # citazione dice participio di quel verbo (résumé, battu, latens)
        self.attestazioni = {}       # chiave del lessema -> (anno_da, anno_a, precisione)
        self.intere = set()          # lingue di chiusura importate intere (--intere la,grc), non solo dove le catene arrivano
        self.elenco = {}             # per una lingua con etimologia, i soli lemmi ammessi (--elenco en=frequenze.tsv.gz):
                                     # il lessico comune, senza nomi propri né locuzioni; le voci raggiunte entrano sempre
        self.esterni = set()         # con l'elenco, anche le voci con l'etimo in un'altra lingua (--esterni en): hound < enm
        self.glosse_precedenti = {}  # chiave → glossa del pacchetto pubblicato (--glosse-precedenti dati/lessemi.tsv.gz)
        self.glosse_definite = {}    # chiave → (la glossa da cui è nata la sua definizione, se ha un testo o solo la glossa
                                     # italiana), da --definizioni: può venire dal database, dove il pacchetto pubblicato
                                     # non ne dà una (*gʷṓws «cow»)
        self.comuni = {}             # nella lingua principale, i lemmi senza etimologia che entrano lo stesso (--comuni it=…):
                                     # quelli del lessico di frequenza, perché l'analisi di un testo li riconosca
        self.lette = set()           # le voci di cui si è letta la pagina (voce())
        self.voti_inversi = set()    # (forma «via», etimo): i voti dati al contrario da anello(), forme_attraverso_dall_etimo
        self.voti_da_affissi = set()  # (forma, etimo): i voti delle catene lette nelle pagine di un affisso o di un'enclitica
        self.seminati = set()        # le voci entrate dall'albero dei discendenti (semina_discendenti())
        self.chiuse = set()          # (lingua, posizione) delle voci di chiusura già lette (chiudi())
        self.risalita = set()        # lingue antiche (--risali hit,xcl): entra il lemma con un etimo già nel dizionario
        self.id_proprio = {}         # voce → l'identificativo che la sua pagina si dà ({{etymon|gem-pro|id=three}})
        self.con_ident = defaultdict(set)   # chiave senza identificativo → le chiavi con (*þrīz → *þrīz@three)
        self.identificativi_decisi = False      # unisci_identificativi() è passata: la voce senza identificativo è una parola
        self.uniti = {}              # chiave con identificativo → la voce a cui si è unita (unisci_identificativi)
        self.identificativi = []     # (chiave con identificativo, voce o None, regola): le parole ricostruite, per il registro
        self.ident_citato = {}       # (esito, etimo attestato) → l'identificativo della citazione (ὄψις < ὄψ<id:eye>)
        self.scelta_omografo = {}    # (esito, etimo) → come si è scelto l'omografo dell'etimo, se non per difetto: 'numero'
                                     # (boil#Etymology 2), 'forme' o 'radice' (risolvi), 'identificativo', o la regola che
                                     # l'ha spostato (precisa_omografi_parole)
        self.ultima_scelta = 'difetto'   # come risolvi() ha scelto l'omografo del suo ultimo termine
        self.termini_derivati = []   # --termini-derivati en=termini_derivati.tsv: i «Derived terms» per etimologia (filtra.py)
        self.senza_nomi = set()      # lingue intere senza nomi propri né locuzioni (--senza-nomi he)
        self.con_etimologia = set()  # lingue di chiusura di cui entrano tutte le voci con un'etimologia, ma non i lemmi
                                     # senza (--con-etimologia en): l'inglese ha centinaia di migliaia di lemmi vuoti
        self.prima_teoria = {}       # voce → la sua prima teoria, scritta solo a parole («From *(H)yeh₁-», iacio)
        self.ipotesi_alla_pari = set()    # voci con due ipotesi alla pari («From fiske or fisk + -eri»): la prima è accolta
        self.proposte_alla_pari = set()   # voci con le proposte elencate sulla parola («Proposals include: * … * …», iuxta)
        self.stat = Counter()

    # ---- lessemi ----
    def lessema(self, lingua, termine, glossa=None, translit=None, pos=None, omografo=1, ident=None):
        lingua = codice_lingua(lingua)
        termine = senza_modificatori(termine)
        # «xaa:زوق» dentro un {{ety}} di una voce spagnola: il codice è la lingua della parola, non parte del lemma
        m = re.match(r'^([a-z]{2,3}(?:-[a-z]{2,4})*):(\S.*)$', termine)
        if m and m.group(1) != lingua:
            lingua, termine = codice_lingua(m.group(1)), m.group(2)
        # due grafie in un rimando («minuzza//minuzzare», «lě / *li»): vale la prima
        termine = re.split(r'\s*//\s*|\s+/\s+', termine)[0]
        # «*h₃ed- (bite)»: una radice con il suo identificativo tra parentesi, come nei nomi delle categorie di Wiktionary;
        # letta così diventava una voce a sé (54 voci, 77 archi: *mey- (change), *peḱ- (pluck))
        m = re.fullmatch(r'(\*\S+-) \(([a-z][a-z ]*)\)', termine)
        if m:
            termine, ident = m.group(1), ident or m.group(2)
        termine = nome_pagina(lingua, termine)
        if ident is not None and not re.search(r'\w', ident):
            ident = None                # «<id:?>», «id=?»: nessun identificativo (*seyb-@?, *bʰew-@? erano nodi fantasma)
        ric = termine.startswith('*')
        if not ric and lingua in VARIETA_ATTESTATE:
            lingua = VARIETA_ATTESTATE[lingua]
        lemma = termine[1:] if ric else termine
        # un lemma già in alfabeto latino non ha traslitterazione: quella che arriva è un pezzo di glossa o di codice
        # («liquid lard(?)» per tucca, «ablative of <i …>manus</i>» per manu) e finirebbe nell'indirizzo della voce
        if translit and re.fullmatch(r"[\sA-Za-zÀ-ɏḀ-ỿ'’·.\-]+", lemma or ''):
            translit = None
        # né una forma ricostruita in alfabeto latino con pedici, lettere modificatrici e diacritici (*bʰōw- «literally»,
        # *-éh₂ «forms action nouns»: facevano ine-pro/literally), né un pezzo di HTML (l'egiziano pr-ꜥꜣ)
        if translit and ('<' in translit or (ric and LATINO_ESTESO.fullmatch(lemma or ''))):
            translit = None
        if not ric and base_lingua(lingua) == 'grc' and lemma and all(c in CIPRIOTA for c in lemma):
            lingua = 'grc-arp'          # sillabario cipriota: greco arcadocipriota, con il suo indice
        k = chiave(lingua, termine.lstrip('*') if not ric else termine, omografo)
        if ident and ric:
            self.con_ident[k].add(k + '@' + ident)
            k += '@' + ident            # radici omografe: *(s)ker-@cut e *(s)ker-@turn sono due nodi
        l = self.lessemi.get(k)
        if l is None:
            l = self.lessemi[k] = {'chiave': k, 'lingua': lingua, 'lemma': lemma, 'omografo': omografo, 'ricostruito': ric,
                                   'ident': ident if ric else None,
                                   'translit': translit, 'pos': pos or ('rad.' if lemma.endswith('-') and ric else None),
                                   'pronuncia': None, 'sensi': None,
                                   'glosse': Counter()}
        if glossa:
            l['glosse'][glossa] += 1
        if translit and not l['translit']:
            l['translit'] = translit
        if pos and (not l['pos'] or l['pos'] == 'rad.'):
            l['pos'] = pos              # la sua pagina dice che è un nome (*kekoh₂n- «stork»), non la radice che sembrava
        return k

    def aggiungi_sensi(self, k, pos, se):
        """I sensi di una sezione della pagina (una parte del discorso di un'etimologia) nella voce. La prima sezione dà la
        riga delle forme e i sensi; una sezione della stessa etimologia con un'altra parte del discorso aggiunge i suoi
        (fino a otto, come la prima), e allora ogni senso porta come terzo elemento la sua parte del discorso (quella di
        Kaikki: noun, verb), e la voce l'elenco delle sue parti del discorso ('p'). Prima la seconda sezione usciva come
        voce duplicata: en/boil² senza i sensi del verbo, es/naranja senza il frutto. La glossa della voce non cambia:
        scegli_glossa() non legge i sensi."""
        l = self.lessemi[k]
        pos = sys.intern(pos) if pos else ''
        prima = l.get('sensi')
        gia = prima.get('p') if prima else None
        if prima and (not pos or not gia or pos == gia or (isinstance(gia, list) and pos in gia)):
            return                      # la stessa sezione letta di nuovo, o una sezione senza parte del discorso
        if isinstance(se, str):         # il JSON di glosse.tsv, letto solo quando serve
            se = json.loads(se) if se else None
        if not prima:
            if se:
                if pos:
                    se['p'] = pos       # una parte del discorso sola: una stringa, che sensi.tsv non scrive
                l['sensi'] = se
            return
        if not se:
            return
        nuovi = [list(x[:2]) + [pos] for x in (se.get('s') or [])[:8]]
        if not nuovi:
            return                      # una sezione con la sola riga delle forme: la voce non cambia
        gia = [gia] if isinstance(gia, str) else list(gia)
        if len(gia) == 1:
            prima['s'] = [list(x[:2]) + [gia[0]] for x in prima.get('s') or []]
        prima['s'] = (prima.get('s') or []) + nuovi
        prima['p'] = gia + [pos]
        self.stat['sensi_di_altre_parti_del_discorso'] += len(nuovi)
        self.stat['voci_con_più_parti_del_discorso'] += len(gia) == 1

    def segna_scelta(self, esito, etimo, scelta=None):
        """Come si è scelto l'omografo dell'etimo di questo arco (self.scelta_omografo): l'ultima scelta di risolvi(), se
        non è per difetto. Il banco delle regole sugli omografi sono gli archi decisi da un numero o da un identificativo."""
        scelta = scelta or self.ultima_scelta
        if scelta != 'difetto':
            self.scelta_omografo.setdefault((esito, etimo), scelta)

    def chiave_di(self, lingua, termine):
        """La chiave che lessema() darebbe a questo termine, senza crearlo."""
        lingua = codice_lingua(lingua)
        termine = nome_pagina(lingua, termine)
        if not termine.startswith('*') and lingua in VARIETA_ATTESTATE:
            lingua = VARIETA_ATTESTATE[lingua]
        return chiave(lingua, termine)

    def nome_lingua(self, t, termine, mostra):
        codice = codice_lingua(t['a'].get('2'))
        e = t.get('e') or ''
        for pre in PREFISSI_ESPANSIONE:
            if e.startswith(pre):
                e = e[len(pre):]
                break
        for forma in (mostra, termine):
            if forma:
                i = e.find(forma)
                if i > 0:
                    nome = e[:i].strip()
                    if nome and ' and ' not in nome:
                        self.nomi_lingua[codice][nome] += 1
                    return

    # ---- una voce ----
    def voce(self, v, lingua_voce=None, parola=None, ident=None):
        """Una voce di Wiktionary. Con ident la sezione è quella di una parola ricostruita citata con quell'identificativo
        (*bukъ@beech, la seconda etimologia della pagina *bukъ): la voce è quella, non *bukъ:2 (chiudi())."""
        lingua_voce = lingua_voce or LINGUA
        parola, etimn = parola or v['w'], v.get('en')
        omo = int(etimn) if etimn and str(etimn).isdigit() else 1
        if ident:
            self.id_proprio.setdefault(chiave(lingua_voce, parola, omo), ident)     # l'albero dei discendenti la cita per numero
            omo = 1
        testo = senza_albero(v.get('t') or '')
        pos = POS.get(v.get('p'))
        if v.get('p') == 'noun':
            g = ((v.get('h') or [{}])[0].get('a') or {}).get('1', '')
            pos = 's.m.' if g.startswith('m') and 'f' not in g else 's.f.' if g.startswith('f') and 'm' not in g else 's.'
        glossa = (v.get('g') or [None])[0]
        k0 = self.lessema(lingua_voce, parola, glossa=glossa[:200] if glossa else None, pos=pos, omografo=omo,
                          translit=v.get('r') or None, ident=ident)
        if v.get('pr') and not self.lessemi[k0].get('pronuncia'):
            self.lessemi[k0]['pronuncia'] = v['pr']
        self.aggiungi_sensi(k0, v.get('p'), v.get('se'))
        if glossa:
            self.lessemi[k0].setdefault('propria', glossa[:200])   # la glossa della sua voce, non di una menzione
        if v.get('gf'):                 # la prima glossa della pagina, una forma: resta se è quella pubblicata
            self.lessemi[k0].setdefault('glossa_forma', v['gf'][:200])
        self.lette.add(k0)
        if v.get('id') and re.search(r'\w', v['id']):     # scritto dal filtro: {{etymon|…|id=eye}} della pagina
            self.id_proprio.setdefault(k0, v['id'].strip())
        for t in v.get('tpl') or []:
            if t.get('n') == 'etymon' and re.search(r'\w', (t.get('a') or {}).get('id') or ''):
                self.id_proprio.setdefault(k0, t['a']['id'].strip())
        if k0 in self.ipotesi or f'{k0}#wikt-o1' in self.ipotesi:
            # stessa etimologia, altra parte del discorso; anche quando la prima sezione ha scritto solo le sue
            # alternative (l'ipotesi principale senza archi non si scrive): rileggerla le scriveva due volte con le
            # stesse chiavi (paraculo, dork, mope: la prova dell'import del 16 dicembre 2026 si fermava)
            self.stat['voci_duplicate'] += 1
            return
        self.stat['voci'] += 1
        self.voce_in_lettura, self.parte_in_lettura, self.dopo_citazione = k0, v.get('p'), ''
        self.radici_in_lettura = {(codice_lingua(t['a'].get('2')), nome_pagina(codice_lingua(t['a'].get('2')), pulisci_parte(x)[0].lstrip('*')))
                                  for t in v['tpl'] if t['n'] == 'root' for x in map(t['a'].get, ('3', '4', '5')) if x}
        tpl, visti = [], set()
        for t in v['tpl']:              # via i duplicati consecutivi (inh + inh+)
            a = t['a']
            if t['n'] in CATENA:
                firma = (a.get('2'), a.get('3'))
                if firma in visti:
                    continue
                visti.add(firma)
            tpl.append(t)
        cursore, archi, origine, ordine = 0, [], 'etimo', 0
        # il dubbio della voce sta prima del suo primo etimo, o nel modello stesso: «From Old English croft, possibly from
        # Proto-Germanic *kruftaz» dubita dell'etimo lontano, non di croft (enm:croft), e la catena lo dice da sé
        fine_primo = len(testo)
        for t in tpl:
            e = t.get('e') or ''
            # un modello di catena senza termine non è un etimo: «Borrowed from Proto-Scythian, possibly: …» (Κολάξαϊς)
            senza_termine = t['n'] in CATENA and all((t['a'].get(x) or '').strip() in ('', '-') for x in ('3', '4'))
            if (t['n'] in CATENA or t['n'] in AFFISSI) and not senza_termine and e and testo.find(e) >= 0:
                fine_primo = testo.find(e) + len(e)
                break
        nudo = re.sub(r'[“"‘][^”"’]*[”"’]', ' ', testo[:fine_primo])          # le glosse tra virgolette non sono dubbi
        while re.search(r'\([^()]*\)', nudo):
            nudo = re.sub(r'\([^()]*\)', ' ', nudo)
        conf_voce = 1 if DUBBIO_FORTE.search(nudo[:60]) else 2 if DUBBIO.search(nudo[:40]) else 3
        if PROPOSTA_IMPERSONALE.search(testo):
            self.stat['pagine_con_proposte_impersonali'] += 1   # «Has been suggested to derive from …» (*suH-): certezza ≤ 2
        prec = k0
        catena_attiva = True
        primo = True
        alternative = []                # le altre ipotesi del testo, ciascuna una lista di archi, con certezza al massimo 2
        in_attesa = None                # «{{af|ro|a-}} + {{inh|ro|la-vul|*accaptiāre}}»: il prefisso aspetta la base
        # le proposte elencate (laedo, *bʰréh₂tēr): da dove cominciano, e se riguardano la parola (None: non ancora deciso)
        m_proposte = min(filter(None, (PROPOSTE.search(testo), NESSUNA_CONVINCE.search(testo), PROPOSTE_IN_PROSA.search(testo))),
                         key=lambda m: m.start(), default=None)
        nessuna_convince = bool(NESSUNA_CONVINCE.search(testo))
        modo_proposte, proposte_fatte, numero_libero = None, set(), 0
        elenco_proposte = bool(m_proposte) and bool(SEGNO_LISTA.search(testo, m_proposte.end()))
        principale_chiusa = False       # il primo etimo letto era già un'ipotesi alternativa (portio, newbie)
        fermo_lontano = None            # la catena si è fermata su un composto che spiega un etimo più lontano (camion)
        fermo_lontano_pos = -1          # e dove sta quel composto
        # il composto di un etimo lontano nell'ipotesi principale (modello, parti, posizione): se l'etimo vicino non ha un
        # modello (suicide < suīcīdium, scritto solo a parole; Erardo, «Proto-Germanic» senza termine), resta il ripiego
        # della parola con certezza al massimo 2, perché la voce non esca dalla sua famiglia
        ripiego, ripiego_analisi = None, None
        frase_senza_etimo = None        # la frase in cui il primo modello di catena non aveva un etimo utile (immurgu)
        prec_padre = None               # la forma da cui viene l'ultimo anello della catena (Bombaim per मुंबादेवी)
        proposte_viste = {}             # numero della proposta -> posizione in alternative (le preferenze del testo)
        pos_prima_alternativa = None    # dove comincia la prima ipotesi alternativa (l'ipotesi principale è prima)
        # la catena dentro un'ipotesi alternativa o una proposta: (forma, numero della proposta). Non dà archi alla parola,
        # ma i suoi anelli danno l'etimo alle forme intermedie, come la catena principale: «One ties it to Late Latin
        # *ballizāre, from Ancient Greek βαλλίζω» (balzare) fa *ballizo < βαλλίζω
        ramo = None
        dopo_radice = False             # il primo arco è la radice semitica dichiarata (filtra.py, radice_prima)
        # la forma su cui si fermava la catena quando cominciano le proposte su un etimo più lontano («From Proto-Hellenic
        # *áptō, of unclear origin. There are a number of competing theories …», ἅπτω): le proposte sono sue
        prec_proposte = None
        attraverso_tutti = None         # la forma «through» prima di «All eventually from C» (Schäre: schēre < sker)
        tetto_ignoto = None             # la forma della catena che il testo dice di origine ignota (bastard: bastardus)
        altra_accettata = None          # «Some researchers derive *kimdas from …»: la frase che propone l'etimo di un anello
        padre_tentato = None            # la forma di cui l'ultimo anello tentato era l'etimo (bunion: bony, per bubbone)
        either_su = None                # «absurdite, then from either …»: (forma, posizione) delle ipotesi che seguono
        pos_primo, pos_iter_prec = None, None   # dove sta il primo etimo dell'ipotesi principale
        directly_prima = False          # «borrowed directly from Latin dictiō or from …»: «directly» prima dell'ultimo anello
        alt_preferita = None            # l'alternativa che il testo preferisce («or rather», «or more likely»)
        alla_pari = False               # la prima alternativa è alla pari con la principale («From grinnen or grijnen + -iken»)
        # la forma confrontata di una parola condivisa («An eastern Mediterranean wanderwort of unknown origin; compare
        # Medieval Greek πίτα … Possibly from Vulgar Latin *picta», pitë): la proposta vale anche per lei (affini_non_etimi)
        affine_condiviso = None
        fine_etimo = None               # dove finisce l'espansione dell'ultimo modello etimologico letto
        influsso_aperto = None          # l'influsso scritto prima del primo etimo: il «from» che lo segue è il suo etimo
        for t in tpl:
            composto_c = composto_di_catena(t, lingua_voce)
            t = composto_c or t
            n, a, e = t['n'], t['a'], t.get('e') or ''
            pos_t = testo.find(e, cursore) if e else -1
            connettore = testo[cursore:pos_t] if pos_t >= 0 else ''
            connettore_grezzo = connettore
            # un inciso tra parentesi chiuse dentro il connettore non è un'interruzione: «from *gʷous
            # (compare Mycenaean qo-o), from *gʷṓws». Un etimo dentro le parentesi spezzerebbe il connettore
            # in due, quindi una parentesi chiusa qui contiene solo confronti e spiegazioni
            while True:
                senza = re.sub(r'\([^()]*\)', ' ', connettore)
                if senza == connettore:
                    break
                connettore = senza
            if pos_t >= 0:
                cursore = pos_t + len(e)
            self.dopo_citazione = testo[cursore:cursore + 200] if pos_t >= 0 else ''
            if n in ('doublet', 'dbt'):
                for x in [a.get(str(i)) for i in range(2, 8)]:
                    if x:
                        self.doppioni.add((k0, chiave(codice_lingua(a.get('1')) or lingua_voce, nome_pagina(lingua_voce, pulisci_parte(x)[0]))))
                continue
            if n == 'root':
                for i in range(3, 6):
                    x = a.get(str(i))
                    if x and a.get('2'):
                        ident = (a.get(f'id{i - 2}') or (a.get('id') if i == 3 else '') or '').strip() or None
                        self.radici.add((k0, self.lessema(codice_lingua(a['2']), pulisci_parte(x)[0], ident=ident)))
                continue
            if n == 'etydate':
                d = data_etydate(a)
                if d and k0 not in self.attestazioni:
                    self.attestazioni[k0] = d
                continue
            if n in ('onom', 'onomatopoeic'):
                origine = 'onomatopea'; continue
            if n in ('unk', 'unc') and archi and catena_attiva and not primo:
                # «From Proto-Hellenic *áptō, of {{unk|unclear}} origin» (ἅπτω): ignoto è l'etimo, non la parola; ma
                # l'etimo che il testo propone poi per quella forma è una proposta, con certezza al massimo 2 (bastard:
                # «… perhaps via Medieval Latin bastardus, of {{unk|obscure}} origin. Likely from Frankish *bāst»)
                self.stat['ignoti_su_un_etimo'] += 1
                tetto_ignoto = prec
                continue
            if n in ('unk', 'unc'):
                conf_voce = 1
                if n == 'unk':
                    origine = 'ignota'
                continue
            pos_eff = pos_t if pos_t >= 0 else cursore
            if pos_primo is None and not primo:
                pos_primo = pos_iter_prec
            pos_iter_prec = pos_eff
            etimologico = n in CATENA or n in AFFISSI
            fine_etimo_prec = fine_etimo
            if etimologico and pos_t >= 0:
                fine_etimo = pos_t + len(e)
            tetto_altra = False
            if etimologico:
                frase_t = senza_incisi(testo[inizio_frase(testo, pos_eff):pos_eff])
                m_altra = re.search(r'\bderives?\s+(\*?[^\s,;]+)\s+from\b', frase_t, re.I)
                # la parola tra «derive» e «from» è un'altra forma, non un avverbio: «derives ultimately from German
                # autsch» (ouch), «derives originally from a Late Latin *scarpsus» (scarce), «derives probably from
                # Suevic» (ontre), «derive either from» (γύαλον)
                if m_altra and (m_altra.group(1).lower() in ('it', 'this', 'them', 'these', 'the', 'both', 'all', 'its', 'one',
                                                             'either', 'perhaps', 'possibly', 'maybe', 'also', 'in', 'via',
                                                             'instead', 'rather', 'eventually', 'ultimately', 'thus', 'then')
                                or re.fullmatch(r'[a-z]+ly', m_altra.group(1))):
                    m_altra = None
                firma_altra = (inizio_frase(testo, pos_eff), norm(m_altra.group(1).lstrip('*'))) if m_altra else None
                if m_altra and catena_attiva and not primo and prec is not None and prec in self.lessemi and (
                        firma_altra == altra_accettata
                        or norm(m_altra.group(1).lstrip('*')) == norm(self.lessemi[prec]['lemma'].lstrip('*'))):
                    # l'«altra parola» è l'ultimo anello della catena: «From Proto-Baltic *kimdas … Some researchers
                    # derive *kimdas from … *kimti, from *kim-, from … *kem-» (cimds) è una proposta su *kimdas, con
                    # certezza al massimo 2, che prosegue nella sua frase
                    if firma_altra != altra_accettata:
                        connettore = senza_incisi(testo[firma_altra[0]:pos_eff])
                        self.stat['proposte_su_un_anello_della_catena'] += 1
                    m_altra, tetto_altra, altra_accettata = None, True, firma_altra
                if m_altra and norm(m_altra.group(1).lstrip('*')) != norm(parola.lstrip('*')):
                    # «But on other hand, ESSJa derive *obuťa from *obutъ + *-ja or *obuti + *-ťa» (*onuťa): l'etimologia
                    # di un'altra parola, citata per confronto
                    self.stat['etimi_di_un_altra_parola'] += 1
                    continue
                termine_es = ((a.get('3') or '').strip() or (a.get('4') or '').strip()) if n in CATENA else ''
                if (parola.lstrip('*').startswith('-') or parola.endswith('-')) and etimo_di_un_esempio(frase_t) \
                        and (termine_es.lstrip('*').startswith('-') or termine_es.endswith('-')) \
                        and re.search(r'\bfrom\b', frase_t[[m.end() for m in ESEMPIO.finditer(frase_t)][-1]:], re.I):
                    # un etimo che è a sua volta un affisso spiega l'affisso, non la parola d'esempio: «A new formation
                    # from words such as ion, from Ancient Greek -ου» (nb:-on < -ου); non gli affissi d'esempio («such as
                    # Belarusian -віч», -vitz)
                    self.stat['affissi_dopo_un_esempio'] += 1
                elif (parola.lstrip('*').startswith('-') or parola.endswith('-')) and etimo_di_un_esempio(frase_t):
                    # nella pagina di un affisso, le analisi di una parola d'esempio («such as the alternative analyses of
                    # Ἑλληνισμός as either Ἕλλην + -ισμός or ἑλληνίζω + -μός», -ισμός) spiegano l'esempio, non l'affisso
                    self.stat['etimi_di_un_esempio'] += 1
                    continue
            if etimologico and GRAFIA_ERRATA.search(re.split(r'[.;]\s+', connettore)[-1]) \
                    and not negata(re.split(r'[.;]\s+', connettore)[-1]):
                self.stat['grafie_errate_non_smentite'] += 1    # «New Latin, erroneously for araracanga» (aracanga)
            if etimologico and negata(re.split(r'[.;]\s+', connettore)[-1]):
                # «Erroneously percieved as verb-object compound, composed of mangia + mele; however it is a borrowing
                # from Sicilian Manciameli» (Mangiamele): l'etimo che il testo smentisce non è un'ipotesi
                self.stat['etimi_smentiti'] += 1
                continue
            if etimologico and m_proposte and pos_eff >= m_proposte.start():
                if modo_proposte is None:
                    # le proposte riguardano la parola solo se prima non c'è già il suo etimo: «From Proto-Italic *X.
                    # Further origin uncertain; proposals include …» discute *X, e la catena si ferma lì
                    frase_p = senza_incisi(testo[inizio_frase(testo, m_proposte.start()):m_proposte.end()])
                    if primo and not archi:
                        modo_proposte = 'parola'
                        conf_voce = min(conf_voce, 1 if nessuna_convince else 2)
                        self.stat['voci_con_proposte' + ('_non_convincenti' if nessuna_convince else '')] += 1
                    elif (re.search(r'\b(?:alternative|other|another)\b', frase_p, re.I) and not ELEMENTI.search(frase_p)
                          and not re.search(r'\b(?:further|ultimate\w*|first|second|part)\b', frase_p, re.I)) \
                            or re.search(r'\bintermediate\s+(?:form|stage|step)', re.split(r'[.:;]', testo[m_proposte.start():m_proposte.end() + 80])[0], re.I) \
                            or re.search(r'\bnative\s+(?:etymolog\w*|origins?|derivations?|explanations?)', frase_p, re.I):
                        # «Traditionally viewed as a Germanic borrowing, ultimately from *dōmaz … Attempts for native etymology
                        # include: * From *dʰewh₂- …» (*duma): l'etimologia «nativa» si oppone al prestito, è un'altra ipotesi
                        # sulla parola, non l'etimo di *dōmaz
                        # «From a derivative of Latin mergus, with various theories existing on the intermediate form: one
                        # derives it from … *merguliōnem» (somorgujo): le proposte sono sulla forma tra la parola e mergus,
                        # dunque altre ipotesi sulla parola, non l'etimo di mergus
                        # «Probably from Arabic فَرْد. Alternative theories include Arabic فَرْض and Latin fartus»
                        # (fardo): altre ipotesi sulla parola, accanto alla principale che resta
                        modo_proposte = 'altre'
                        self.stat['voci_con_altre_proposte'] += 1
                        catena_attiva = False
                    else:
                        modo_proposte = False
                        self.stat['catene_ferme_alle_proposte'] += 1
                        if catena_attiva and prec not in (None, k0):
                            prec_proposte = prec
                        catena_attiva = False
                if modo_proposte or prec_proposte is not None:
                    # una proposta per voce di elenco (o per frase, senza elenco): il suo primo etimo è l'ipotesi
                    tratto = testo[m_proposte.end():pos_eff]
                    if elenco_proposte:
                        numero = len(SEGNO_LISTA.findall(tratto))
                    else:
                        # senza elenco ogni etimo è una proposta («include Arabic فَرْض and Latin fartus»), tranne
                        # quello che prosegue la catena della proposta precedente («…, from …»)
                        if not proposte_fatte or not re.match(r'\s*[,;]?\s*(?:(?:ultimately|itself|in\s+turn|perhaps|possibly|probably|specifically)\s+)*(?:from|via|through|<)\b',
                                                                senza_incisi(connettore), re.I):
                            numero_libero += 1
                        numero = numero_libero
                    if numero not in proposte_fatte and re.search(r'\b(?:now\s+)?(?:usually|generally|widely)\s+rejected\b',
                                                                  senza_incisi(testo[inizio_frase(testo, pos_eff):pos_eff + len(e) + 200]).split('. ')[0], re.I):
                        # la proposta che il testo dice scartata («borrowing from it is now usually rejected», *-astrijā)
                        proposte_fatte.add(numero)
                        self.stat['proposte_scartate'] += 1
                    if numero not in proposte_fatte:
                        conf_p = 1 if nessuna_convince or DUBBIO_FORTE.search(senza_incisi(testo[inizio_frase(testo, pos_eff):pos_eff])) else 2
                        ramo = None
                        if modo_proposte:
                            archi_p = self.ipotesi_alternativa(n, a, k0, lingua_voce, archi, alternative, conf_p, testo, pos_eff, v)
                            if archi_p is not None:
                                proposte_fatte.add(numero)
                                if archi_p:
                                    alternative.append(archi_p)
                                    proposte_viste[numero] = (len(alternative) - 1, pos_eff)
                                    self.stat['alternative_dalle_proposte'] += 1
                                    if n in CATENA and len(archi_p) == 1:
                                        ramo = (archi_p[0]['etimo'], numero)
                        elif n in CATENA:
                            # la proposta sull'etimo più lontano è un'ipotesi di quell'etimo, con certezza al massimo 2:
                            # *áptō < *h₂ep- («Has been connected to … all from Proto-Indo-European *h₂ep-»)
                            r = self.termine_catena(t, k0, lingua_voce, False, v)
                            if r is not None:
                                proposte_fatte.add(numero)
                                self.anello(prec_proposte, r[0], r[1], conf_p, r[2], r[3], r[4])
                                self.stat['proposte_su_un_etimo_lontano'] += 1
                                ramo = (r[0], numero)
                        elif n in AFFISSI:
                            proposte_fatte.add(numero)    # un composto non è un anello: la proposta resta testo
                    elif ramo is not None and ramo[1] == numero:
                        ramo = self.prosegui_ramo(ramo, t, k0, lingua_voce, v, connettore, testo[cursore:])
                continue
            if etimologico and analisi_della_parola(testo, pos_eff) and \
                    not (primo and catena_attiva and fermo_lontano is None and not principale_chiusa):
                # «…, from Old French deshoneste, equivalent to dis- + honesty or dishonest + -y» (dishonesty), «; equivalent
                # to Bashkir + -ia» (Bashkiria): un'analisi della parola, non un'altra ipotesi e non l'etimo che viene prima.
                # Vale solo se la parola non ha nient'altro (ripiego_analisi)
                if n in AFFISSI and ripiego_analisi is None:
                    ripiego_analisi = (n, a)
                if n in CATENA and n != 'radice' and not primo and catena_attiva and prec not in (None, k0) and prec in self.lessemi:
                    # «*खण्डघर. Equivalent to کَھنْڈ + ـر, from Sanskrit खण्ड» (ur:کھنڈر): l'etimo dell'elemento è anche la
                    # base visibile dell'ultimo anello, una forma della sua lingua che comincia con lui (*khaṇḍa-ghara)
                    # (prima si guarda la forma del modello, senza creare la voce: un tentativo che non vota non lascia
                    # voci senza archi, che chiudi() leggerebbe come raggiunte)
                    lp_ = self.lessemi[prec]
                    l_x = codice_lingua(a.get('2'))
                    t_x = (a.get('3') or '').strip() or re.split(r'\s*[~;`]\s*|,\s+(?=\*)', (a.get('4') or '').strip(), maxsplit=1)[0].strip()
                    np_, nx_ = norm(lp_['lemma'].lstrip('*')), norm(pulisci_parte(t_x)[0].lstrip('*')) if t_x else ''
                    if l_x and base_lingua(l_x) == base_lingua(lp_['lingua']) and len(nx_) >= 2 \
                            and np_.startswith(nx_) and len(np_) - len(nx_) >= 2:
                        n_prima = len(self.lessemi)
                        r = self.termine_catena(t, k0, lingua_voce, False, v)
                        lx_ = self.lessemi.get(r[0]) if r is not None and r[0] != prec else None
                        nx_ = norm(lx_['lemma'].lstrip('*')) if lx_ else ''
                        if lx_ and base_lingua(lp_['lingua']) == base_lingua(lx_['lingua']) and len(nx_) >= 2 \
                                and np_.startswith(nx_) and len(np_) - len(nx_) >= 2 and not self.arco_impossibile(r[0], prec):
                            self.intermedi[prec][(r[0], 'generico', 2, None)] += 1
                            self.stat['basi_visibili_dopo_un_analisi'] += 1
                        elif r is not None and len(self.lessemi) > n_prima:
                            self.togli_voce_nuova(r[0], k0)
                            self.stat['basi_visibili_tentate_senza_voto'] += 1
                self.stat['analisi_della_parola_non_ipotesi'] += 1
                continue
            if etimologico and fermo_lontano is not None and primo and not principale_chiusa and pos_t < 0 and e:
                # il modello dell'etimo vicino che contiene il composto lontano: Kaikki dà prima il modello annidato
                # («Borrowed from Korean 불고기 (bulgogi, from 불 + 고기)», bulgogi; «*Kaziměrъ (…, from *kaziti + *mirъ)»,
                # Kazimierz; «μικρόνησος (…, from μικρός + νῆσος) + -ia», Micronesia): la parola va all'etimo vicino
                p0 = testo.find(e)
                if 0 <= p0 < fermo_lontano_pos:
                    catena_attiva, fermo_lontano, pos_eff = True, None, p0
                    connettore = senza_incisi(testo[inizio_frase(testo, p0):p0])
                    self.stat['etimi_vicini_di_un_composto_lontano'] += 1
            # il «+» e le parentesi contano dall'«or» in poi: «either derived from a u-stem derivative of the root +
            # *-ōną, or, if the alternative reconstruction *þakkōną is correct, inherited from *th₂gnéh₂ti» (*þakwōną)
            coda_alt = connettore
            for m_or in ALTERNATIVA.finditer(connettore):
                coda_alt = connettore[m_or.start():]
            # un confronto prima dell'«or» che apre una voce o una proposizione nuova non conta: «and influenced by Old
            # English clæmman; or * from Old English *clambrian» (clamber)
            nuova_voce = re.search(r'(?:[;.\n]|\*)\s*$', connettore[:len(connettore) - len(coda_alt)]) and coda_alt != connettore
            # (il tratto dopo l'etimo di prima conta per il «but»: «Further origin uncertain» è l'espansione di {{unc}}, che
            # il cursore ha già saltato; ma non l'inizio della frase prima del primo etimo, che parla della parola: «Of
            # uncertain origin, perhaps from A, but possibly from B» sono due ipotesi sulla parola, non B etimo di A)
            frase_prima = testo[fine_etimo_prec:max(fine_etimo_prec, pos_t - len(connettore_grezzo))] \
                if pos_t >= 0 and fine_etimo_prec is not None else ''
            # (il filtro lo dice quando la prima ipotesi l'ha letta dal testo: «From Ost or Old High German ostan»)
            altra_dal_filtro = a.get('altra') if etimologico and not primo else None
            alt_dopo = bool(altra_dal_filtro) or (not primo or principale_chiusa) and alternativa_vera(connettore, frase_prima) \
                and (DERIVA.search(connettore) or n in AFFISSI) and not CONFRONTO.search(coda_alt if nuova_voce else connettore) \
                and '+' not in coda_alt and coda_alt.count('(') <= coda_alt.count(')')
            but_sull_anello = etimologico and not primo and not alt_dopo and catena_attiva \
                and re.search(r'\bbut\s+(?:possibly|perhaps|probably|maybe)\s+(?:from|an?)\s', connettore, re.I) \
                and BUT_SULL_ANELLO.search(frase_prima + ' ' + connettore)
            if but_sull_anello:
                # «*malnos, of uncertain derivation, but perhaps from *mel- + *-nós» (sga:mall): la proposta è sull'ultimo
                # anello, non sulla parola, e la catena prosegue con la certezza del tratto dopo il «but»
                self.stat['proposte_but_sull_anello'] += 1
            # l'«or» dopo un anello della catena: un'altra ipotesi sull'etimo di una forma intermedia T, non sulla parola,
            # solo se il testo lo dice («ME absurdite, then from either Middle French absurdité, or from Late Latin
            # absurditas»; «ME clambren, then either: * … or * from Old English *clambrian»; «borrowed directly from …
            # or from …») o se l'etimo è in una lingua che non è quella di T, né sua sorella o discendente, né un'antenata
            # della parola (bunion: «ME bony, perhaps Italian bubbone, or more likely from Lombard bugnon»). Altrimenti
            # è un'altra ipotesi sulla parola: es:quitar «from Medieval Latin quitāre from Late Latin quietāre, or from
            # Latin quietus» (quietus non è l'etimo di quitāre), farm «…; or from Old English feorm»
            # (non se l'«or» sta già nello stesso tratto, tranne dopo «then either»: «*teh₂g-, either derived from … + *-ōną, or, if …, inherited from
            # *th₂gnéh₂ti» (*þakwōną) sono due vie della parola dalla radice)
            if etimologico and not primo and catena_attiva and prec not in (None, k0) \
                    and (m_either := re.search(r'\bthen\s+(?:from\s+)?either\b|\beither\b(?!.*\bor\b)', connettore, re.I | re.S)) \
                    and not alternativa_vera(senza_incisi(connettore[:m_either.start()])):
                # non dopo un «Or» che apre un'altra ipotesi sulla parola: «Deverbal from ingombrare + -o. Or formed
                # directly from the prefix in- with an uncertain stem …, either: * the Old French combre …; or * … cumulus»
                # (ingombro) sono due proposte sulla parola, non l'etimo di ingombrare
                either_su = (prec, pos_eff)
            bersaglio_or = None
            if etimologico and alt_dopo and not altra_dal_filtro and not primo and re.search(r'(?:^|[\s,;])or\b', coda_alt[:6], re.I) \
                    and '.' not in coda_alt and (padre_tentato is not None or either_su is not None):
                either_ok = either_su is not None and not re.search(r'\.\s+(?=[A-Z*“"])|\n', testo[either_su[1]:pos_eff])
                t_or = either_su[0] if either_ok else padre_tentato
                if t_or not in (None, k0) and n in CATENA:
                    lt_or = self.lessemi[t_or]['lingua']
                    l_alt = codice_lingua(a.get('2')) or lingua_voce
                    if either_ok or directly_prima or re.search(r'\bdirectly\b', coda_alt, re.I):
                        bersaglio_or = t_or
                    elif base_lingua(l_alt) == base_lingua(lingua_voce) or discende_da(lingua_voce, l_alt) \
                            or base_lingua(l_alt) == base_lingua(lt_or) or discende_da(l_alt, lt_or) \
                            or (antenato_lingua(l_alt) and antenato_lingua(l_alt) == antenato_lingua(lt_or)) \
                            or re.match(r'\s*;', connettore):
                        # (e dopo un punto e virgola l'«or» riguarda la parola: «Perhaps from Middle English *coppen, from
                        # Old English copian; or possibly from Middle French caper …; or possibly from Dutch kapen», cop)
                        self.stat['alternative_or_sulla_parola'] += 1
                    else:
                        bersaglio_or = t_or
                elif n in AFFISSI and catena_attiva and prec_padre is not None and '.' not in connettore:
                    # «possibly from Marathi मुंबादेवी or from bom + baim» (Bombay): un composto resta testo
                    self.stat['alternative_di_un_anello_lontano'] += 1
                    catena_attiva, ramo = False, None
                    continue
            if bersaglio_or is not None:
                r = self.termine_catena(t, k0, lingua_voce, False, v)
                ramo = None
                if r is not None and r[0] != bersaglio_or:
                    self.anello(bersaglio_or, r[0], r[1], 1 if DUBBIO_FORTE.search(connettore) else 2, r[2], r[3], r[4])
                    self.proposte_anelli.add((bersaglio_or, r[0]))
                    ramo = (r[0], None)
                self.stat['alternative_di_un_anello_lontano'] += 1
                catena_attiva = False
                continue
            if etimologico and alt_dopo:
                conf_alt = 1 if DUBBIO_FORTE.search(connettore) else 2
                if archi and pos_primo is not None and (altra_dal_filtro in ('pari', 'frase') or re.search(
                        r'\bor\b', connettore, re.I) and inizio_frase(testo, pos_eff) == inizio_frase(testo, pos_primo)):
                    # un'altra ipotesi sulla parola nella stessa frase della principale: «undã + -os, or possibly from
                    # Latin undōsus» (rup:undos), «From n- + tsingu or possibly from Latin incingō» sono teorie concorrenti,
                    # e la principale non resta a 3. Il filtro la vede anche se il suo modello viene dopo («From înfășa or
                    # possibly a Vulgar Latin root *infasciolāre, from Late Latin fasciāre», ro:înfășura)
                    conf_voce = min(conf_voce, 2)
                    self.stat['principali_a_due_per_un_or'] += 1
                archi_a = self.ipotesi_alternativa(n, a, k0, lingua_voce, archi, alternative, conf_alt, testo, pos_eff, v)
                ramo = None
                if archi_a:
                    alternative.append(archi_a)
                    if alt_preferita is None and archi and len(alternative) == 1 and (altra_dal_filtro == 'preferita'
                            or re.search(r'\bor\s*,?\s*(?:rather|better|preferably)\b', coda_alt, re.I)):
                        # «Perhaps from Latin lūstrō …; or rather, given the stressed vowel /o/, from Proto-Celtic
                        # *lowkstriko-» (lóstrego): il testo preferisce l'ipotesi dopo l'«or»
                        alt_preferita = len(alternative) - 1
                    alla_pari = alla_pari or altra_dal_filtro == 'pari' and len(alternative) == 1
                    if pos_prima_alternativa is None:
                        pos_prima_alternativa = pos_eff
                    if n in AFFISSI:
                        self.stat['alternative_composte_dopo_un_alternativa'] += 1
                    elif len(archi_a) == 1:
                        ramo = (archi_a[0]['etimo'], None)
                catena_attiva = False      # la catena dell'ipotesi principale finisce qui
                continue
            if etimologico and primo and not principale_chiusa and catena_attiva:
                segnale = seconda_ipotesi(testo, pos_eff, connettore, e)
                prima_t = None if segnale or pos_t < 0 else prima_teoria_a_parole(testo, pos_eff)
                if prima_t and any(x and x.strip('*- ') and pulisci_parte(x)[0] in prima_t
                                   for x in ([a.get('3'), a.get('4')] if n in CATENA else [a.get(str(i)) for i in range(2, 8)])):
                    # la prima teoria nomina lo stesso etimo: «From *h₂erǵ-. It is perhaps analyzable as … *h₂erǵ- +
                    # *-onts + *-os» (*h₂ŕ̥ǵn̥tom) è la stessa proposta, analizzata
                    prima_t = None
                if prima_t:
                    # la prima teoria è scritta solo a parole: questo etimo è la seconda (iacio, *ajjō); la radice
                    # dichiarata decide se coincide con la prima (chiudi_su_radici)
                    segnale = 'a_parole'
                    self.prima_teoria[k0] = prima_t[:400]
                if segnale:
                    # l'ipotesi principale è scritta solo a parole: questo etimo è un'altra ipotesi, non la principale
                    conf_alt = 1 if DUBBIO_FORTE.search(connettore) else 2
                    archi_a = self.ipotesi_alternativa(n, a, k0, lingua_voce, archi, alternative, conf_alt, testo, pos_eff, v)
                    if archi_a:
                        alternative.append(archi_a)
                        if pos_prima_alternativa is None:
                            pos_prima_alternativa = pos_eff
                        self.stat[f'alternative_seconda_ipotesi_{segnale}'] += 1
                        principale_chiusa, catena_attiva = True, False
                        ramo = (archi_a[0]['etimo'], None) if n in CATENA and len(archi_a) == 1 else None
                        continue
                    self.prima_teoria.pop(k0, None)
            if fermo_lontano is not None and primo and not principale_chiusa and inizio_frase(testo, pos_eff) > fermo_lontano:
                # dopo il composto di un etimo lontano, una frase nuova è un'altra ipotesi sulla parola («… appears
                # strange and unlikely. Perhaps from *pleh₃(w)-», ploro)
                if etimologico and ripiego is not None and \
                        ALTERNATIVA_FORTE.search(senza_incisi(testo[inizio_frase(testo, pos_eff):pos_eff])):
                    # ma una frase che si dice alternativa resta un'alternativa, e il composto lontano resta il ripiego
                    # dell'ipotesi principale: «Vṛddhi derivative of *उपहर, itself from the root उपहृ + -अ. Alternatively
                    # analyzable as a compound of उप- + हार» (उपहार)
                    archi_a = self.ipotesi_alternativa(n, a, k0, lingua_voce, archi, alternative, 2, testo, pos_eff, v)
                    if archi_a:
                        alternative.append(archi_a)
                        pos_prima_alternativa = pos_eff if pos_prima_alternativa is None else pos_prima_alternativa
                        self.stat['alternative_dopo_un_composto_lontano'] += 1
                    continue
                catena_attiva, fermo_lontano = True, None
            if not catena_attiva:
                if etimologico:
                    ramo = self.prosegui_ramo(ramo, t, k0, lingua_voce, v, connettore, testo[cursore:]) \
                        if ramo is not None and ramo[1] is None else None
                continue
            if n in AFFISSI:
                if not primo:
                    if prec not in (None, k0) and (composto_c or but_sull_anello):
                        # a metà catena il composto è l'etimo dell'anello di prima, un voto con più archi: «from Old East
                        # Slavic -чьнии, … from Proto-Slavic *-ťь + *-ьňь» (-шний: -чьнии < *-ťь + *-ьňь), «*malnos, of
                        # uncertain derivation, but perhaps from *mel- + *-nós» (sga:mall: *malnos < *mel-, certezza 2)
                        tratto_c = re.split(r'\bbut\b', connettore, flags=re.I)[-1] if but_sull_anello else connettore
                        conf_c = 1 if DUBBIO_FORTE.search(tratto_c) else 2 if DUBBIO.search(tratto_c) else 3
                        if prec in self.ipotesi or prec + '#wikt' in self.ipotesi or self.intermedi.get(prec):
                            # la forma ha già un'etimologia o un voto semplice, e risolvi_intermedi() scarterebbe il
                            # composto: le sue parti non diventano voci
                            nuovi_c = None
                            self.stat['composti_a_meta_catena_gia_decisi'] += 1
                        else:
                            n_prima = len(self.lessemi)
                            nuovi_c, _, _ = self.archi_affissi(a, self.parti_affissi(n, a), prec, lingua_voce, conf_c)
                            # le parti create qui: se il composto non vince, e nessun altro le usa, escono (risolvi_intermedi)
                            self.parti_dei_composti.update(islice(reversed(self.lessemi), len(self.lessemi) - n_prima))
                        if nuovi_c:
                            self.intermedi_composti[prec][tuple((x['etimo'], x['tipo'], x['affisso'], x['conf']) for x in nuovi_c)] += 1
                            self.stat['composti_a_meta_catena'] += 1
                    catena_attiva = False
                    continue
                parti = self.parti_affissi(n, a)
                testa_v = (v.get('w') or '').strip().lstrip('*')
                if solo_suffissi(parti) and not (testa_v.startswith('-') or testa_v.endswith('-')):
                    self.stat['composti_di_soli_suffissi'] += 1     # *-nos + *-yos non è un composto di ānniyos
                    continue
                if parti and all(e_affisso(p) for p, _ in parti) and not (testa_v.startswith('-') or testa_v.endswith('-')):
                    # la base che il modello non porta e il testo sì (mangallón: «from manga + {{af|gl|-allo|-ón}}»)
                    b = base_dal_testo(connettore_grezzo, lingua_voce, parola)
                    if b:
                        parti = [(b, None)] + parti
                        self.stat['basi_lette_dal_testo'] += 1
                if spiega_un_etimo_lontano(testo, pos_eff, self.parti_nella_lingua(a, parti, lingua_voce)):
                    # «from χαμουλκός, from χθών + ἑλκέω»: il composto è di χαμουλκός, non di camion; la catena si ferma.
                    # Nell'ipotesi principale (non dopo un «or …», camion) resta il ripiego, se l'etimo vicino non ha un modello
                    self.stat['composti_di_un_etimo_lontano'] += 1
                    catena_attiva, fermo_lontano, fermo_lontano_pos = False, inizio_frase(testo, pos_eff), pos_eff
                    if ripiego is None and not alternativa_vera(senza_incisi(testo[:pos_eff])):
                        # con la sua certezza: 3 se il testo prima del composto non ha dubbi (epicleidium «From New Latin,
                        # from epi- + κλείς + -ium»; tilslørt «… itself from til- + sløre»), 2 con «perhaps» (Erardo)
                        prima_c = senza_incisi(testo[:pos_eff])
                        conf_r = 1 if DUBBIO_FORTE.search(prima_c) else 2 if DUBBIO.search(prima_c) or '?' in prima_c else 3
                        ripiego = (n, a, pos_eff, min(conf_r, conf_voce))
                    elif primo and frase_senza_etimo == inizio_frase(testo, pos_eff):
                        # in un'altra ipotesi, il composto dell'etimo vicino che non ha un modello utile («Stüber
                        # proposes another etymology from virtual Proto-Celtic *ambi-ɸro-gusom, i.e. imm- + rogu»,
                        # immurgu): resta un'alternativa della parola, con certezza al massimo 2
                        nuovi, _, _ = self.archi_affissi(a, parti, k0, lingua_voce, 2)
                        if nuovi and not any({x['etimo'] for x in nuovi} == {x['etimo'] for x in alt} for alt in alternative):
                            alternative.append(nuovi)
                            pos_prima_alternativa = pos_eff if pos_prima_alternativa is None else pos_prima_alternativa
                            self.stat['composti_lontani_alternativi'] += 1
                    continue
                basi = [p for p, _ in parti if not e_affisso(p)]
                if any(e_affisso(p) and not p.lstrip('*').startswith('-') for p, _ in parti) or len(basi) >= 2:
                    self.formazioni_ambigue.add(k0)
                # «Either a noun formation of the verb avtale …, or from av- + tale» (avtale): l'analisi viene dopo un'altra
                # ipotesi scritta a parole, e la sua certezza è al massimo 2, come per il primo anello di una catena
                conf_af = 2 if alternativa_vera(senza_incisi(connettore_grezzo)) else 3
                nuovi, affissi, elementi = self.archi_affissi(a, parti, k0, lingua_voce, conf_af)
                if elementi:
                    self.stat['composti_di_elementi'] += 1
                if nuovi is None:
                    self.stat['solo_affissi'] += 1
                    # un prefisso senza base (agăța = a- + *accaptiāre): l'etimo dopo il «+» è la base, e la catena
                    # non si ferma; senza un «+» dopo, si ferma come prima
                    in_attesa = affissi
                    continue
                archi.extend(nuovi)
                primo = False
                prec = None             # la catena non prosegue oltre l'analisi in affissi
                continue
            if n == 'it-deverbal':
                b = (a.get('1') or '').strip()
                if b and primo:
                    m = re.search(r'\+ (-\w+)', e)
                    archi.append({'etimo': self.lessema(lingua_voce, b), 'esito': k0, 'tipo': 'derivazione', 'ordine': 1,
                                  'affisso': m.group(1) if m else None, 'conf': 3, 'forma': None})
                    primo, prec = False, self.lessema(lingua_voce, b)
                continue
            if n in LOCALI:
                b, lb = pulisci_parte(a.get('2') or '')
                if b == '-':
                    continue            # {{back-formation|la|-}} (ligo «legare»): nessun termine, vale l'etimo che segue
                if b and primo and n == 'variante':
                    # la parola di cui è variante, con la sua grafia di pagina (ὄνομᾰ → ὄνομα) e l'omografo giusto
                    lingua_b, pagina_b, omo_b, _ = self.risolvi(lb or codice_lingua(a.get('1')) or lingua_voce, b, None)
                    kb = self.lessema(lingua_b, pagina_b, omografo=omo_b)
                    self.segna_scelta(k0, kb)
                    if kb != k0:
                        archi.append({'etimo': kb, 'esito': k0, 'tipo': 'variante', 'ordine': 1, 'affisso': None, 'conf': 3, 'forma': None})
                        self.stat['varianti_legate_al_lemma'] += 1
                        primo, prec = False, kb
                        if (a.get('t') or '').strip():
                            # «Perhaps a variant of coto (“stump”)» (gl:escotar): la glossa sceglie tra gli omografi di coto
                            self.glossa_arco.setdefault((k0, kb), a['t'].strip()[:80])
                    continue
                if b and primo:
                    kb = self.lessema(lb or codice_lingua(a.get('1')) or lingua_voce, b)
                    archi.append({'etimo': kb, 'esito': k0, 'tipo': LOCALI[n], 'ordine': 1, 'affisso': None, 'conf': 3, 'forma': None})
                    primo, prec = False, kb
                elif b and a.get('altra') and n != 'variante':
                    # l'altra ipotesi è una formazione nella lingua della voce: «From berg or clipping of bergsäker + -is»
                    # (bergis), «Either from manto or back-formation from ammantare» (ammanto)
                    kb = self.lessema(lb or codice_lingua(a.get('1')) or lingua_voce, b)
                    if kb != k0 and all(x['etimo'] != kb for alt in [archi, *alternative] for x in alt):
                        alternative.append([{'etimo': kb, 'esito': k0, 'tipo': LOCALI[n], 'ordine': 1, 'affisso': None, 'conf': 2,
                                             'forma': None}])
                        self.stat['alternative_formazioni_locali'] += 1
                        if pos_primo is not None and inizio_frase(testo, pos_eff) == inizio_frase(testo, pos_primo):
                            conf_voce = min(conf_voce, 2)
                    catena_attiva = False
                continue
            if n in CATENA and dopo_radice and not primo and n not in ('inh', 'inh+'):
                # dopo la radice semitica dichiarata, un prestito, un calco o un etimo di un senso è un'altra ipotesi,
                # con certezza al massimo 2 («Compare جَزَى. Or borrowed from Middle Persian …», جزية; «The meaning of
                # “sesame oil” may derive via a chain of calques from Akkadian», حل), non l'etimo della radice
                archi_a = self.ipotesi_alternativa(n, a, k0, lingua_voce, archi, alternative, 2, testo, pos_eff, v)
                ramo = None
                if archi_a:
                    alternative.append(archi_a)
                    pos_prima_alternativa = pos_eff if pos_prima_alternativa is None else pos_prima_alternativa
                    self.stat['alternative_dopo_la_radice_semitica'] += 1
                    if len(archi_a) == 1:
                        # il modello che segue prosegue la catena dell'alternativa (prosegui_ramo): «Perhaps from Aramaic
                        # זְגוּגִיתָא …, from Akkadian 𒍝𒅗𒅗𒌈» dà anche זְגוּגִיתָא < 𒍝𒅗𒅗𒌈
                        ramo = (archi_a[0]['etimo'], None)
                        self.stat['rami_aperti_dopo_la_radice_semitica'] += 1
                    if re.search(r'\b(?:or|cognate)\b', senza_incisi(testo[:pos_eff]), re.I):
                        # «Derived or cognate to Aramaic מִלָּה» (ملة), «Compare جَزَى. Or borrowed from Middle Persian»
                        # (جزية): un'origine discussa, e la radice resta l'accolta ma con certezza al massimo 2. Non per
                        # l'etimo di un senso (حل: «The meaning of “sesame oil” may derive via … calques from Akkadian»)
                        conf_voce = min(conf_voce, 2)
                        self.stat['radici_semitiche_discusse'] += 1
                catena_attiva = False
                continue
            if n in CATENA:
                if in_attesa is not None and not (primo and '+' in connettore) and termine_di_catena(a):
                    catena_attiva = False      # il prefisso non ha trovato la sua base: la catena si ferma
                    continue
                r = self.termine_catena(t, k0, lingua_voce, primo, v, (connettore, testo, pos_eff, pos_t + len(e) if pos_t >= 0 else -1))
                if r is None:
                    if primo:
                        frase_senza_etimo = inizio_frase(testo, pos_eff)
                    continue
                kt, tipo, mostra, glossa_t, scelta_t = r
                if influsso_aperto is not None:
                    forma_i, influsso_aperto = influsso_aperto, None
                    if primo and kt != forma_i and re.fullmatch(r'\s*,?\s*(?:(?:itself|ultimately|in\s+turn|probably|possibly|'
                                                                r'perhaps)\s+)*from\s+', connettore, re.I):
                        # «Possibly influenced by Frankish *kopp, from Proto-Germanic *kuppaz» (la:cuppa), «A form of gavel
                        # influenced by Middle French gabelle, from Late Latin gabella» (gabel): l'etimo è dell'influsso,
                        # non della parola (prima la:cuppa < *kuppaz, e *kopp restava senza etimo)
                        conf_i = 1 if DUBBIO_FORTE.search(connettore) else 2 if DUBBIO.search(connettore) else 3
                        if self.anello(forma_i, kt, tipo, conf_i, mostra, glossa_t, scelta_t, connettore, testo[cursore:],
                                       lingua_voce) is True:
                            influsso_aperto = kt
                            self.stat['etimi_degli_influssi'] += 1
                        continue
                if ELEMENTI.search(connettore) and not (primo and ACCORCIAMENTO_DEL_PRIMO.search(connettore)):
                    self.stat['catene_ferme_agli_elementi'] += 1
                    catena_attiva = False
                    continue
                ultima_c = re.split(r'[.;]\s+', connettore)[-1]
                m_aff = re.search(r'\b(?:related|akin|cognate)\s+(?:to|with)\b|\b(?:compare|cf)\b', ultima_c, re.I)
                l_aff = codice_lingua(a.get('2')) or lingua_voce
                dopo_e = testo[pos_t + len(e):] if pos_t >= 0 else ''
                affine_proposto = None
                if primo and m_aff:
                    # «related to» fa parte della proposta di un etimo, non è un semplice confronto, quando: un «from» lo
                    # precede nella stessa proposizione («From or related to Porzelke», portzelky; «perhaps from or related
                    # to буба», bubă; «From or cognate with Avestan 𐬫𐬀𐬊𐬥𐬀», جن); tra lui e l'etimo c'è una via o una forma
                    # («related to French côté via Middle French costé», cote; «related to or is a negated form of
                    # *strašьnъ», năstrușnic); dopo l'etimo il testo dice «or borrowed from it» (cioarã); la forma porta il
                    # suo etimo («or related to Vulgar Latin *toccare, itself from Frankish *tukkōn», takoj); o è l'unica
                    # proposta della pagina, con un modello di catena e nessun «from» prima («As proposed by Palmer, may
                    # be related to Luwian 𒈦𒈾𒀭𒍝», Παρνασός). Con certezza al massimo 2
                    if re.search(r'\b(?:from|borrowed|derived|inherited)\b', ultima_c[:m_aff.start()], re.I):
                        affine_proposto = 'con_il_from'
                    elif re.search(r'\b(?:via|through|(?:negated\s+|variant\s+|alternative\s+)?form\s+of|variant\s+of)\b',
                                   ultima_c[m_aff.end():], re.I):
                        affine_proposto = 'con_la_via'
                    elif re.match(r'\s*(?:\([^()]*\)\s*)*,?\s*or\s+(?:borrowed|derived|inherited|a\s+borrowing|a\s+loan)'
                                  r'(?:\s+(?:from|of))?\s+(?:it|them)\b', dopo_e, re.I):
                        affine_proposto = 'o_prestito'
                    elif re.match(r'\s*(?:\([^()]*\)\s*)*,?\s*itself\s+(?:\w+\s+){0,2}from\b', dopo_e, re.I):
                        affine_proposto = 'con_il_suo_etimo'
                    elif re.match(r'related\b', m_aff.group(), re.I) and not archi and n in CATENA and n != 'radice' \
                            and not re.search(r'\b(?:from|borrowed|derived|inherited|borrowing|derivative)\b',
                                              senza_incisi(testo[:max(0, pos_t)]), re.I):
                        affine_proposto = 'unica_proposta'
                if primo and m_aff and not affine_proposto \
                        and not re.search(r'\b(?:from|borrowed|derived|inherited)\b', ultima_c[m_aff.end():], re.I) \
                        and base_lingua(l_aff) != base_lingua(lingua_voce) and not discende_da(lingua_voce, l_aff):
                    # (non un'antenata: «Uncertain. Perhaps related to Proto-Indo-European *bʰelǵʰ-» (fulcio) è la proposta
                    # di un etimo, con certezza 1)
                    # «From ἄλυς. May be related to Latin alucinor» (ἀλύω): un affine non è un etimo (prima ἀλύω <
                    # alucinor, e il ciclo con alucinor < ἀλύω toglieva l'arco giusto)
                    self.stat['affini_non_etimi'] += 1
                    if affine_condiviso is None and kt != k0 and PAROLA_CONDIVISA.search(testo):
                        affine_condiviso = kt
                    continue
                ultima_s = senza_incisi(ultima_c)
                m_infl = re.search(r'\b(?:(?:under|with)\s+the\s+influence\s+of|influenced\s+by|by\s+(?:the\s+)?influence\s+of|'
                                   r'contaminat\w+\s+(?:with|by)|(?:modified|altered|reshaped)\s+(?:after|by\s+association\s+with))\s*$',
                                   ultima_s, re.I)
                # «Borrowed from or at least influenced by Polish czekolada» (чакаляда), «From or under the influence of
                # German Pocken» (богиње), «possibly via or influenced by French corpus» (Korpus²): l'influsso è la versione
                # più debole della stessa proposta d'origine, e l'etimo resta, con certezza al massimo 2
                etimo_o_influsso = bool(m_infl) and bool(re.search(
                    r'\b(?:from|borrowed|derived|inherited|through|via)\s*,?\s+(?:or|and/or)\s+(?:\w+\s+){0,3}$',
                    ultima_s[:m_infl.start()], re.I))
                if m_infl and not etimo_o_influsso:
                    # «derived from paroli, possibly modified under the influence of French parler» (parlay): un influsso
                    # non è un etimo, e non continua la catena. A metà catena la ferma: «from Old French cointe, influenced
                    # by Latin comptus, from cōmō» (quaint), cōmō è l'etimo di comptus, non di cointe. Al primo etimo il
                    # «from» che segue è dell'influsso (influsso_aperto)
                    self.stat['influssi_non_etimi'] += 1
                    if not primo:
                        catena_attiva = False
                        self.stat['influssi_che_fermano_la_catena'] += 1
                    elif kt != k0:
                        influsso_aperto = kt
                    continue
                if not primo and prec in self.lessemi and kt != prec and forma_ricostruita(self.lessemi[prec]) == 'radice' \
                        and forma_ricostruita(self.lessemi[kt]) == 'radice' and archi \
                        and re.search(r'[.;]\s+(?=[A-Z])', connettore) and not DERIVATO_DI.search(connettore) \
                        and not re.search(r'\b(?:extension|enlargement|extended|variant|ultimately)\b', connettore, re.I) \
                        and (teoria_su_un_altra_radice(connettore) or self.stat.update(['radici_dopo_una_radice_confrontate'])):
                    # una radice non ha etimi: una seconda radice dopo la prima, in un'altra frase, è un'altra teoria sulla
                    # parola («from presumed *h₂wodh₂-. Kloekhorst derives it instead from *weth₂-», 𒌓𒋻; «… from *h₂ey- …
                    # However, Kloekhorst rejects this and argues for … from *h₁ep-», 𒉺𒀀𒄿), non un anello da scartare
                    archi_a = self.ipotesi_alternativa(n, a, k0, lingua_voce, archi, alternative,
                                                       1 if DUBBIO_FORTE.search(connettore) else 2, testo, pos_eff, v)
                    if archi_a:
                        alternative.append(archi_a)
                        pos_prima_alternativa = pos_eff if pos_prima_alternativa is None else pos_prima_alternativa
                        conf_voce = min(conf_voce, 2)
                        self.stat['radici_dopo_una_radice_come_alternative'] += 1
                    catena_attiva, ramo = False, None
                    continue
                # (dopo un dubbio sull'anello, «but perhaps from» conta solo per il suo tratto: perhaps dà 2)
                conn_conf = re.split(r'\bbut\b', connettore, flags=re.I)[-1] if but_sull_anello else connettore
                conf = 1 if DUBBIO_FORTE.search(conn_conf) else 2 if DUBBIO.search(conn_conf) else 3
                if affine_proposto:
                    conf = min(conf, 2)
                    self.stat[f'affini_proposti_come_etimi_{affine_proposto}'] += 1
                if etimo_o_influsso:
                    conf = min(conf, 2)
                    self.stat['influssi_proposti_come_etimi'] += 1
                if re.search(r'\bcontaminat\w+\s+from\s*$', ultima_s, re.I):
                    # «educus …, contaminated from Latin ebulum by Gaulish odocos» (*aduk): ebulum è la base, contaminata
                    # da odocos; un'origine incerta, con certezza al massimo 2 (prima un influsso, che fermava la catena)
                    conf = min(conf, 2)
                    self.stat['contaminazioni_dalla_base'] += 1
                if etimologico and tetto_altra:
                    conf = min(conf, 2)
                if tetto_ignoto is not None and tetto_ignoto == prec and not primo and conf > 2:
                    conf = 2
                    self.stat['etimi_di_forme_ignote_a_certezza_2'] += 1
                if primo and re.search(r'\bor\b', connettore, re.I):
                    conf = min(conf, 2)         # «From terra, or from Vulgar Latin *terraceus»: è un'alternativa
                    self.stat['primi_anelli_alternativi'] += 1
                if primo:
                    padre_tentato, directly_prima = k0, False
                    if affine_condiviso is not None and kt not in (k0, affine_condiviso) \
                            and not discende_da(self.lessemi[kt]['lingua'], self.lessemi[affine_condiviso]['lingua']):
                        # la forma confrontata, senza una pagina sua (il greco medievale non ha un dump), prende la stessa
                        # proposta come voto di forma intermedia, con certezza al massimo 2: πίτα < *picta
                        self.intermedi[affine_condiviso][(kt, tipo, min(conf, conf_voce, 2), mostra)] += 1
                        self.stat['etimi_delle_parole_condivise_alla_forma_confrontata'] += 1
                    if kt != k0:
                        self.segna_scelta(k0, kt, scelta_t)
                        archi.append({'etimo': kt, 'esito': k0, 'tipo': tipo, 'ordine': 1,
                                      'affisso': ' '.join(in_attesa) if in_attesa else None,
                                      'conf': min(conf, conf_voce), 'forma': mostra})
                        if in_attesa:
                            self.stat['prefissi_con_la_base_dopo_il_piu'] += 1
                        if glossa_t:
                            # (le radici omografe, precisa_omografe; le parole omografe, precisa_omografi_parole)
                            self.glossa_arco.setdefault((k0, kt), glossa_t[:80])
                    in_attesa = None
                    primo, prec = False, kt
                    dopo_radice = n == 'radice'
                    if a.get('anelli'):
                        # i livelli annidati del {{ety}} messo davanti dal filtro (clāmō < *klām- < *kl̥h₁m- < *kelh₁-)
                        for chiave_a, lingua_a, termine_a in json.loads(a['anelli']):
                            ka = self.lessema(lingua_a, termine_a)
                            if chiave_a in AFFISSI and self.lessemi[prec]['ricostruito']:
                                self.lessemi[prec]['tema'] = True   # *kl̥h₁m- = *kelh₁- + *-mós: un tema, non una radice
                            if ka == prec or not self.anello(prec, ka, CATENA.get(chiave_a, 'derivazione'), 3, None, None, None):
                                break
                            prec_padre, prec = prec, ka
                            self.stat['anelli_annidati_di_ety'] += 1
                    continue
                if archi and kt not in (k0, prec, archi[0]['etimo']) and \
                        re.search(r'(?:^|[.;]\s+)(?:first\s+)?attested\b(?:[^.;]|\.(?!\s+[A-Z]))*\bas\s*$', connettore, re.I):
                    # «Borrowed from Classical Persian عَجَب, borrowed from Arabic عَجَب. First attested as Old Punjabi ਅਜਬੁ»
                    # (pa:ਅਜਬ, con l'{{ety}} messo in testa): la forma attestata è una fase antica della parola, con la sua
                    # stessa origine (ਅਜਬੁ < fa-cls:عجب, certezza al massimo 2), non l'etimo dell'ultimo anello (prima
                    # fa-cls:عجب < ਅਜਬੁ). Se il modello non la dà come un'eredità, la catena si ferma e basta
                    if tipo == 'eredita' or discende_da(lingua_voce, self.lessemi[kt]['lingua']):
                        self.intermedi[kt][(archi[0]['etimo'], archi[0]['tipo'], min(conf, 2), None)] += 1
                        self.stat['forme_attestate_della_parola'] += 1
                    catena_attiva = False
                    continue
                padre_tentato, directly_prima = prec, bool(re.search(r'\bdirectly\b', connettore, re.I))
                tipo_primo = archi[-1]['tipo'] if archi and archi[-1]['etimo'] == prec else None
                esito_a = self.anello(prec, kt, tipo, conf, mostra, glossa_t, scelta_t, connettore, testo[cursore:],
                                      lingua_voce, tipo_primo)
                if esito_a is True and (e_pagina_affisso(v) or v.get('p') in POS_ENCLITICHE):
                    self.voti_da_affissi.add((prec, kt))
                if not esito_a:
                    catena_attiva = False
                    continue
                if esito_a in ('attraverso', 'attraverso_tutti'):
                    # la forma «through» non è un anello: la catena resta sull'etimo di prima, e «Ultimately from C» dopo
                    # è l'etimo di quello (commandeer: commanderen < commander)
                    attraverso_tutti = kt if esito_a == 'attraverso_tutti' else None
                    continue
                if attraverso_tutti is not None and attraverso_tutti != kt and esito_a is True:
                    # «All eventually from Old Norse sker»: anche la forma «through» ne viene (schēre < sker)
                    self.intermedi[attraverso_tutti][(kt, tipo, min(conf, 2), None)] += 1
                    self.stat['forme_attraverso_da_tutti'] += 1
                attraverso_tutti = None
                prec_padre, prec = prec, kt
        self.dopo_citazione = ''
        if k0 not in self.attestazioni:
            d = data_prosa(testo)
            if d:
                self.attestazioni[k0] = d
                self.stat['date_dalla_prosa'] += 1
        if not archi and modo_proposte == 'parola' and not nessuna_convince and proposte_viste:
            # le proposte elencate sulla parola: resta l'ipotesi principale, con certezza al massimo 2, quella che il testo
            # preferisce (nuntius, amainar) o la prima se la maggioranza delle proposte arriva alla stessa forma (degë: *dwi-)
            scelta = proposta_scelta(testo, m_proposte.end(), elenco_proposte, proposte_viste)
            if scelta is not None:
                archi = [{**x, 'conf': min(x['conf'], 2)} for x in alternative.pop(scelta[0])]
                modo_proposte = 'scelta'
                self.stat[f'proposte_scelte_{scelta[1]}'] += 1
        if not archi and origine == 'etimo' and modo_proposte != 'parola':
            # il composto di un etimo lontano senza l'etimo vicino (suicide, Erardo, amesteca), o l'analisi della parola
            # (Bashkir + -ia): gli elementi restano archi della parola, con certezza al massimo 2, perché la voce non esca
            # dalla sua famiglia
            for nome, rip in (('lontano', ripiego), ('analisi', ripiego_analisi)):
                if rip:
                    nuovi, _, _ = self.archi_affissi(rip[1], self.parti_affissi(rip[0], rip[1]), k0, lingua_voce,
                                                     rip[3] if len(rip) > 3 else 2)
                    if nuovi:
                        archi = nuovi
                        self.stat[f'ripieghi_{nome}'] += 1
                        break
        if not archi and origine == 'etimo' and alternative and principale_chiusa and pos_prima_alternativa is not None:
            # l'ipotesi principale è scritta solo a parole, ed è un composto con un elemento del composto alternativo:
            # «Possibly from boter + *ramme … Alternatively perhaps from boter + *ham» (boterham): boter è in tutte le
            # teorie, e resta accolto. Solo un elemento accanto a un «+» in tutte e due: una parola che la principale
            # nomina per un confronto o per negarla («a native word; compare German X. Alternatively from X») no
            principale = ' ' + nudo_per_confronto(senza_incisi(testo[:inizio_frase(testo, pos_prima_alternativa)])) + ' '

            def nel_composto(lemma):
                x = r'(?<![\w*])' + re.escape(nudo_per_confronto(lemma)) + r'(?!\w)'
                return re.search(x + r'\s*\+|\+\s*' + x, principale)
            comuni = [x for x in alternative[0] if len(alternative[0]) >= 2 and not e_affisso(self.lessemi[x['etimo']]['lemma'])
                      and len(nudo_per_confronto(self.lessemi[x['etimo']]['lemma'])) >= 3
                      and nel_composto(self.lessemi[x['etimo']]['lemma'])]
            if comuni:
                archi = [{**x, 'conf': min(x['conf'], 2)} for x in comuni]
                self.stat['etimi_comuni_alle_ipotesi'] += 1
        if alla_pari and alt_preferita is None and archi and not any(self.ha_pagina(x['etimo']) for x in archi) \
                and all(self.ha_pagina(x['etimo']) for x in alternative[0]):
            # tra due ipotesi alla pari, quella la cui parola ha una pagina: *sokolъ «from *sokotati or *sočiti + *-olъ», nl:neger
            # «from earlier negro or from French nègre». L'altra porta a una parola senza niente sotto, e resta un'alternativa
            alt_preferita = 0
            self.stat['alternative_alla_pari_con_una_pagina'] += 1
            alla_pari = False
        if alt_preferita is not None and archi:
            # la preferita diventa l'ipotesi principale e la prima un'alternativa, tutte e due con certezza al massimo 2
            archi, alternative[alt_preferita] = ([{**x, 'conf': min(x['conf'], 2)} for x in alternative[alt_preferita]],
                                                 [{**x, 'conf': min(x['conf'], 2)} for x in archi])
            self.stat['alternative_preferite_dal_testo'] += 1
        # nessun etimo due volte nella stessa ipotesi, nessuna alternativa vuota o uguale a un'ipotesi di prima
        archi = unici(archi)
        alternative = [unici(alt, self.lessemi) for alt in alternative]
        alla_pari_con = alternative[0] if alla_pari and alt_preferita is None and archi and alternative else None
        viste_alt, rimaste = {frozenset(x['etimo'] for x in archi)}, []
        for alt in alternative:
            firma = frozenset(x['etimo'] for x in alt)
            if alt and firma not in viste_alt:
                viste_alt.add(firma)
                rimaste.append(alt)
        alternative = rimaste
        if alla_pari_con and alternative and alternative[0] is alla_pari_con:
            self.ipotesi_alla_pari.add(k0)          # quale delle due porta a un'etimologia si sa a catene lette (scegli_alla_pari)
        conf = min([x['conf'] for x in archi] + [conf_voce]) if archi else conf_voce
        for i, alt in enumerate(alternative, 1):
            kh = f'{k0}#wikt-o{i}'
            self.ipotesi[kh] = {'chiave': kh, 'esito': k0, 'etichetta': f'Wiktionary (altra ipotesi {i})', 'stato': 'alternativa',
                                'confidenza': min([x['conf'] for x in alt] + [conf_voce, 2]), 'origine': 'etimo', 'nota': None}
            for j, x in enumerate(alt):
                self.relazioni.append({**x, 'ipotesi': kh, 'chiave': f'{kh}#{j}'})
            self.stat['ipotesi_alternative_dal_testo'] += 1
        if not archi and origine == 'etimo':
            # con le proposte elencate sulla parola nessuna è l'ipotesi principale: se l'ipotesi della voce mancasse,
            # promuovi_alternative() accoglierebbe la prima dell'elenco, una scelta che la pagina non fa
            if modo_proposte == 'parola':
                self.proposte_alla_pari.add(k0)     # nessuna teoria è la principale: la scelta resta aperta
            if conf_voce == 1 or modo_proposte == 'parola':
                origine = 'ignota'
            elif re.search(r'\b(?:unknown|uncertain|unclear|obscure)\s+(?:\w+\s+)?(?:element|component|part)\b', senza_incisi(testo), re.I):
                # «From ἀντι- + an unknown element» (Ἀντικύρα): il prefisso senza base non dà archi, e la parola resta
                # d'origine ignota con la sua nota, non senza ipotesi
                conf = conf_voce = 1
                origine = 'ignota'
                self.stat['elementi_ignoti_origine_ignota'] += 1
            else:
                self.stat['senza_archi'] += 1
                return
        self.ipotesi[k0] = {'chiave': k0 + '#wikt', 'esito': k0, 'etichetta': 'Wiktionary',
                            'stato': 'accolta' if conf >= 3 else 'alternativa', 'confidenza': conf, 'origine': origine,
                            'nota': testo[:1200] or None}
        for i, x in enumerate(archi):
            x['ipotesi'] = k0 + '#wikt'
            x['chiave'] = f'{k0}#wikt#{i}'
            self.relazioni.append(x)

    def togli_voce_nuova(self, k, k0):
        """Toglie la voce k appena creata da un tentativo che non ha dato un arco (l'ultima di self.lessemi), con quello
        che la sua creazione ha lasciato: nessuna voce senza archi da un tentativo."""
        if k not in self.lessemi or next(reversed(self.lessemi)) != k:
            return
        del self.lessemi[k]
        self.ident_citato.pop((k0, k), None)
        if '@' in k:
            self.con_ident.get(k.split('@', 1)[0], set()).discard(k)

    def una_forma(self, lingua, termine):
        """Più forme di una parola attestata nello stesso modello («ἀββα,ἀββᾶς»; «subterrō, subterrāre», soterrar): vale la
        prima, se ha una pagina; tra due forme che differiscono per la maiuscola il nome comune («Contractor, contractor»,
        કોન્ટ્રાક્ટર). Se la prima non ce l'ha non vale un'altra perché ce l'ha: la grafia che ha una pagina può essere un'altra
        parola («bøna, bøn», böna «fagiolo»: bøn è «preghiera»; «hof, houf, houve», hoof: houve è «cappuccio»). Vale la prima
        già nota, o la prima. Le forme ricostruite le sceglie una_ricostruita()."""
        parti = [x.strip() for x in termine.split(',') if x.strip()]
        if not parti:
            return ''
        self.stat['termini_multipli'] += 1
        pagine = (self.chiusura.get(lingua) or {}).get('lemmi', ())
        comune = parti[0][:1].lower() + parti[0][1:]
        if comune != parti[0] and comune in parti and nome_pagina(lingua, comune) in pagine \
                and base_lingua(lingua) not in MAIUSCOLA_DEI_NOMI:
            return comune
        if parti[0].startswith('*') or nome_pagina(lingua, parti[0]) in pagine:
            return parti[0]
        return next((x for x in parti if self.chiave_di(lingua, x) in self.lessemi), parti[0])

    def una_ricostruita(self, lingua, termine, glossa=None):
        """Più forme ricostruite nello stesso argomento («*kankl-  *kantl-», olt:kañklės; «*ahýh ~ *aíh», sq:ai): la prima, o, se
        non ha una pagina, la prima che ce l'ha («*ubrusъ, *obrusъ», юбрусе), senza il separatore. A una radice la pagina non basta:
        di 29 coppie, 11 portavano a un altro senso («*welk-, *welg-», *walkaną «to turn»: *welg- è «moist»). Vale se è la radice che
        la voce dichiara ({{root}}: *fukkōną, «*pug-, *pewǵ-», 110 parole), o se la pagina ha una sola radice e la glossa della
        citazione ha una linea di senso con lei o con il suo campo. Due parole unite da «and» («*čajiti and *tajiti», чаїти) o da
        «+» non sono due forme della stessa: la prima. Una forma sola e una parola attestata restano come sono."""
        if not termine.startswith('*'):
            return termine
        forme = [prima_forma(x) for x in re.split(r'(?:\s*[~;`,]\s*|\s+)(?=\*)(?![^<>]*>)', termine)]
        if len(forme) < 2:
            return termine
        self.stat['termini_con_due_forme'] += 1
        if '+' in termine or re.search(r'\band\s+\*', termine):
            return forme[0]
        idx = self.chiusura.get(lingua) or {}
        pagine = [nome_pagina(lingua, pulisci_parte(x)[0].lstrip('*')) for x in forme]
        if pagine[0] in idx.get('lemmi', ()):
            return forme[0]
        for x, pagina in zip(forme[1:], pagine[1:]):
            if pagina in idx.get('lemmi', ()) and (not pagina.endswith('-') or (lingua, pagina) in self.radici_in_lettura
                                                   or self.radice_del_senso(lingua, pagina, glossa)):
                self.stat['termini_con_due_forme_dalla_pagina'] += 1
                return x
        return forme[0]

    def radice_del_senso(self, lingua, pagina, glossa):
        """La pagina ha una sola radice, e questa glossa ha una linea di senso con la sua o con il suo campo (*þurpą «room, dwelling»:
        *treb- «wooden beam», con «dwelling» nel campo)."""
        sezioni = (self.chiusura.get(lingua) or {}).get('ricostruite', {}).get(pagina, {})
        if len(sezioni) != 1 or not glossa:
            return False
        sezione = next(iter(sezioni.values()))
        if len(sezione.etimologia) > 1:
            return False
        if self.campi_letti is None:
            self.campi_letti = campi_radici()
        base = chiave(lingua, '*' + pagina)
        campo = set().union(*(self.campi_letti.get(k, ()) for k in (base, *(f'{base}@{i}' for i in (*sezione.etimologia, *sezione.sensi)))))
        return legate(parole(glossa), parole(sezione.glossa)) or bool(parole(glossa) & campo)

    def termine_catena(self, t, k0, lingua_voce, primo, v, contesto=None):
        """La voce dell'etimo di un modello di catena ({{inh}}, {{bor}}, {{der}}…): (voce, tipo, forma, glossa, scelta), o
        None se il modello non dà un etimo valido. contesto: (connettore, testo, posizione del modello, fine della sua
        espansione o -1), per le forme ricostruite con il trattino nelle pagine che non sono di un affisso."""
        n, a, e = t['n'], t['a'], t.get('e') or ''
        lingua, termine = codice_lingua(a.get('2')), (a.get('3') or '').strip()
        if not termine:
            # {{inh|it|la-vul||*terraceus}}: una forma senza pagina sta nel quarto argomento
            termine = re.split(r'\s*[~;`](?!\s*\*)\s*', (a.get('4') or '').strip(), maxsplit=1)[0].strip()
        termine = self.una_ricostruita(lingua, termine, a.get('5') or a.get('t') or a.get('gloss'))
        if not lingua or not termine or termine == '-':
            return None
        termine = pulisci_parte(termine)[0]
        if '<' in termine or '>' in termine:
            self.stat['termini_con_modificatori_annidati'] += 1
            return None
        if ',' in termine:
            termine = self.una_forma(lingua, termine)
            if not termine:
                return None
        # due grafie della stessa forma («*q-d-m//*qdm», nella radice ebraica ק־ד־ם): vale la prima, come in lessema()
        if '//' in termine:
            termine = termine.split('//')[0].strip()
            self.stat['termini_con_due_grafie'] += 1
        if '/' in termine or re.match(r'^[A-Z][a-z]+:', termine):
            self.stat['termini_spuri'] += 1       # «i/languages A to L»: link interni di Wiktionary
            return None
        voce_affisso = e_pagina_affisso(v)
        if not termine.startswith('*') and (termine.startswith('-') or termine.endswith('-')) and not voce_affisso:
            self.stat['affissi_in_catena'] += 1   # «ex-» non è una parola: un affisso resta testo
            return None
        if termine.startswith('*-') and not voce_affisso:
            # nemmeno un segmento ricostruito: «Kortlandt argues that Proto-Indo-European *-dʰw- would evolve into Latin
            # -b-» (plebs) diventava anello e cima della catena. Ma una forma legata che il testo propone come origine
            # resta: «From Proto-Iranian *-paHā» (𐫁𐫀𐫗, un nome), «From Proto-Indo-Aryan *-ća» (च, un'enclitica), «From
            # Proto-Celtic *-gusom, prefixed with uss-» (uccu), «ultimately from Proto-North Iroquoian *-nat-» (kanata):
            # il connettore dice «from», nessun «+» né parentesi aperta, e la frase non la chiama suffisso, desinenza,
            # elemento, tema o parte (θάνατος, 𐌰𐌷𐌼𐌰, ուստ, αἰπόλος restano fuori). Nelle famiglie dei temi legati
            # (TEMI_LEGATI) il trattino segna il tema, e il testo può nominare altri affissi («*-iko·tay (“skirt”), with an
            # empty prefix and contemptive suffix», machicote)
            # Il connettore deve introdurre proprio la forma: tra «from» e la forma solo avverbi o il nome di una lingua,
            # mai un'altra parola («From *dobrъ with *-ota», *dobrota: il «from» è della base, il suffisso no)
            # Mai se la frase cita prima un affisso della parola («The origin of -ստ (-st) is uncertain; perhaps from
            # *-dh-to», ուստ) o se il «from» non introduce la forma («words containing the final Proto-Algonquian
            # *-a·xkw-», hackmatack)
            conn, testo_c, pos_c, fine_c = contesto or (None, '', 0, -1)
            frase, dopo = testo_c[inizio_frase(testo_c, pos_c):pos_c], testo_c[fine_c:fine_c + 80] if fine_c >= 0 else ''
            periodo = testo_c[max((m.end() for m in re.finditer(r'\n|\.\s+', testo_c[:pos_c])), default=0):pos_c]
            legata = conn is not None and '+' not in conn and conn.count('(') <= conn.count(')') \
                and CONNETTORE_DELLA_FORMA.search(re.split(r'[.;]\s+', conn)[-1]) \
                and not re.match(r'\s*(?:\([^()]*\)\s*)?\+', dopo) \
                and not re.search(r'(?:^|\s)-\w|\w-(?:\s|$)', periodo) \
                and (TEMI_LEGATI.match(lingua) or not PEZZO_DELLA_PAROLA.search(frase + ' ' + dopo[:60]))
            if not legata:
                self.stat['suffissi_ricostruiti_in_catena'] += 1
                return None
            self.stat['forme_legate_ricostruite_come_etimi'] += 1
        mostra = (a.get('4') or a.get('alt') or '').strip() or None
        if mostra and ',' in mostra:
            mostra = None
        glossa_t = (a.get('5') or a.get('t') or a.get('gloss') or '').replace('”, “', ', ').strip() or None
        tr = (a.get('tr') or '').strip() or None
        if tr and ',' in tr:
            tr = None
        if not tr and mostra is None and re.search(r'[^\x00-\u024f]', termine):
            m = re.search(re.escape(termine) + r' \(([^,“”()]+)', e)
            tr = m.group(1).strip() if m else None
        if not termine.startswith('*') and re.fullmatch(r'(.+?)\(([^()]+)\)', termine) and \
                scrittura(termine.split('(')[0]) != scrittura(termine.split('(', 1)[1]):
            termine = termine.split('(')[0].strip()     # «구결(口訣)» (kwukyel): la grafia tra parentesi è un'altra
        if primo and not lemma_valido(codice_lingua(lingua) or lingua, ancora_etimologia(termine)[0], termine.startswith('*')):
            # «{{inh+|ro|la-vul||preb(i)ter}} or … {{inh|ro|la|presbyter}}» (preot): un primo etimo che non è una
            # forma valida uscirebbe con tutta l'ipotesi; vale l'etimo successivo
            self.stat['primi_etimi_non_validi_saltati'] += 1
            return None
        self.nome_lingua(t, termine, mostra)
        participio, variante = a.get('participio'), a.get('variante')       # filtra.testo_come_der
        if variante and self.meglio_la_variante(lingua, termine, participio, variante):
            self.stat['participi_alla_variante'] += 1
            termine, mostra, participio = variante, None, None
        else:
            variante = None
        lingua, termine, omo_t, forma_extra = self.risolvi(lingua, termine, mostra, verbo=bool(participio), forma=participio, glossa=glossa_t)
        mostra = mostra or forma_extra
        kt = self.lessema(lingua, termine, glossa=glossa_t, translit=tr, omografo=omo_t, ident=(a.get('id') or '').strip() or None)
        scelta_t = self.ultima_scelta
        if (a.get('id') or '').strip() and not termine.startswith('*'):
            self.ident_citato.setdefault((k0, kt), a['id'].strip())
        if glossa_t and termine.startswith('*') and termine.endswith('-'):
            # per il controllo delle radici omografe (GLOSSE_RADICI): chi cita la radice, e con quale senso
            citanti = self.lessemi[kt].setdefault('citanti', {}).setdefault(glossa_t, [])
            if k0 not in citanti and len(citanti) < 5:
                citanti.append(k0)
        tipo = 'variante' if variante else CATENA[n]
        # der resta indeterminato anche al primo livello: Wiktionary lo usa sia per la stessa parola
        # per via non precisata sia per le derivazioni («from Latin vertō» per il composto verticollo)
        if termine.endswith('-'):
            tipo = 'derivazione'        # una radice non è una parola
        return kt, tipo, mostra, glossa_t, scelta_t

    def meglio_la_variante(self, lingua, verbo, participio, variante):
        """«Perfect passive participle of adsimulō» e «alternative form of assimulātus» (adsimulatus): se il verbo non ha una
        pagina con un'etimologia, o ha due omografi e la forma non dice di quale è (flagrāns², variante di frāgrāns, da flagrō),
        vale il participio di cui la pagina è la variante, se c'è."""
        lingua = codice_lingua(lingua)
        idx = self.chiusura.get(lingua)
        if not idx or idx['con_etimo'] is None or nome_pagina(lingua, variante) not in idx['lemmi']:
            return False
        pagina = nome_pagina(lingua, ancora_etimologia(verbo)[0])
        pagina = nome_pagina(lingua, idx['forme'].get(pagina, pagina))
        verbi = idx['omo_verbi'].get(pagina, ())
        return pagina not in idx['con_etimo'] or len(verbi) > 1 and not self.omografo_della_forma(idx, lingua, pagina, participio, verbi)

    def anello(self, prec, kt, tipo, conf, mostra, glossa_t, scelta_t, connettore=None, seguito='', lingua_voce=None,
               tipo_primo=None):
        """Un anello della catena dopo il primo: kt è l'etimo di prec, una forma intermedia (risolvi_intermedi() conta i
        voti). False se il testo non prosegue la catena: dopo un «+», o dentro una parentesi aperta, il testo spiega un
        elemento del composto («три (… ultimately from *tréyes) + зуб (… ultimately from *ǵómbʰos)»); «or», «compare» o
        un connettore senza «from» la interrompono. Senza connettore (una proposta sull'etimo, già scelta) niente controlli.
        lingua_voce e tipo_primo (il tipo dell'arco dalla parola a prec, quando prec è il suo primo etimo) decidono il verso
        di una forma «via»."""
        if connettore is not None and ('+' in connettore or connettore.count('(') > connettore.count(')')):
            self.stat['catene_ferme_al_composto'] += 1
            return False
        if connettore is not None and prec is not None and ALTRA_FORMA.search(connettore):
            # «*hampr̥sā (“juniper”), possibly borrowed early into Arabic بَشَام from Hebrew בָּשָׂם» e «while all other forms
            # … are from βάλσαμον» (بيلسان): l'etimo che segue è di un'altra forma, non dell'anello (prima *hampr̥sā <
            # he:בשם, il protoiranico dall'ebraico)
            self.stat['catene_ferme_a_un_altra_forma'] += 1
            return False
        collegato = connettore is not None and prec is not None and not PROSEGUE.search(connettore) \
            and COLLEGATO.search(connettore) and not INTERROMPE.search(connettore)
        if collegato:
            conf = min(conf, 2)
            self.stat['anelli_proposti_dal_testo'] += 1
        elif prec is None or connettore is not None and (INTERROMPE.search(connettore) or not PROSEGUE.search(connettore)):
            self.stat['catene_interrotte'] += 1
            return False
        via = connettore is not None and re.search(r'\b(?:via|through)\b', connettore, re.I) \
            and not re.search(r'\b(?:from|ultimately)\b', connettore, re.I)
        if via and prec in self.lessemi and kt in self.lessemi \
                and discende_da(self.lessemi[prec]['lingua'], self.lessemi[kt]['lingua']):
            # una forma «via» in una lingua antenata non è un tramite, è l'origine: «traditionally connected to ὀρῑ́νω via
            # Proto-Indo-European *h₁er-» (Ἐρινύς) fa *Erīnū́s < *h₁er-, non un voto che dia un etimo alla radice
            via = False
            self.stat['forme_via_in_una_lingua_antenata'] += 1
        m_coord = re.match(r'^\s*(?:\([^()]*\)\s*)?(?:and|or|/)\s+[^,.;:\n]*?\bfrom\b', seguito or '', re.I) if via else None
        if m_coord and re.search(r'\b(?:borrowed|derived|inherited|loaned|borrowing|back-?formation|as\s+an?)\b',
                                 m_coord.group(), re.I):
            # il «from» di un'altra ipotesi, non delle forme coordinate: «either via Old Ruthenian упова́ти … and Old East
            # Slavic оупъвати or borrowed later from Church Slavonic» (уповати), «possibly via French Slovène or as a
            # back-formation from Eslovénia» (esloveno), «either through Old High German cunta or borrowed from a
            # northern language» (kunt): la forma resta un tramite
            self.stat['forme_via_con_il_from_di_un_altra_ipotesi'] += 1
        elif m_coord:
            # il «from» che segue altre forme coordinate dello stesso passo: «probably via Aramaic 𐡬𐡣𐡩𐡠 (mdyʾ) and
            # מוֹדְיָא (moḏyā) or Classical Syriac ܡܘܿܕܝܳܐ (moḏyā) from Akkadian» (almud) fa della forma un anello
            via = False
            self.stat['forme_via_con_il_from_dopo_le_coordinate'] += 1
        # («possibly via X, ultimately from Y», pántlika: X resta un tramite, e Y è l'etimo di prima, non di X)
        if via and not re.match(r'^\s*(?:\([^()]*\)\s*)?[,;]?\s*(?:(?:probably|possibly|perhaps|itself|in\s+turn|and|'
                                r'borrowed|derived|inherited|a|an|borrowing|derivative|loan|term)\s+)*from\b', seguito or '', re.I):
            # «from Gothic þwairhs, perhaps through Italian guercio» (guirriu), «From Ancient Greek καρπός, through French
            # carpo-» (carpo- romeno): la forma «through» sta tra la parola e l'etimo di prima, non ne è l'etimo (prima:
            # þwairhs < guercio). Se la catena prosegue con «from» è un anello: «story, via Medieval Latin historia from
            # Ancient Greek ἱστορίᾱ» (storey)
            if re.match(r'^\s*(?:\([^()]*\)\s*)?<', seguito or ''):
                # «Ultimately from Latin cornus, probably through Spanish cornizo < Vulgar Latin *corniceus» (corniso):
                # l'etimo della forma «through» è quello dopo «<», e la catena prosegue da lei (cornizo < *corniceus)
                self.stat['anelli_attraverso_con_etimo'] += 1
                return 'dalla_forma'
            self.stat['anelli_attraverso'] += 1
            fase_antica = prec is not None and kt != prec and tipo_primo == 'eredita' and lingua_voce and prec in self.lessemi \
                and (base_lingua(self.lessemi[prec]['lingua']) == base_lingua(lingua_voce)
                     or discende_da(lingua_voce, self.lessemi[prec]['lingua']))
            if fase_antica and kt in self.lessemi and (base_lingua(self.lessemi[kt]['lingua']) == base_lingua(self.lessemi[prec]['lingua'])
                                                       or discende_da(self.lessemi[kt]['lingua'], self.lessemi[prec]['lingua'])):
                fase_antica = False
                self.stat['forme_via_fasi_successive_dell_etimo'] += 1
            if fase_antica:
                # «From Old Danish prouest, via Middle Low German provest and Old French prevost» (da:provst): l'etimo di
                # prima è una fase antica della parola, ereditata, e la forma «via» è la strada che ha fatto lei: prouest <
                # provest, non il contrario. Pakt < pactus («From Latin pactus, via German Pakt») resta: lì il primo arco
                # è un prestito dalla fonte lontana. Non se la forma «via» è della lingua dell'etimo o di una sua figlia
                # (forme_via_fasi_successive_dell_etimo): «Inherited from Latin soror, possibly through a Vulgar Latin
                # *sora», «via Old Church Slavonic -ъкъ» dopo *-ъkъ, «via Prakrit 𑀫𑀚𑁆𑀛𑁂» dopo मध्ये॑ stanno tra l'etimo e la
                # parola, e vale il voto di sempre (*sora < soror)
                self.intermedi[prec][(kt, tipo if tipo != 'eredita' else 'generico', min(conf, 2), mostra)] += 1
                self.stat['forme_via_etimo_della_fase_antica'] += 1
                return True
            if prec is not None and kt != prec:
                # il dato giusto è il contrario: la forma «through» viene dall'etimo di prima, con certezza al massimo 2
                # («From Latin pactus, via German Pakt»: Pakt < pactus; sapun: σαπούνιον < sapo). Con «All eventually from
                # C» dopo, C è l'etimo di tutte le forme (Schäre: schēre < sker, non < skären): lo dà il chiamante
                if re.match(r'^[^.;\n]*[.;]\s*(?:all|both|each)\b[^.;\n]*?\bfrom\b', seguito or '', re.I):
                    return 'attraverso_tutti'
                # il tipo è quello della parola dalla forma «through», ma al contrario un'eredità vale solo se la lingua
                # della forma discende da quella dell'etimo, e allora è un'eredità anche un prestito («From Proto-Semitic
                # *ḥamṯ- … via Hebrew חֹמֶשׁ», syc:ܚܘܡܫܐ: l'ebraico non prende in prestito dal protosemitico); tra due lingue
                # che non discendono l'una dall'altra è un prestito («perhaps from Latin tostus via a Proto-Brythonic
                # *tost», cy:tost; «from Proto-Brythonic *efeiθ, via Latin effectus», cy:effaith), nella stessa un generico
                lk, lp = self.lessemi[kt]['lingua'], self.lessemi[prec]['lingua']
                if discende_da(lk, lp):
                    tipo_b = 'eredita' if tipo in ('eredita', 'prestito') else tipo
                    self.stat['forme_attraverso_eredita_dall_antenata' if tipo == 'prestito' else 'forme_attraverso_tipo_della_pagina'] += 1
                elif tipo == 'eredita' and base_lingua(lk) != base_lingua(lp) and not discende_da(lp, lk):
                    tipo_b = 'prestito'
                    self.stat['forme_attraverso_prestito_non_eredita'] += 1
                else:
                    tipo_b = 'generico' if tipo == 'eredita' else tipo
                self.intermedi[kt][(prec, tipo_b, min(conf, 2), None)] += 1
                self.voti_inversi.add((kt, prec))
                self.stat['forme_attraverso_dall_etimo'] += 1
            return 'attraverso'
        if prec in self.lessemi and tipo in TRASMISSIONE and \
                base_lingua(self.lessemi[prec]['lingua']) == base_lingua(self.lessemi[kt]['lingua']) and \
                norm(self.lessemi[prec]['lemma']) != norm(self.lessemi[kt]['lemma']):
            tipo = 'generico'          # due parole diverse della stessa lingua: non è la stessa parola
            self.stat['trasmissioni_declassate'] += 1
        if tipo == 'eredita' and prec in self.lessemi:
            lp, lt = self.lessemi[prec], self.lessemi[kt]
            np_, nt = norm(lp['lemma']), norm(lt['lemma'])
            if len(nt) >= 3 and np_.startswith(nt[:max(3, len(nt) - 1)]) and len(np_) - len(nt) >= 3:
                tipo = 'generico'      # terrassa < terra: la forma più recente aggiunge un suffisso, è un derivato
                self.stat['eredita_declassate_derivati'] += 1
        if connettore and prec in self.lessemi and self.lessemi[prec]['ricostruito'] and DERIVATO_DI.search(connettore):
            self.lessemi[prec]['tema'] = True   # «*kekoh₂n- (“stork”), a reduplicated derivative of *keh₂n-»: non una radice
        if kt != prec:
            self.segna_scelta(prec, kt, scelta_t)
            self.intermedi[prec][(kt, tipo, conf, mostra)] += 1
            self.stat['anelli_intermedi'] += 1
            if glossa_t:
                self.glossa_arco.setdefault((prec, kt), glossa_t[:80])
        return not collegato

    def prosegui_ramo(self, ramo, t, k0, lingua_voce, v, connettore, seguito=''):
        """Il modello dopo un'ipotesi alternativa prosegue la sua catena («… *ballizāre, from Ancient Greek βαλλίζω»): un
        anello per la forma intermedia, e il ramo va avanti da lì. None se la catena del ramo finisce (un composto, un
        «or», un modello che non è di catena)."""
        if t['n'] not in CATENA or ELEMENTI.search(connettore):
            return None
        if re.search(r'\.\s+(?=[A-Z*“"#])|\n|(?:^|\s)[*#]\s', connettore) or ALTERNATIVA_FORTE.search(connettore):
            # il ramo di un'ipotesi finisce con la sua frase, con la sua voce di elenco e prima di un'altra ipotesi:
            # «# A derivative of palandrana, via Old French houppelande … # An allotrope of poltrone, ultimately from
            # Latin pullus» (pelandrone) non fa houppelande < pullus; «Another etymology … from *submerguc(u)lāre»
            # (somorgujo) non è l'etimo di *merguliōnem
            self.stat['rami_chiusi_a_fine_frase'] += 1
            return None
        r = self.termine_catena(t, k0, lingua_voce, False, v)
        if r is None:
            return None
        conf = 1 if DUBBIO_FORTE.search(connettore) else 2 if DUBBIO.search(connettore) else 3
        esito_a = self.anello(ramo[0], r[0], r[1], conf, r[2], r[3], r[4], connettore, seguito)
        if not esito_a:
            return None
        if esito_a in ('attraverso', 'attraverso_tutti'):
            return ramo                 # la forma «through» non è un anello del ramo
        self.stat['anelli_delle_alternative'] += 1
        return (r[0], ramo[1])

    def archi_affissi(self, a, parti, k0, lingua_voce, conf):
        """Gli archi di un'analisi in affissi ({{af}}, {{compound}}…): le basi sono gli etimi, gli affissi l'etichetta.
        Restituisce (archi, affissi, elementi): archi None se non c'è una base (un prefisso che aspetta la sua base),
        elementi vero se gli etimi sono due elementi di composizione (fotografia = foto- + -grafia)."""
        basi = [p for p in parti if not e_affisso(p[0])]
        affissi = [p[0] for p in parti if e_affisso(p[0])]
        elementi = False
        if not basi and len(parti) >= 2:
            basi, affissi, elementi = parti, [], True     # fotografia = foto- + -grafia: i due elementi sono gli etimi
        if not basi:
            return None, affissi, elementi
        nuovi = []
        tipo = 'derivazione' if len(basi) == 1 else 'composizione'
        # le glosse degli elementi ({{af|grc|ὄψ|-σις|t1=eye}}): tN o glossN, per la posizione del termine
        glosse_el, ident_el = {}, {}
        for j in range(1, 12):
            termine_j = (a.get(str(j + 1)) or '').strip()
            # l'omografo che l'elemento cita: id1 o «ὄψ<id:eye>» (ὄψ², che si dà id=eye, non ὄψ «voce»)
            m_id = re.search(r'<id:([^<>]+)>', termine_j)
            id_j = (a.get(f'id{j}') or (m_id.group(1) if m_id else '')).strip()
            if termine_j and id_j:
                ident_el[pulisci_parte(termine_j)[0]] = id_j
            g_j = (a.get(f't{j}') or a.get(f'gloss{j}') or '').strip()
            if not g_j:
                # la sintassi di {{ety}} porta la glossa nel termine: «ὄψ<t:eye>» (ὄψις, ὀφθαλμός)
                m_t = re.search(r'<(?:t|gloss):([^<>]+)>', termine_j)
                g_j = m_t.group(1).strip() if m_t else ''
            if termine_j and g_j:
                glosse_el[pulisci_parte(termine_j)[0]] = g_j[:80]
        for i, (b, lb) in enumerate(basi, 1):
            lingua_b, forma_b = lb or codice_lingua(a.get('1')) or lingua_voce, None
            fx = None
            if not b.startswith('*'):
                # un elemento che è una forma flessa va al suo lemma, come forma citata (quattrocchi < occhio,
                # «occhi»); le altre forme e i participi li lega poi collega_participi()
                lr, pr, omo_r, fx = self.risolvi(lingua_b, b, None, glossa=glosse_el.get(b), affisso=bool(affissi))
            if fx or (not b.startswith('*') and self.ultima_scelta == 'numero'):
                # anche un elemento che dichiara il suo omografo (boil#Etymology 2); le forme che distinguono gli
                # omografi qui non contano, come prima
                kb, forma_b = self.lessema(lr, pr, omografo=omo_r), fx
                self.segna_scelta(k0, kb)
            else:
                # senza l'ancora anche quando il numero non è della pagina (risolvi): «#Etymology 2» non resta nel lemma
                kb = self.lessema(lingua_b, ancora_etimologia(b)[0], ident=ident_el.get(b))
                if ident_el.get(b) and not b.startswith('*'):
                    self.ident_citato.setdefault((k0, kb), ident_el[b])
            if kb != k0:
                nuovi.append({'etimo': kb, 'esito': k0, 'tipo': tipo, 'ordine': i,
                              'affisso': ' '.join(affissi) or None, 'conf': conf, 'forma': forma_b})
                if glosse_el.get(b):
                    self.glossa_arco.setdefault((k0, kb), glosse_el[b])
        return nuovi, affissi, elementi

    @staticmethod
    def parti_nella_lingua(a, parti, lingua_voce):
        """Le parti di un'analisi in affissi sono tutte nella lingua della parola (kellgowser = kell + kowser, cornico),
        non nella lingua di un etimo più lontano (camion < … χαμουλκός < χθών + ἑλκέω)."""
        return all((l or codice_lingua(a.get('1')) or lingua_voce) == lingua_voce for _, l in parti)

    def ipotesi_alternativa(self, n, a, k0, lingua_voce, archi, alternative, conf, testo, pos, v):
        """Gli archi di un'altra ipotesi del testo (una proposta, «Alternatively, from outdoor + -s», «or from Latin
        patiēns»), con la certezza data. None se il modello non dà un'ipotesi; [] se la dà ma spiega un etimo più
        lontano (il composto di *deh₂y-dʰeh₁-e/o- nella proposta di laedo), e allora la proposta è comunque letta."""
        if n in CATENA:
            kt = self.etimo_alternativo(a, lingua_voce, k0, archi, alternative)
            # una radice non è una parola: il passaggio è una derivazione, come nell'ipotesi principale (cremo < *kerh₃-)
            tipo = 'derivazione' if kt and self.lessemi[kt]['lemma'].endswith('-') and self.lessemi[kt]['ricostruito'] else CATENA[n]
            return [{'etimo': kt, 'esito': k0, 'tipo': tipo, 'ordine': 1, 'affisso': None, 'conf': conf,
                     'forma': None}] if kt else None
        if n not in AFFISSI:
            return None
        parti = self.parti_affissi(n, a)
        testa_v = (v.get('w') or '').strip().lstrip('*')
        if solo_suffissi(parti) and not (testa_v.startswith('-') or testa_v.endswith('-')):
            self.stat['composti_di_soli_suffissi'] += 1
            return None
        if spiega_un_etimo_lontano(testo, pos, self.parti_nella_lingua(a, parti, lingua_voce)):
            self.stat['composti_di_un_etimo_lontano'] += 1
            return []
        nuovi, _, _ = self.archi_affissi(a, parti, k0, lingua_voce, conf)
        gia = {x['etimo'] for x in archi} | {x['etimo'] for alt in alternative for x in alt}
        if not nuovi or {x['etimo'] for x in nuovi} <= gia:
            return None
        return nuovi

    def etimo_alternativo(self, a, lingua_voce, k0, archi, alternative):
        """La voce dell'etimo di un'ipotesi alternativa ({{der|it|la|patiēns}} dopo «Alternatively from»), o None."""
        lingua, termine = codice_lingua(a.get('2')), (a.get('3') or '').strip()
        if not termine:
            termine = re.split(r'\s*[~;`](?!\s*\*)\s*', (a.get('4') or '').strip(), maxsplit=1)[0].strip()
        termine = self.una_ricostruita(lingua, termine, a.get('5') or a.get('t') or a.get('gloss'))     # come nella catena
        if not lingua or not termine or termine == '-' or '/' in termine or re.match(r'^[A-Z][a-z]+:', termine):
            return None
        termine = pulisci_parte(termine)[0]
        if ',' in termine:
            termine = self.una_forma(lingua, termine)
        if not termine or not termine.startswith('*') and (termine.startswith('-') or termine.endswith('-')):
            return None
        mostra = (a.get('4') or a.get('alt') or '').strip() or None
        glossa_t = (a.get('5') or a.get('t') or a.get('gloss') or '').strip() or None
        lingua, termine, omo_t, _ = self.risolvi(lingua, termine, None if mostra and ',' in mostra else mostra, glossa=glossa_t)
        kt = self.lessema(lingua, termine, glossa=glossa_t, omografo=omo_t, ident=(a.get('id') or '').strip() or None)
        if kt == k0 or any(x['etimo'] == kt for x in archi + [y for alt in alternative for y in alt]):
            return None
        self.segna_scelta(k0, kt)
        if (a.get('id') or '').strip() and not termine.startswith('*'):
            self.ident_citato.setdefault((k0, kt), a['id'].strip())
        if glossa_t:
            # la glossa della citazione sceglie poi tra radici e parole omografe (*suH- «pig», suka lettone)
            self.glossa_arco.setdefault((k0, kt), glossa_t[:80])
        return kt

    # ---- chiusura delle catene: le voci delle lingue intermedie ----
    def carica_chiusura(self, lingua, lemmi, forme=None, glosse=None, base=False, varianti=None):
        """Indici di una lingua di chiusura, da caricare prima delle voci principali. Con base=True è la lingua di
        partenza (--forme-base): servono solo i lemmi e le forme, e una forma flessa citata dentro la lingua va al suo
        lemma, conservata come forma citata (quattrocchi < occhio, «occhi»), non resta una voce a sé."""
        voci = VociChiusura(lemmi)
        idx = {'voci': voci, 'lemmi': set(), 'omografi': defaultdict(list), 'forme': {}, 'participi': {}, 'flesse': {},
               'file_glosse': glosse, 'omo_radice': {}, 'omo_verbi': {}, 'varianti': [], 'ricostruite': {}, 'participi_di_lemmi': {},
               'gradi': set(), 'participi_dei_verbi': defaultdict(dict)}
        if varianti and os.path.exists(varianti):
            # le ricostruzioni alternative (filtra.py con VARIANTI): *gʰeh₁bʰ- e *gʰebʰ- sono la stessa radice
            for riga in open(varianti, encoding='utf-8'):
                c = riga.rstrip('\n').split('\t')
                if len(c) >= 2 and c[0] and c[1]:
                    idx['varianti'].append((nome_pagina(lingua, c[0]), nome_pagina(lingua, c[1])))
        forme_omografi = defaultdict(dict)
        pos_omografi = defaultdict(dict)
        if glosse and os.path.exists(glosse):
            # tutti i lemmi, anche senza etimologia: pugnō è un lemma, non il dativo di pugnus
            for riga in open(glosse, encoding='utf-8'):
                c = riga.rstrip('\n').split('\t') + [''] * 12
                pagina = nome_pagina(lingua, c[0])
                idx['lemmi'].add(pagina)
                omo = int(c[1]) if c[1].isdigit() else 1
                if c[5] == '1':
                    # le pagine ricostruite con i loro identificativi (filtra.identificativi_pagina), anche quelle senza un
                    # etimo leggibile, che in lemmi.jsonl non ci sono: *kʷetwóres, «four»
                    s = idx['ricostruite'].setdefault(pagina, {}).get(omo) or Sezione((), (), '', '')
                    idx['ricostruite'][pagina][omo] = Sezione(
                        tuple(dict.fromkeys((*s.etimologia, *filter(None, c[9].split('|'))))),
                        tuple(dict.fromkeys((*s.sensi, *filter(None, c[10].split('|'))))),
                        s.glossa or c[3][:200], s.pos or c[2])
                forme_omografi[pagina].setdefault(omo, set()).update(
                    unicodedata.normalize('NFC', x.lower()) for x in c[4].split(',') if x)
                pos_omografi[pagina].setdefault(omo, set()).add(c[2])
                if c[11]:
                    # i participi e il supino della tavola di un verbo (filtra.forme_nominali)
                    idx['participi_dei_verbi'][pagina].setdefault(omo, set()).update(nome_pagina(lingua, x) for x in c[11].split(','))
        per_pagina = defaultdict(set)
        pagine = {}
        for v in voci.tutte():
            pagina = nome_pagina(lingua, v['w'])
            pagina = pagine.setdefault(pagina, pagina)      # una sola copia del nome per tutte le voci della pagina
            idx['lemmi'].add(pagina)
            etimn = v.get('en')
            omo = int(etimn) if etimn and str(etimn).isdigit() else 1
            voci.segna(pagina, omo, v.get('rec'))
            if omo not in per_pagina[pagina]:
                per_pagina[pagina].add(omo)
                idx['omografi'][pagina].append((omo, {unicodedata.normalize('NFC', (v.get('c') or '').lower())}))
        # omografi: per ogni pagina con più etimologie, le forme che le distinguono (canonica, infinito, genitivo)
        for pagina, per_omo in forme_omografi.items():
            if len(per_omo) > 1:
                idx['omografi'][pagina] = [(o, f) for o, f in sorted(per_omo.items())]
        idx['omografi'] = {p: c for p, c in idx['omografi'].items() if len(c) > 1}
        # le pagine con un solo lemma che non è l'etimologia 1 (l'1 è una forma flessa): il numero che una citazione
        # dichiara si confronta con quelli che la pagina ha (risolvi)
        idx['omo_unico'] = {}
        for pagine_numeri in (per_pagina, forme_omografi):
            for pagina, numeri_p in pagine_numeri.items():
                if pagina not in idx['omografi'] and pagina not in idx['omo_unico'] and 1 not in numeri_p:
                    numeri = set(per_pagina.get(pagina, ())) | set(forme_omografi.get(pagina, ()))
                    if len(numeri) == 1:
                        idx['omo_unico'][pagina] = next(iter(numeri))
        # una pagina con più etimologie di cui una sola è una radice (वा: la congiunzione «o» e la radice «soffiare»): un
        # etimo citato senza altri indizi è la radice, perché sono le radici che si citano come etimi (vāná < वा)
        # delle altre si segna quali etimologie sono un verbo, per chi cerca il verbo di un participio (wit «sanity» e wit «to
        # know», di cui wist è il participio), anche se il solo lemma della pagina non è l'etimologia 1 (åpne)
        for pagina, per_omo in pos_omografi.items():
            radici = [o for o, ps in per_omo.items() if 'root' in ps]
            if len(per_omo) > 1 and len(radici) == 1:
                idx['omo_radice'][pagina] = radici[0]
            verbi = [o for o, ps in sorted(per_omo.items()) if 'verb' in ps]
            if verbi and (len(per_omo) > 1 or verbi != [1]):
                idx['omo_verbi'][pagina] = verbi
            if len(verbi) < 2 and pagina in idx['participi_dei_verbi']:
                del idx['participi_dei_verbi'][pagina]          # un verbo solo: non c'è da scegliere
        if forme and os.path.exists(forme):
            migliori = {}
            for riga in open(forme, encoding='utf-8'):
                f, l, etichette = (riga.rstrip('\n').split('\t') + ['', ''])[:3]
                pf, pl = nome_pagina(lingua, f), nome_pagina(lingua, l)
                if not pf or not pl or pf == pl:
                    continue
                et = set(etichette.split(','))
                if pf in idx['lemmi']:
                    # victus è un lemma, «vitto» (da vīvō), e il participio di vincō: chi lo cita dicendo «participle of
                    # vincō» parla del participio (verbo_del_participio)
                    if 'participle' in et and not base and l not in idx['participi_di_lemmi'].setdefault(pf, []):
                        idx['participi_di_lemmi'][pf].append(l)
                    continue
                # solo le forme di citazione sono la parola stessa (noctem è nox); educere è sia congiuntivo di
                # ēducō sia infinito di ēdūcō: vince la forma di citazione
                if NON_FINITE & et:
                    rango = 3                            # apertus, fortissimus: parole a sé, derivate
                    if not et & FORME_DEL_VERBO:
                        idx['gradi'].add(pf)             # fearr «better» è di maith «good», non del verbo maith «to forgive»
                elif 'infinitive' in et:
                    rango = 0
                elif ('accusative' in et or 'nominative' in et) and 'plural' not in et:
                    rango = 1 if 'accusative' in et else 2
                else:
                    rango = 4                            # illōrum: un'altra forma di ille, non ille
                if pf not in migliori or rango < migliori[pf][0]:
                    migliori[pf] = (rango, l)
            for pf, (rango, l) in migliori.items():
                dove = 'forme' if rango <= 2 or (base and rango == 4) else 'participi' if rango == 3 else 'flesse'
                idx[dove][pf] = l                        # il lemma conserva i macron (ēdūcō)
        # le pagine con un'etimologia da leggere; della lingua di partenza, che si legge a parte, non si sa
        idx['con_etimo'] = None if base else set(per_pagina)
        self.chiusura[lingua] = idx
        self.stat[f'chiusura_{lingua}_voci_disponibili'] = len(voci)

    def risolvi(self, lingua, termine, mostra, verbo=False, forma=None, glossa=None, affisso=False):
        """Lingua, pagina e omografo di un etimo citato; più la forma da conservare come citata. In self.ultima_scelta come
        si è scelto l'omografo: 'numero' (la citazione lo dichiara: boil#Etymology 2), 'forme' (le forme che distinguono
        gli omografi), 'radice' (il solo omografo che è una radice), 'verbo', 'flessione', 'difetto' (il primo). verbo: si
        cerca il verbo di un participio, e tra gli omografi vale il primo che è un verbo (wist < wit «to know», non wit
        «sanity»), a meno che la pagina non sia a sua volta un participio (salientem < saliens). forma: si cerca il lemma di
        questa forma, e vale l'omografo che ce l'ha (omografo_della_forma). glossa e affisso: il senso con cui la parola è
        citata, e se è la base di un affisso (stessa_parola)."""
        lingua = codice_lingua(lingua)
        termine, numero = ancora_etimologia(termine)
        self.ultima_scelta = 'numero' if numero else 'difetto'
        if numero:
            self.stat['omografi_numero_dichiarato'] += 1
        ric = termine.startswith('*')
        if not ric and lingua in VARIETA_ATTESTATE:
            lingua = VARIETA_ATTESTATE[lingua]
        idx = self.chiusura.get(lingua)
        if not idx or ric:
            return lingua, termine, numero or 1, None
        originale = termine
        pagina = nome_pagina(lingua, termine)
        forma_extra = None
        lemma_macron = None
        if pagina not in idx['lemmi'] and pagina in idx['forme']:
            lemma_macron = idx['forme'][pagina]
            pagina = nome_pagina(lingua, lemma_macron)   # noctem → nox: la forma flessa resta come forma citata
            forma_extra = originale
            self.stat[f'forme_ricondotte_al_lemma_{lingua}'] += 1
        elif pagina not in idx['lemmi'] and pagina in idx['participi']:
            self.participi.add((lingua, pagina, 'participi'))
            altro = altro_verbo(self.dopo_citazione, lingua, idx, idx['participi'][pagina]) if self.dopo_citazione else None
            if altro:
                self.verbi_detti[(lingua, pagina)].add(altro)
        elif pagina not in idx['lemmi'] and pagina in idx['flesse']:
            self.participi.add((lingua, pagina, 'flesse'))
        if numero and (forma_extra or pagina not in idx['lemmi'] or numero not in (
                {o for o, _ in idx['omografi'][pagina]} if pagina in idx['omografi'] else {idx['omo_unico'].get(pagina, 1)})):
            # il numero è di un'altra pagina (la forma flessa citata: noctem#Etymology 2 non è nox²), di una pagina che in
            # questa lingua non ha lemmi (un participio: collega_participi() lo cerca come omografo 1), o di un'etimologia
            # che la pagina in questa lingua non ha (l'ancora #Etymology_2 è della pagina intera, anche di un'altra
            # lingua): non dichiara niente, e non fa una voce che non c'è
            numero = None
            self.ultima_scelta = 'difetto'
            self.stat['omografi_numero_non_della_pagina'] += 1
        omo = numero or 1
        cerca_verbo = verbo and not numero and pagina not in idx['participi_di_lemmi']
        verbi = idx['omo_verbi'].get(pagina, ()) if cerca_verbo else ()
        if verbi and omo not in verbi:
            omo = verbi[0]
            self.stat['participi_al_verbo_omografo'] += 1
            self.ultima_scelta = 'verbo'
        if not numero and pagina in idx['omografi']:
            cercate = {unicodedata.normalize('NFC', x.lower().lstrip('*')) for x in (originale, mostra, lemma_macron) if x}
            punti = [(len(forme & cercate), o) for o, forme in idx['omografi'][pagina] if not verbi or o in verbi]
            migliore = max(punti)[0] if punti else 0
            scelti = sorted(o for p_, o in punti if p_ == migliore and p_ > 0)
            if scelti:
                omo = scelti[0]                 # a parità vince l'etimologia principale, la prima                 # mālum «mela», non malum «male»; fundere, non fundāre
                self.stat[f'omografi_distinti_{lingua}'] += 1
                self.ultima_scelta = 'forme'
        if not numero and not verbi and omo == 1 and pagina in idx.get('omo_radice', {}):
            omo = idx['omo_radice'][pagina]
            self.stat[f'omografi_radice_{lingua}'] += 1
            self.ultima_scelta = 'radice'
        if forma and not numero and (suo := self.omografo_della_forma(idx, lingua, pagina, forma, verbi)):
            self.stat['omografi_dalla_flessione' + ('_cambiati' if suo != omo else '')] += 1
            omo, self.ultima_scelta = suo, 'flessione'
        verbo = self.verbo_del_participio(idx, lingua, pagina) if not numero and not forma_extra else None
        if verbo:
            # «from Latin victus, perfect passive participle of vincō»: il testo parla del participio, e il lemma scelto è
            # un'altra parola (victus «vitto», da vīvō). Se una sezione della pagina è quel participio, è quella; altrimenti
            # il participio è una forma del verbo, che resta come forma citata, come noctem per nox. Se la pagina non dice
            # da dove viene il lemma («from French résumé, past participle of résumer», battu, latens), il lemma è il
            # participio diventato nome o aggettivo: resta lui, e il verbo è il suo etimo (lega_participi_muti)
            sezioni = self.sezioni_e_verbo(idx, lingua, pagina, verbo)
            mia = sezioni[omo] if omo in sezioni else '' if '' in sezioni.values() \
                else 'muta' if set(sezioni.values()) == {'muta'} else 'verbo'
            del_participio = [o for o in sorted(sezioni) if sezioni[o] == 'participio']
            if mia in ('', 'muta') and del_participio:
                self.stat['participi_alla_loro_etimologia'] += 1
                self.ultima_scelta = 'participio'
                return lingua, pagina, del_participio[0], None
            if mia == 'participio':
                self.ultima_scelta = 'participio'       # «compressus, the past participle of comprimō», non compressus² «a pressing»
            elif mia == 'muta':
                self.participi_muti.add((lingua, pagina, omo, verbo))
            elif not mia and omo in sezioni and self.stessa_parola(idx, pagina, omo, glossa, affisso):
                self.stat['participi_stessa_parola_del_lemma'] += 1
            elif not mia:
                if omo not in sezioni:
                    # il participio non è un lemma della pagina (domitus: solo domitus² «housebound», da domus): se altre pagine lo
                    # citano, e nessuna catena gli dà un etimo, anche la sua voce viene dal verbo (verbi_dei_participi_muti)
                    self.participi_muti.add((lingua, pagina, omo, verbo))
                self.stat['participi_di_lemmi_al_verbo'] += 1
                self.stat[f'participi_di_lemmi_al_verbo_{lingua}'] += 1
                self.participi_al_verbo.append((self.voce_in_lettura, lingua, originale, verbo))
                seguito, self.dopo_citazione = self.dopo_citazione, ''
                _, pagina, omo, _ = self.risolvi(lingua, verbo, None, verbo=True, forma=originale)
                self.dopo_citazione = seguito
                forma_extra = originale
        return lingua, pagina, omo, forma_extra

    def stessa_parola(self, idx, pagina, omo, glossa, affisso):
        """Il lemma della pagina, a cui la pagina dà un'altra origine, è la stessa parola del participio citato: блаженъ «blissful,
        happy, blessed», «From благъ + -ьнъ», in «блаженъ, passive participle of блажити» (ru:блаженный «blissful»); point in
        «point + -er, from the past participle of poindre» (pointer). Lo è se una parola piena dei suoi sensi sta nella glossa della
        citazione, o tra i sensi della parola che la cita, quando le due sono della stessa parte del discorso o la citata è la base di
        un affisso: victus «lifestyle» e vinto «loser» no, augurātus «the office of augur» e augurate «to make auguries» nemmeno."""
        suoi, parti = self.sensi_del_lemma(idx, pagina, omo)
        if suoi & parole_piene(glossa):
            return True
        l = self.lessemi.get(self.voce_in_lettura)
        if not l or not affisso and self.parte_in_lettura not in parti:
            return False
        return any(suoi & parole_piene(x) for x in (l.get('propria'), *(s[0] for s in (l.get('sensi') or {}).get('s') or () if s)))

    @staticmethod
    def sensi_del_lemma(idx, pagina, omo):
        """Le parole piene dei sensi di un'etimologia di una pagina che è anche un participio, e le sue parti del discorso."""
        suoi, parti = set(), set()
        for i in idx['posti_dei_participi'].get(pagina, ()):
            if idx['voci'].omografi[i] == omo:
                v = idx['voci'].leggi(i)
                parti.add(v.get('p'))
                for x in (*(v.get('g') or ()), *(s[0] for s in (v.get('se') or {}).get('s') or () if s)):
                    suoi |= parole_piene(x)
        return suoi, parti

    @staticmethod
    def omografo_della_forma(idx, lingua, pagina, forma, verbi=()):
        """Il solo omografo di una pagina che ha questa forma, o None: volātum e volāns sono di volō «to fly», non di volō «to
        want», exculptus di exculpō, exculpere (le tavole dei verbi, se ogni verbo della pagina ha la sua); lendis è di lēns,
        lendis, e appellāre di appellō «to address» (canonica, infinito e genitivo della testata)."""
        forma = nome_pagina(lingua, forma)
        if verbi:
            tavole = idx['participi_dei_verbi'].get(pagina, {})
            suoi = [o for o in verbi if forma in tavole[o]] if all(o in tavole for o in verbi) else []
        else:
            suoi = [o for o, forme in idx['omografi'].get(pagina, ()) if forma in {nome_pagina(lingua, x) for x in forme}]
        return suoi[0] if len(suoi) == 1 else None

    def verbo_del_participio(self, idx, lingua, pagina):
        """Il verbo di cui la pagina è il participio, se la pagina è anche un lemma e il testo dopo la citazione lo dice, nella
        stessa frase e prima di un confronto: «from Latin victus, perfect passive participle of vincō». None altrimenti: conta
        che il verbo nominato sia proprio quello di cui Wiktionary dice che la pagina è il participio (īnfectus, «equivalent to
        in- + factus, perfect passive participle of faciō», non è il participio di īnficiō)."""
        verbi = idx.get('participi_di_lemmi', {}).get(pagina)
        if not verbi or not self.dopo_citazione:
            return None
        return participio_di(self.dopo_citazione, verbi, lingua, idx)

    def sezioni_e_verbo(self, idx, lingua, pagina, verbo):
        """Le etimologie di una pagina che sono lemmi, ciascuna con 'participio' se si dichiara il participio di quel verbo,
        'verbo' se lo nomina soltanto (aspectus, il nome, «from aspiciō + -tus»), '' se dice un'altra origine (victus
        «vitto», da vīvō), 'muta' se la pagina non ne dice nessuna (résumé, latens)."""
        if 'posti_dei_participi' not in idx:
            idx['posti_dei_participi'] = posti = {}
            for i, p in enumerate(idx['voci'].pagine):
                if p in idx['participi_di_lemmi'] and not idx['voci'].ricostruite[i]:
                    posti.setdefault(p, []).append(i)
        sezioni = {o: 'muta' for o in ([o for o, _ in idx['omografi'][pagina]] if pagina in idx['omografi']
                                       else [idx['omo_unico'].get(pagina, 1)])}
        cercata = nome_pagina(lingua, verbo)
        for i in idx['posti_dei_participi'].get(pagina, ()):
            testo = senza_albero(idx['voci'].leggi(i).get('t') or '')
            omo = idx['voci'].omografi[i]
            if participio_di(testo, [verbo], lingua, idx):
                sezioni[omo] = 'participio'
            elif sezioni.get(omo) not in ('participio', 'verbo') and testo.strip():
                sezioni[omo] = 'verbo' if any(cercata in (p, nome_pagina(lingua, idx['forme'].get(p) or '')) for p in (
                    nome_pagina(lingua, x) for x in re.findall(r"[^\W\d_][\w'’-]*", testo))) else ''
        return sezioni

    def scegli_glossa(self, l):
        """La glossa di una voce. Prima quella già pubblicata, se è ancora tra le candidate (--glosse-precedenti): una
        lingua nuova non la cambia (*h₁es-, «to be, exist», non «to be»; vacca, «cow»), e le definizioni e le traduzioni
        di Claude restano legate alla glossa da cui sono nate. Poi quella della sua voce di Wiktionary, il primo senso che
        non è una forma flessa (apis, «bee
        (insect of the clade Anthophila)»), non quella delle menzioni nelle catene altrui (t=bee). Poi la più citata."""
        if l.get('glossa_unita'):       # due voci diventate una: la glossa l'ha già scelta unisci_identificativi()
            return l['glossa_unita']
        if not l['glosse']:
            return None
        prima = self.glosse_precedenti.get(l['chiave'])
        definita, con_testo = self.glosse_definite.get(l['chiave'], (None, False))
        if not prima and definita:
            # una riga del registro che ha solo la traduzione della glossa vale se è una glossa della pagina o un suo pezzo: *Hsáns
            # «real, true» prendeva «best» dalla citazione di un derivato (sa:सत्तम), e la traduzione con lei
            pagina = [l.get('propria'), l.get('glossa_forma')] + [s[0] for s in ((l.get('sensi') or {}).get('s') or [])
                                                                   if s and isinstance(s[0], str)]
            if con_testo or not l.get('propria') or definita in pagina \
                    or pezzi_di_glossa(definita) & set().union(*map(pezzi_di_glossa, pagina)):
                prima = definita
            else:
                self.stat['glosse_di_righe_senza_testo_non_tenute'] += 1
        # anche la prima glossa della pagina quando è una forma (audzināt, «second-person plural … of audzināt»), che ora
        # cede al primo senso lessicale: le glosse pubblicate non cambiano
        # tranne, in inglese, un titolo di sottosensi («Of shape:», «Senses relating to…»): non è mai stato una glossa, e
        # ora la voce ha quella del sottosenso (filtra.glossa_senso)
        if prima and l['lingua'] in LINGUE_TITOLI and glossa_di_titolo(prima):
            self.stat['glosse_di_titolo_pubblicate_non_tenute'] += 1
        elif prima and (prima in l['glosse'] or prima == l.get('ident') or prima == l.get('glossa_forma')):
            if not self.glossa_di_un_omografo(l, prima):
                return prima
            self.stat['glosse_di_un_omografo_non_tenute'] += 1
        if l.get('propria') and l['glosse'].get(l['propria']):
            return l['propria']
        glosse = l['glosse']
        if l['ricostruito']:
            # per una forma ricostruita una glossa che è un affisso è il suo discendente, non il suo senso (*-kos «-y»,
            # dalle pagine inglesi): senza un'altra candidata nessuna glossa, e nel database resta quella che c'è
            glosse = Counter({g: n for g, n in glosse.items() if not re.fullmatch(r'-\S+|\S+-', g.strip())})
            if not glosse:
                self.stat['glosse_affisso_scartate'] += 1
                return None
        return glosse.most_common(1)[0][0]

    def glossa_di_un_omografo(self, l, glossa):
        """La glossa non è tra i sensi della pagina di questa voce, ma tra quelli di un suo omografo. foedus, il nome («treaty»),
        aveva «filthy» dalle pagine romanze che citano foedus senza dire quale, ed è il senso dell'aggettivo (foedus²):
        una citazione generica va al primo omografo, e la glossa pubblicata restava anche quando la pagina della voce ne
        dà un'altra. Si confrontano le glosse intere e i loro pezzi tra le virgole, senza le parentesi."""
        if l['ricostruito'] or not l.get('propria'):
            return False
        if self.omografi_attestati is None:
            self.omografi_attestati = defaultdict(list)
            for x in self.lessemi.values():
                if not x['ricostruito'] and x.get('propria'):
                    self.omografi_attestati[(x['lingua'], x['lemma'])].append(x)
        altri = [x for x in self.omografi_attestati[(l['lingua'], l['lemma'])] if x is not l]
        if not altri:
            return False

        def sensi(x):
            return [x['propria']] + [s[0] for s in ((x.get('sensi') or {}).get('s') or []) if s and isinstance(s[0], str)]
        sua, pezzi = netta(glossa), pezzi_di_glossa(glossa)
        miei = [netta(g) for g in sensi(l)]
        if any(g and (g.startswith(sua) or sua.startswith(g)) for g in miei) or pezzi & set().union(*map(pezzi_di_glossa, sensi(l))):
            return False
        return any(sua in map(netta, sensi(x)) or (pezzi and pezzi <= set().union(*map(pezzi_di_glossa, sensi(x)))) for x in altri)

    def nomi_tedeschi(self):
        """In tedesco la maiuscola è dei nomi comuni: una voce con la maiuscola, di una parola, senza voce nel dump e senza
        parte del discorso (Besitzer in Ladenbesitzer) è un nome comune, non un nome proprio; i nomi propri Wiktionary
        li segna come tali (np)."""
        for l in self.lessemi.values():
            if l['lingua'] in MAIUSCOLA_DEI_NOMI and not l['pos'] and not l['ricostruito'] and l['lemma'][:1].isupper() \
                    and ' ' not in l['lemma']:
                l['pos'] = 's.'
                self.stat['nomi_comuni_con_la_maiuscola'] += 1

    def ammessa(self, lingua, v):
        """Una voce entra da sola, senza che una catena la raggiunga, solo se la sua lingua non ha un elenco o se è
        nell'elenco (le forme più frequenti) o, con --esterni, ha l'etimo in un'altra lingua; e, fuori dalle lingue
        intere, mai un nome proprio, una locuzione o una contrazione (*del* = *de* + *el*, *j'y*: non sono lemmi)."""
        elenco = self.elenco.get(lingua)
        if elenco is None and lingua in self.intere and lingua not in self.senza_nomi:
            return True
        if v.get('p') in ('name', 'contraction') or ' ' in v['w'].strip():
            return False
        if elenco is None:
            return True
        # --in-famiglia en=elenco.tsv: anche le voci il cui primo etimo è una voce del pacchetto pubblicato (musicality <
        # musical, abolitionist = abolition + -ist), dall'elenco di stima_derivati.py --scrivi-etimi; non un etimo
        # qualunque, anche entrato nello stesso giro: il 28 novembre 2026 così entravano 292 mila voci invece di 36 mila
        if v['w'] in getattr(self, 'in_famiglia', {}).get(lingua, ()):
            self.stat[f'in_famiglia_{lingua}'] += 1
            return True
        return v['w'].lower() in elenco or (lingua in self.esterni and etimo_esterno(lingua, v))

    def chiudi(self, passi=1):
        """Importa le etimologie delle voci intermedie già presenti nel dizionario. Nelle lingue intere (--intere)
        il primo passaggio prende anche le voci attestate che nessuna catena raggiunge (lēvir, δαήρ): così le
        famiglie delle radici si completano. Le forme ricostruite entrano solo se una catena le cita."""
        fatte = self.chiuse                 # le voci già lette, anche tra una chiamata e l'altra
        for passo in range(passi):
            nuove = 0
            self.verbi_dei_participi_muti()     # entrano prima di questo passo, e la loro pagina si legge
            for lingua, idx in self.chiusura.items():
                intera = passo == 0 and (lingua in self.intere or lingua in self.con_etimologia)
                risale = passo == 0 and lingua in self.risalita and not intera
                voci = idx['voci']
                for i in range(len(voci)):
                    if (lingua, i) in fatte:
                        continue
                    pagina, omo, rec = voci.pagine[i], voci.omografi[i], voci.ricostruite[i]
                    v = None
                    if rec:
                        candidati = [(c, '*' + pagina) for c in ((lingua + '-vul', lingua) if lingua == 'la' else (lingua,))]
                    else:
                        candidati = [(lingua, pagina)]
                    for lc, termine in candidati:
                        kb, ident = chiave(lc, termine, omo), None
                        raggiunta = kb in self.lessemi
                        if rec and not raggiunta and not termine.endswith('-'):
                            raggiunta, ident = self.citata_con_identificativo(chiave(lc, termine), omo)
                        if not raggiunta and not ((intera or risale) and not rec):
                            continue
                        v = v or voci.leggi(i)
                        if raggiunta or (intera and self.ammessa(lingua, v)) or (risale and self.etimo_presente(v)):
                            fatte.add((lingua, i))
                            self.voce(v, lingua_voce=lc, parola=termine, ident=ident)
                            nuove += 1
                            if not raggiunta:
                                self.stat[f'{"risaliti" if risale else "intere"}_{lingua}'] += 1
                            break
            self.stat[f'chiusura_passo_{passo + 1}'] += nuove
            if not nuove:
                break


    def etimo_presente(self, v):
        """Le lingue antiche del confronto (--risali: ittita, armeno antico, avestico…) entrano solo con le parole che
        stanno in una famiglia: un lemma la cui pagina non è raggiunta da nessuna catena entra se uno dei suoi etimi (o la
        radice che dichiara) è già una voce del dizionario. Mai un nome proprio o una locuzione; i confronti («cognate»)
        non contano."""
        if v.get('p') == 'name' or ' ' in v['w'].strip():
            return False
        for t in v.get('tpl') or []:
            n, a = t.get('n'), t.get('a') or {}
            if n in CATENA:
                lingua, termini = a.get('2'), [a.get('3')]
            elif n == 'root':
                lingua, termini = a.get('2'), [a.get(str(i)) for i in range(3, 6)]
            else:
                continue
            for x in termini:
                x = pulisci_parte(x)[0] if x else ''
                if lingua and x and x != '-':
                    k = self.chiave_di(lingua, x)
                    if k in self.lessemi or k in self.con_ident:
                        return True
        return False

    def togli_non_validi(self):
        """Le voci che non sono parole (lemma_valido) escono, con gli archi che le toccano; un'ipotesi che resta senza
        archi esce anch'essa: meglio nessuna etimologia che una catena attraverso un frammento di testo."""
        via = {k for k, l in self.lessemi.items() if not lemma_valido(l['lingua'], l['lemma'], l['ricostruito'])
               or NUMERALI_EGEI.match(l['lemma'] or '') or senza_lettere(l['lemma'])
               or (l['glosse'] and all(SEGNO_DI_SCRITTURA.match(g) for g in l['glosse']))}
        self.togli(via, 'ipotesi_tolte_non_valide')
        self.stat['voci_non_valide'] = len(via)

    def togli(self, via, conto):
        """Toglie le voci in via, gli archi che le toccano e le ipotesi rimaste senza archi."""
        for k in via:
            del self.lessemi[k]
        prima = Counter(r['ipotesi'] for r in self.relazioni)
        self.relazioni = [r for r in self.relazioni if r['etimo'] not in via and r['esito'] not in via]
        dopo = Counter(r['ipotesi'] for r in self.relazioni)
        tolte = {h['chiave'] for h in self.ipotesi.values()
                 if h['esito'] in via or (prima[h['chiave']] and not dopo[h['chiave']])}
        self.ipotesi = {k: h for k, h in self.ipotesi.items() if h['chiave'] not in tolte}
        self.relazioni = [r for r in self.relazioni if r['ipotesi'] not in tolte]
        self.radici = {x for x in self.radici if x[0] not in via and x[1] not in via}
        self.doppioni = {x for x in self.doppioni if x[0] not in via and x[1] not in via}
        self.attestazioni = {k: v for k, v in self.attestazioni.items() if k not in via}
        self.stat[conto] += len(tolte)

    def aggiungi_lemmi_interi(self):
        """Nelle lingue intere entrano anche i lemmi senza etimologia, con glossa e parte del discorso: la lingua è
        completa, non solo le sue famiglie. Le forme ricostruite (sesta colonna di glosse.tsv) restano fuori."""
        for lingua in sorted(self.intere):
            percorso = (self.chiusura.get(lingua) or {}).get('file_glosse')
            if percorso and os.path.exists(percorso):
                self.lemmi_da_glosse(lingua, percorso)

    def aggiungi_lemmi_comuni(self, lingua, percorso):
        """Nella lingua principale (--comuni it=frequenze_it.tsv.gz) entrano anche i lemmi senza etimologia del lessico
        comune: referto non ha un'etimologia su Wiktionary, ma è una parola dell'italiano, e l'analisi di un testo deve
        riconoscerla. Solo parole del lessico di frequenza, minuscole, di una parola sola."""
        elenco = self.comuni.get(lingua)
        if elenco and percorso and os.path.exists(percorso):
            prima = len(self.lessemi)
            self.lemmi_da_glosse(lingua, percorso, lambda p: p.lower() in elenco and not p[:1].isupper() and ' ' not in p)
            self.stat['lemmi comuni senza etimologia'] += len(self.lessemi) - prima

    def aggiungi_derivati(self, lingua, elenco):
        """I derivati trasparenti senza etimologia (--derivati en=derivati.tsv, da stima_derivati.py --scrivi): aeration,
        derivato di aerate, che il dizionario ha. Entrano come i lemmi del lessico comune; l'etimologia è l'analisi della
        forma (righe «analisi» negli etimi dei dizionari, importa.sh), con certezza 2."""
        percorso = (self.chiusura.get(lingua) or {}).get('file_glosse')
        if elenco and percorso and os.path.exists(percorso):
            prima = len(self.lessemi)
            self.lemmi_da_glosse(lingua, percorso, lambda p: p in elenco)
            self.stat[f'derivati_{lingua}'] += len(self.lessemi) - prima

    def lemmi_da_glosse(self, lingua, percorso, ammesso=None):
        for riga in open(percorso, encoding='utf-8'):
            c = riga.rstrip('\n').split('\t') + ['', '', '', '', '', '', '', '']
            parola, etimn, pos, glossa, ricostruita = c[0], c[1], c[2], c[3], c[5]
            if not parola or ricostruita == '1' or parola.startswith('*') or (ammesso and not ammesso(parola)):
                continue
            if lingua in self.senza_nomi and (pos in ('name', 'phrase', 'proverb', 'contraction') or ' ' in parola.strip()):
                continue
            omo = int(etimn) if etimn.isdigit() else 1
            pagina = nome_pagina(lingua, parola)
            if chiave(lingua, pagina, omo) in self.lessemi:
                if c[7] and self.lessemi[chiave(lingua, pagina, omo)].get('sensi'):
                    self.aggiungi_sensi(chiave(lingua, pagina, omo), pos, c[7])    # un'altra sezione della stessa etimologia
                continue
            kl = self.lessema(lingua, pagina, glossa=glossa[:200] if glossa else None,
                              pos=POS.get(pos) or ('s.' if pos == 'noun' else None), omografo=omo)
            if glossa:
                self.lessemi[kl].setdefault('propria', glossa[:200])
            if c[8]:
                self.lessemi[kl].setdefault('glossa_forma', c[8][:200])
            if c[6] and not self.lessemi[kl].get('pronuncia'):
                self.lessemi[kl]['pronuncia'] = json.loads(c[6])
            if c[7] and not self.lessemi[kl].get('sensi'):
                self.stat[f'lemmi_interi_{lingua}'] += 1
            if c[7]:
                self.aggiungi_sensi(kl, pos, c[7])

    def collega_participi(self):
        """Le forme citate come etimi si legano al loro lemma: il participio (aperto < apertus < aperiō) per
        derivazione, le altre forme flesse (loro < illōrum < ille) con un legame indeterminato. Il lemma può essere a sua
        volta una forma (destillatum < destillatus < destillō): si continua finché ne arrivano di nuove."""
        viste = set()
        while nuove := sorted(self.participi - viste):
            viste.update(nuove)
            chiavi = {chiave(lingua, pagina) for lingua, pagina, _ in nuove}
            sotto = {(r['etimo'], r['esito']) for r in self.relazioni if r['etimo'] in chiavi}
            for lingua, pagina, dove in nuove:
                k = chiave(lingua, pagina)
                if k not in self.lessemi or k in self.ipotesi:
                    continue
                idx = self.chiusura[lingua]
                detti = self.verbi_detti.get((lingua, pagina), ()) if dove == 'participi' else ()
                if detti:
                    # le forme danno ἀνιών ad ἀνέρχομαι, e chi lo cita (anion) lo dice di ἄνειμι «to go up», da εἶμι: due radici diverse
                    if k not in self.participi_non_legati:
                        self.stat['participi_di_un_altro_verbo'] += 1
                        print(f"  participio di un altro verbo: {k}, {idx[dove][pagina]} per le forme, {', '.join(sorted(detti))} per chi "
                              'lo cita', file=sys.stderr)
                    self.participi_non_legati.add(k)
                    continue
                if dove == 'participi' and pagina in idx['gradi'] and altro_tema(pagina, nome_pagina(lingua, idx[dove][pagina])):
                    # besser non viene da gut, né minst da weinig: se l'albero dei discendenti dichiara il loro genitore (*batizô,
                    # *minnistaz), l'arco lo dà lui (collega_discendenti)
                    self.stat['gradi_di_un_altro_tema'] += k not in self.participi_non_legati
                    self.participi_non_legati.add(k)
                    continue
                _, pv, omo_v, _ = self.risolvi(lingua, idx[dove][pagina], None, forma=pagina,
                                               verbo=dove == 'participi' and pagina not in idx['gradi'])
                if (k, chiave(lingua, pv, omo_v)) in sotto:
                    self.stat['forme_di_un_loro_derivato'] += 1     # blind² «window shutter» < blinden: non anche il contrario
                    continue
                kv = self.lessema(lingua, pv, omografo=omo_v)
                if kv == k:
                    continue
                # una forma flessa è del suo lemma, e il senso con cui la citano non la sposta su un omografo (mīlia «miles» è
                # di mīlle «thousand», non di mīlle² «a mile»)
                self.segna_scelta(k, kv, 'flessione' if dove == 'flesse' else None)
                kh = k + '#wikt'
                self.ipotesi[k] = {'chiave': kh, 'esito': k, 'etichetta': 'Wiktionary', 'stato': 'accolta', 'confidenza': 3,
                                   'origine': 'etimo', 'nota': None}
                self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': kv, 'esito': k,
                                       'tipo': 'derivazione' if dove == 'participi' else 'generico',
                                       'ordine': 1, 'affisso': None, 'conf': 3, 'forma': None})
                self.stat[f'{dove}_collegati_al_lemma_{lingua}'] += 1

    def verbi_dei_participi_muti(self):
        """I verbi dei participi_muti che il dizionario non ha ancora entrano; se alla fine non legano niente, escono
        (togli_seminati_orfani). Rende le coppie (lemma, verbo). Se il participio non è un lemma della pagina, la sua voce è fatta di
        citazioni senza numero, che possono parlare del lemma (lectus «bed», e lectus, participio di legō): viene dal verbo solo se la
        citano con un senso, e mai con quello del lemma (domitus «tamed», non domitus² «kept at home»)."""
        coppie = []
        for lingua, pagina, omo, verbo in sorted(self.participi_muti):
            k = chiave(lingua, pagina, omo)
            if k not in self.lessemi:
                continue
            idx = self.chiusura[lingua]
            solo = idx['omo_unico'].get(pagina, omo)
            if solo != omo:
                citata, suoi = [parole_piene(g) for g in self.lessemi[k]['glosse']], self.sensi_del_lemma(idx, pagina, solo)[0]
                if not any(citata) or any(g & suoi for g in citata):
                    continue
            _, pv, omo_v, _ = self.risolvi(lingua, verbo, None, verbo=True, forma=pagina)
            nuovo = chiave(lingua, pv, omo_v) not in self.lessemi
            kv = self.lessema(lingua, pv, omografo=omo_v)
            if nuovo:
                self.seminati.add(kv)
            if kv != k:
                coppie.append((k, kv))
        return coppie

    def lega_participi_muti(self):
        """Un lemma che la sua pagina non spiega e che una citazione dice participio di un verbo viene da quel verbo
        («French battu, past participle of battre»), se nessun'altra catena gli dà un etimo: è un voto come quelli delle
        forme intermedie, con gli stessi controlli (risolvi_intermedi)."""
        coppie = [(k, kv) for k, kv in self.verbi_dei_participi_muti()
                  if k not in self.ipotesi and not self.intermedi.get(k) and not self.intermedi_composti.get(k)]
        for k, kv in coppie:
            self.intermedi[k][(kv, 'derivazione', 3, None)] += 1
        self.stat['participi_muti_dal_verbo'] = len(coppie)

    def racconta_participi(self):
        """Nel registro gli archi passati dal lemma al verbo (verbo_del_participio), tutti: si leggono prima di pubblicare."""
        archi = sorted(set((lingua, voce or '', participio, verbo) for voce, lingua, participio, verbo in self.participi_al_verbo))
        per_lingua = Counter(a[0] for a in archi)
        print(f"  participi di pagine che sono anche un altro lemma: {len(archi)} citazioni al verbo ("
              + ', '.join(f'{l} {n}' for l, n in per_lingua.most_common(12)) + f"), {self.stat['participi_alla_loro_etimologia']} "
              f"alla sezione che si dichiara quel participio; {len(self.participi_muti)} lemmi che la loro pagina non spiega, "
              f"{self.stat['participi_muti_dal_verbo']} senza un altro etimo, dal verbo", file=sys.stderr)
        for lingua, voce, participio, verbo in archi[:2000]:
            print(f'    participio al verbo: {voce} < {lingua}:{participio} → {verbo}', file=sys.stderr)

    def parti_affissi(self, n, a):
        a = dict(a)
        for k in [k for k in a if k.isdigit() and int(k) >= 2]:
            # {{af|el||-ο-|-ληψία|alt1=δειγματ-|pos1=stem of δείγμα}} (δειγματοληψία): la parte è il tema di una parola,
            # che la nota nomina; anche nei modificatori in linea: «πᾰντο-<ng:combining form of πᾶς>» (παντοκράτωρ),
            # «<alt:βολ-><ng:stem of βάλλω>» (ἰχθυβόλος), «<alt:boit-><pos:root of boiteux>» (boiter), «کرد<pos:past stem
            # of کردن>» (کارکرد: non کرد «nomade»). L'etimo è la parola, e la voce sta nella sua famiglia
            mods = modificatori(a[k] or '')
            i = int(k) - 1
            for desc in (mods.get('pos'), mods.get('ng'), a.get(f'pos{i}'), a.get(f'ng{i}')):
                # il nome intero, anche di più parole, dal corsivo della menzione: «present stem of <i …>وا کردن</i>»
                # (واکنش: prima restava «وا», l'interiezione)
                m = re.search(r'\b(?:stem|root|combining\s+form)\s+of\s+<i\b[^>]*>([^<]+)</i>', desc or '') or \
                    re.search(r'\b(?:stem|root|combining\s+form)\s+of\s+([^\s,;()]+)', re.sub(r'<[^<>]*>', '', desc or ''))
                if m and m.group(1).lower() not in ('the', 'a', 'an') and not e_affisso(m.group(1)):
                    # la lingua della parte resta: «pt:Camões<alt:Camon-><pos:stem of Camões>» (Camonian) è portoghese
                    pref = re.match(r'^[a-z]{2,3}(?:-[a-z]{2,4})*:', a[k] or '')
                    lingua_p = pref.group(0)[:-1] if pref else codice_lingua(a.get('1'))
                    idx_p = self.chiusura.get(lingua_p) or {}
                    tema = nome_pagina(lingua_p, pulisci_parte(a[k] or '')[0]) if lingua_p else ''
                    if tema and not e_affisso(tema) and tema in idx_p.get('lemmi', ()) and tema not in idx_p.get('omografi', {}):
                        # il tema ha una sua pagina, senza omografi: resta l'elemento, e la sua pagina lo lega alla parola
                        # che nomina (ناوشکن = ناو + شکن, e شکن < شکستن); کرد «nomade» ha omografi e passa a کردن
                        self.stat['temi_con_una_loro_pagina'] += 1
                        break
                    if ' ' in m.group(1).strip():
                        self.stat['temi_di_una_locuzione'] += 1
                    a[k] = (pref.group(0) if pref else '') + m.group(1).strip()
                    self.stat['parti_dal_tema_di_una_parola'] += 1
                    break
        num = sorted((int(k), v) for k, v in a.items() if k.isdigit() and int(k) >= 2 and v)
        parti = [pulisci_parte(v) for _, v in num]
        lingue_parti = {int(k[4:]): v for k, v in a.items() if k.startswith('lang') and k[4:].isdigit()}
        parti = [(p, l or lingue_parti.get(i + 1)) for i, (p, l) in enumerate(parti)]
        if n == 'prefix' and parti:
            parti = [(parti[0][0].rstrip('-') + '-', None)] + parti[1:]
        elif n == 'suffix' and parti and num[0][0] >= 3:
            # {{suffix|grc||τής}} (κριτής): la base manca, l'argomento che c'è è il suffisso e non una parola
            parti = parti[:-1] + [('-' + parti[-1][0].lstrip('-'), None)]
        elif n == 'suffix' and len(parti) >= 2:
            parti = parti[:-1] + [('-' + parti[-1][0].lstrip('-'), None)]
        elif n == 'confix' and len(parti) >= 2:
            parti = [(parti[0][0].rstrip('-') + '-', None)] + parti[1:-1] + [('-' + parti[-1][0].lstrip('-'), None)]
        return [(p, l) for p, l in parti if p]

    # ---- etimi intermedi: vince la spiegazione più frequente ----
    def arco_impossibile(self, etimo, esito):
        """Il motivo per cui un arco etimo → esito non può stare, o None. Una radice ricostruita è la cima della sua
        famiglia: non ha etimi automatici (*steh₂- < *stnéh₂ti mette la radice sotto un suo derivato). Una parola non
        deriva da una lingua che discende dalla sua (*bʰoln- < longobardo *palla). Un affisso non è una base."""
        le, lx = self.lessemi.get(etimo), self.lessemi.get(esito)
        if not le or not lx:
            return None
        if forma_ricostruita(lx) == 'radice':
            return 'radice_con_un_etimo'
        if forma_ricostruita(lx) == 'tema' and (forma_ricostruita(le) != 'radice' or base_lingua(le['lingua']) != base_lingua(lx['lingua'])):
            return 'tema_da_una_non_radice'      # *meh₂-tu- viene da *meh₂-, non da una parola o da un altro tema
        if discende_da(le['lingua'], lx['lingua']):
            return 'etimo_in_una_lingua_figlia'
        # un suffisso o un prefisso scritto senza trattino non è una base: forty < y, mellite < ite, urbane < ane.
        # Lo è una «parola» che non è un lemma della sua lingua mentre -y, -ite, -ane lo sono
        idx = self.chiusura.get(le['lingua'])
        if idx and not le['ricostruito'] and le['lemma'] not in idx['lemmi'] \
                and ('-' + le['lemma'] in idx['lemmi'] or le['lemma'] + '-' in idx['lemmi']):
            return 'affisso_come_base'
        return None

    def eredita_impossibile(self, etimo, esito, tipo):
        """Un'eredità da una lingua che non è un'antenata della lingua della parola, ma discende da una sua antenata
        (una cugina): *ferhwō «inherited from Latin firmus» (en:farm). Con una genealogia che non si conosce, non si dice."""
        if tipo != 'eredita':
            return False
        le, lx = self.lessemi.get(etimo), self.lessemi.get(esito)
        if not le or not lx:
            return False
        a, b = base_lingua(le['lingua']), base_lingua(lx['lingua'])
        if a == b or discende_da(b, a):
            return False
        antenati, x = [], antenato_lingua(b)
        while x and x not in antenati:
            antenati.append(x)
            x = antenato_lingua(x)
        return any(discende_da(a, x) for x in antenati)

    def sezioni_ricostruite(self, k):
        """Le etimologie della pagina di una voce ricostruita, dall'elenco delle pagine della sua lingua (numero → Sezione);
        vuoto se la pagina non c'è o se la sua lingua non è di chiusura. Il latino volgare sta tra le pagine latine."""
        l = self.lessemi[k]
        for lingua in dict.fromkeys((l['lingua'], base_lingua(l['lingua']))):
            sezioni = (self.chiusura.get(lingua) or {}).get('ricostruite', {}).get(nome_pagina(lingua, l['lemma']))
            if sezioni:
                return sezioni
        return {}

    def etimologia_dell_identificativo(self, k):
        """Il numero dell'etimologia a cui la pagina dà l'identificativo di questa voce (*habjaną@lift: 2), o None se la
        pagina non si conosce, se non lo dichiara o se lo danno più etimologie senza la prima."""
        sezioni, ident = self.sezioni_ricostruite(k), self.lessemi[k]['ident']
        for campo in ('etimologia', 'sensi'):
            numeri = [n for n, s in sorted(sezioni.items()) if ident in getattr(s, campo)]
            if numeri:
                return numeri[0] if len(numeri) == 1 or numeri[0] == 1 else None
        return None

    def citata_con_identificativo(self, base, omo):
        """Se questa etimologia della pagina di una parola ricostruita si legge perché la parola è citata con un
        identificativo, e l'identificativo della voce che prende la sezione. *oktō citato solo come *oktō@eight fa leggere
        la prima etimologia, a meno che la pagina non dia l'identificativo a un'altra; *bukъ@beech fa leggere la seconda,
        che è sua: la prima è «echo»."""
        if omo > 1 and f'{base}:{omo}' in self.con_ident:
            return True, None
        for k in sorted(self.con_ident.get(base, ())):
            if k in self.lessemi:
                n = self.etimologia_dell_identificativo(k)
                if omo == (n or 1):
                    return True, None if omo == 1 else self.lessemi[k]['ident']
        return False, None

    def etimi_in_conflitto(self, a, b):
        """Gli etimi che le catene danno a due voci con la stessa forma non si somigliano: *Hištás < *h₁iǵ-tó-s «sacrificato»
        e *Hištás@desired < *h₂is-tós «desiderato». Se una delle due non ne ha, non si sa, e non è un conflitto."""
        etimi = [{c[0] for c in self.intermedi.get(k, ())} | {x[0] for parti in self.intermedi_composti.get(k, ()) for x in parti}
                 for k in (a, b)]
        return all(etimi) and not any(etimi_simili(x, y) for x in etimi[0] for y in etimi[1])

    def voce_dell_identificativo(self, base, k, unica):
        """La voce a cui appartiene *X@id, o None se è una parola a sé, e la regola che lo dice. Decide la pagina, quando la
        si conosce: l'identificativo è della sua prima etimologia, di un'altra, o di nessuna. unica: è il solo identificativo
        con cui la parola è citata."""
        l, sezioni = self.lessemi[k], self.sezioni_ricostruite(k)
        ident, propria = l['ident'], l['omografo']      # 1, o il numero di una citazione con l'ancora (*X#Etymology 2)
        if propria not in sezioni and len(sezioni) == 1:
            propria = next(iter(sezioni))               # il solo lemma della pagina non è l'etimologia 1, che è una forma
        n = self.etimologia_dell_identificativo(k)
        if n and n != propria:
            return chiave(l['lingua'], '*' + l['lemma'], n), 'di_un_altra_etimologia'
        if base in self.lette and (ident == self.id_proprio.get(base) or (unica and not sezioni)):
            return base, 'della_pagina_letta'
        s = sezioni.get(propria)
        if not unica:
            # più identificativi: la pagina decide se ha una sola etimologia, che si dà l'identificativo (*kwād@bad e @dung,
            # l'aggettivo e il nome) o ne ha il senso (*leuhtaz@brightness, «light, bright»; non *vьsь@all, «village»)
            if s and len(sezioni) == 1 and len(s.etimologia) <= 1 and (n or legate(parole(ident), parole(s.glossa))):
                return base, 'dell_unica_etimologia'
            # o se la voce senza identificativo è la sua prima etimologia, letta con la sua glossa, e l'identificativo è suo
            # (*wihtiz@thing, «essence, being», e *wihtiz@weight è la seconda; non *kosъ@noun: la voce senza identificativo non
            # ha una glossa, e sotto ci sono parole delle due etimologie)
            if s and n and len(s.etimologia) <= 1 and base in self.lette and self.lessemi.get(base, {}).get('propria'):
                return base, 'della_prima_etimologia'
            return None, 'uno_di_piu'
        if not sezioni:
            return (None, 'senza_pagina_etimi_diversi') if self.etimi_in_conflitto(base, k) else (base, 'senza_pagina')
        if s and len(s.etimologia) > 1:
            return None, 'etimologia_con_piu_identificativi'
        if n:
            return base, 'dichiarato_dalla_pagina'
        return (base, 'pagina_con_una_sola_etimologia') if len(sezioni) == 1 else (None, 'non_dichiarato')

    def unisci_identificativi(self):
        """*kʷetwóres e *kʷetwóres@four sono la stessa parola: la citano senza identificativo le pagine sanscrite, con
        id=four quelle greche e germaniche. Le due voci si uniscono se la pagina di Wiktionary dà l'identificativo alla sua
        prima etimologia, anche quando la pagina non ha un etimo da leggere; se la pagina ha una sola etimologia; o, senza
        una pagina, se gli etimi delle due voci non sono in conflitto; sempre se l'identificativo è uno solo, o se la pagina
        ha una sola etimologia, che lo dichiara o ne ha il senso. Un identificativo di un'altra etimologia è un omografo
        (*habjaną@lift, *bukъ@beech) e resta distinto, con la sua sezione (chiudi()). Le radici omografe (*(s)ker-@cut,
        @turn) restano distinte. La misura, a ogni giro, la fa controlla_identificativi.py sulle coppie lette a mano (24
        dicembre 2026: su 301, 229 unite, 227 la stessa parola e 2 dubbie, e 72 distinte, tutte omografi)."""
        mappa = {}
        for base, varianti in self.con_ident.items():
            varianti = sorted(k for k in varianti if k in self.lessemi)
            if not varianti or self.lessemi[varianti[0]]['lemma'].endswith('-'):
                continue
            for k in varianti:
                dove, regola = self.voce_dell_identificativo(base, k, len(varianti) == 1)
                if dove not in self.lessemi:
                    dove = None                         # citata solo con l'identificativo: è già una voce sola
                if dove or base in self.lessemi:
                    self.identificativi.append((k, dove, regola))
                    self.stat[f'identificativi_{regola}'] += 1
                if dove:
                    mappa[k] = dove
        self.identificativi_decisi = True
        self.uniti = mappa
        self.stat['identificativi_uniti'] = len(mappa)
        if not mappa:
            return
        m = lambda k: mappa.get(k, k)
        # le ipotesi di una voce con identificativo che ha la sua sezione passano all'altra, se non ne ha di sue
        con_ipotesi = {h['esito'] for h in self.ipotesi.values()}
        ipotesi, via, nuovo_nome = {}, set(), {}
        for kh, h in self.ipotesi.items():
            dove = mappa.get(h['esito'])
            if dove and dove in con_ipotesi:
                via.add(h['chiave'])
                continue
            if dove:
                k, chiave_h = h['esito'], h['chiave']
                h['esito'], h['chiave'] = dove, dove + chiave_h[len(k):]
                nuovo_nome[chiave_h] = h['chiave']
                kh = dove + kh[len(k):]
            ipotesi[kh] = h
        self.ipotesi = ipotesi
        relazioni = []
        for r in self.relazioni:
            r['etimo'], r['esito'] = m(r['etimo']), m(r['esito'])
            if r['etimo'] == r['esito'] or r['ipotesi'] in via:
                continue
            if r['ipotesi'] in nuovo_nome:
                r['chiave'] = nuovo_nome[r['ipotesi']] + r['chiave'][len(r['ipotesi']):]
                r['ipotesi'] = nuovo_nome[r['ipotesi']]
            relazioni.append(r)
        self.relazioni = relazioni
        for k, dove in mappa.items():
            l, u = self.lessemi[k], self.lessemi[dove]
            u['glosse'].update(l['glosse'])
            for g, citanti in l.get('citanti', {}).items():
                u.setdefault('citanti', {}).setdefault(g, []).extend(citanti)
            for c in ('translit', 'pos', 'pronuncia', 'sensi', 'propria'):
                if l.get(c) and not u.get(c):
                    u[c] = l[c]
            if dove not in self.lette:
                self.glossa_della_voce_unita(k, dove)
            del self.lessemi[k]
            if k in self.attestazioni and dove not in self.attestazioni:
                self.attestazioni[dove] = self.attestazioni.pop(k)
            if k in self.prima_teoria:
                self.prima_teoria.setdefault(dove, self.prima_teoria.pop(k))
            citata = k.split('@', 1)[0]
            self.con_ident[citata].discard(k)
            if not self.con_ident[citata]:
                del self.con_ident[citata]
        nuovi = defaultdict(Counter)
        for esito, conta in self.intermedi.items():
            for (etimo, tipo, conf, forma), n in conta.items():
                if m(etimo) != m(esito):
                    nuovi[m(esito)][(m(etimo), tipo, conf, forma)] += n
        self.intermedi = nuovi
        nuovi = defaultdict(Counter)
        for esito, conta in self.intermedi_composti.items():
            for parti, n in conta.items():
                nuovi[m(esito)][tuple((m(x[0]), *x[1:]) for x in parti)] += n
        self.intermedi_composti = nuovi
        for nome in ('proposte_anelli', 'voti_da_affissi', 'voti_inversi', 'radici', 'doppioni'):
            setattr(self, nome, {(m(a), m(b)) for a, b in getattr(self, nome)})
        for nome in ('formazioni_ambigue', 'proposte_alla_pari', 'ipotesi_alla_pari', 'parti_dei_composti', 'lette', 'seminati'):
            setattr(self, nome, {m(k) for k in getattr(self, nome)})
        for nome in ('glossa_arco', 'scelta_omografo', 'ident_citato'):
            setattr(self, nome, {(m(a), m(b)): x for (a, b), x in getattr(self, nome).items()})

    def glossa_della_voce_unita(self, k, dove):
        """La glossa di due voci diventate una (k con l'identificativo, dove senza). Il nodo generico non ne aveva, e la voce
        con l'identificativo aveva spesso solo quello («four»). Per primo ciò a cui sono legate le definizioni: la glossa da
        cui è nato il testo di quella della voce che resta (*bʰeh₂ǵos «beech tree», che per la pagina è «oak»), o senza un
        testo se ha una parola in comune con la pagina, poi quella della voce con l'identificativo, che la pagina dichiara.
        Poi le glosse pubblicate, con la stessa regola, e quella della pagina: *moysós «sheepskin», citato così da una
        pagina sola, è «ram». L'identificativo per ultimo."""
        l, ident = self.lessemi[dove], self.lessemi[k]['ident']
        sezione = self.sezioni_ricostruite(dove).get(l['omografo'])
        if sezione and sezione.glossa:
            l.setdefault('propria', sezione.glossa)
            l['glosse'][sezione.glossa] += 1
        if sezione and sezione.pos and l['pos'] in (None, 'rad.'):
            l['pos'] = POS.get(sezione.pos) or ('s.' if sezione.pos == 'noun' else None)
        pagina = l.get('propria')
        nata, con_testo = self.glosse_definite.get(dove, (None, False))
        if nata and not con_testo and pagina and nata != pagina and not parole(nata) & parole(pagina):
            nata = None                 # *moysós «sheepskin» → «montone»: non basta che «sheep» stia dentro «sheepskin»
        pubblicata = self.glosse_precedenti.get(k)
        for g, sicura in ((nata, con_testo), (self.glosse_definite.get(k, (None,))[0], True), (self.glosse_precedenti.get(dove), False),
                          (pubblicata if pubblicata != ident else None, True)):
            if g and (sicura or not pagina or g == pagina or legate(parole(g), parole(pagina))):
                l['glossa_unita'] = g
                return
        if not l['glosse']:
            l['glosse'][ident] += 1

    def campi_di_senso(self):
        """I campi di senso del registro (campi_radici), anche per le voci che questo giro ha unito a un'altra."""
        if getattr(self, 'campi', None) is None:
            self.campi = campi_radici()
            for k, dove in self.uniti.items():
                if k in self.campi:
                    self.campi.setdefault(dove, self.campi[k])
        return self.campi

    def ha_pagina(self, k, accento=True):
        """La voce ha una sua pagina nel dump della sua lingua di chiusura, anche senza etimologia (elenco delle pagine).
        Con accento=False basta una pagina che differisce per l'accento di parola (*h₁en e la pagina *h₁én)."""
        l = self.lessemi.get(k) or {}
        idx = self.chiusura.get(l.get('lingua'))
        if not idx:
            return False
        pagina = nome_pagina(l['lingua'], l['lemma'])
        if accento or pagina in idx['lemmi']:
            return pagina in idx['lemmi']
        if 'senza_accento' not in idx:
            idx['senza_accento'] = {senza_accento(x) for x in idx['lemmi']}
        return senza_accento(pagina) in idx['senza_accento']

    def risolvi_intermedi(self):
        # gli etimi che ogni voce ha già, letti una volta: cercarli in tutti i passaggi per ogni forma intermedia era
        # quadratico (21 dicembre 2026: il passo non finiva in un'ora e mezza)
        etimi_di, etimi_pagina = defaultdict(set), defaultdict(set)
        for r in self.relazioni:
            etimi_di[r['esito']].add(r['etimo'])
            if r['ipotesi'] == r['esito'] + '#wikt':
                etimi_pagina[r['esito']].add(r['etimo'])
        dai_voti = set()                # (esito, etimo) aggiunti a etimi_pagina dai voti, non dalle pagine
        dichiaranti = {p for p, _ in self.radici}     # le voci la cui pagina dichiara una radice
        for esito, conta in self.intermedi.items():
            if esito in self.ipotesi:     # la voce ha già una sua etimologia
                # le ipotesi «or …» che un'altra pagina fa su questa forma (bunion: «ME bony, … or more likely from Lombard
                # bugnon»; clayey: «ME cleyy, either: … or * from Old English clǣig») restano alternative accanto
                # all'etimologia della sua pagina, con certezza al massimo 2
                if not any((esito, c[0]) in self.proposte_anelli for c in conta):
                    continue
                gia = set(etimi_di.get(esito, ()))
                n_alt = 0
                for (etimo, tipo, conf, forma), _ in sorted(conta.items(), key=lambda v: (-v[1], v[0][0])):
                    if (esito, etimo) not in self.proposte_anelli or etimo in gia or self.arco_impossibile(etimo, esito) \
                            or self.eredita_impossibile(etimo, esito, tipo):
                        continue
                    gia.add(etimo)
                    n_alt += 1
                    kh = f'{esito}#wikt-p{n_alt}'
                    self.ipotesi[kh] = {'chiave': kh, 'esito': esito, 'etichetta': f'Wiktionary (proposta {n_alt})',
                                        'stato': 'alternativa', 'confidenza': min(conf, 2), 'origine': 'etimo', 'nota': None}
                    self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': etimo, 'esito': esito, 'tipo': tipo,
                                           'ordine': 1, 'affisso': None, 'conf': min(conf, 2), 'forma': forma})
                    self.stat['proposte_su_forme_con_pagina'] += 1
                continue
            if self.lessemi.get(esito, {}).get('lingua') == 'ine-pro' and (esito in self.lette or self.ha_pagina(esito)):
                # *tréyes: la sua pagina non dà un etimo, e una catena di un'altra pagina non gliene dà uno. Conta che la
                # pagina ci sia, anche senza etimologia (e allora il filtro non la passa da leggere): *h₂nḗr prendeva
                # «borrowed from Sabine nerō» dalla frase dopo la sua catena nella pagina di Nero
                self.stat['intermedi_pie_senza_etimo'] += 1
                continue
            if self.lessemi.get(esito, {}).get('lingua') == 'ine-pro':
                # né, senza una pagina, da un'altra famiglia: *mēǵeyos (52 parole) finiva sotto una voce caucasica, per una
                # pagina che la confronta
                for c in [c for c in conta if base_lingua((self.lessemi.get(c[0]) or {}).get('lingua') or '') != 'ine-pro']:
                    self.stat['intermedi_pie_da_un_altra_famiglia'] += 1
                    del conta[c]
            # un voto dato al contrario da una forma «via» (forme_attraverso_dall_etimo) non vale per una voce la cui
            # pagina è stata letta senza un etimo: he:חומש, che dichiara solo la radice ח־מ־ש, prendeva *ḥamṯ- da «via
            # Hebrew חֹמֶשׁ» nella pagina siriaca (un omografo, riunito senza le vocali). Solo se la pagina dichiara una
            # radice: una pagina letta senza nessun etimo (fr:hisser, ru:курултай, en:kamikaze) tiene il voto, che è
            # l'unica indicazione d'origine
            if esito in self.lette and esito in dichiaranti:
                for c in [c for c in conta if (esito, c[0]) in self.voti_inversi]:
                    self.stat['intermedi_inversi_su_pagine_lette'] += 1
                    del conta[c]
            # un candidato che secondo la sua pagina deriva da questa forma chiuderebbe un ciclo, e togli_cicli() lascerebbe
            # un'accolta vuota: arc:𐡬𐡣𐡩𐡠 < ar:مد (dalle pagine di almud) contro ar:مد < arc:𐡬𐡣𐡩𐡠 della pagina di مد
            # Non se l'arco della pagina è impossibile (fro:tamis: la pagina di tamisium dice «might be a borrowing from
            # Old French tamis», ma il francese antico discende dal latino, e quell'arco cade)
            for c in [c for c in conta if esito in etimi_pagina.get(c[0], ()) and (c[0], esito) not in dai_voti]:
                if self.arco_impossibile(esito, c[0]):
                    self.stat['intermedi_cicli_con_archi_impossibili'] += 1
                    continue
                self.stat['intermedi_scartati_ciclo_con_la_pagina'] += 1
                del conta[c]
            # gli anelli impossibili non si offrono nemmeno come alternative; un'eredità da una lingua che non è
            # un'antenata nemmeno (*ferhwō «inherited from Latin firmus», en:farm)
            for c in [c for c in conta if self.arco_impossibile(c[0], esito) or self.eredita_impossibile(c[0], esito, c[1])]:
                self.stat[f'intermedi_scartati_{self.arco_impossibile(c[0], esito) or "eredita_da_una_non_antenata"}'] += 1
                del conta[c]
            # un affisso non è l'etimo intero di una parola: dalla pagina di plebs, «Kortlandt … argues that Proto-Indo-European
            # *-dʰw- would evolve into Latin -b-» dava itc-ola:plēbēs < *-dʰw-. Qui e non in arco_impossibile(), che vale
            # anche per le parti di {{af}} (fotografia < -grafia)
            # Non il voto di una catena letta nella pagina di un affisso o di un'enclitica, che cita la forma senza il
            # trattino (la:-bra: «From Proto-Italic *ðrā, from *-dʰrom»; τε: *kʷe < *-kʷe; lt:-inas: *īˀnas < *-iHnos), né
            # un tema legato (TEMI_LEGATI: kanata < *-nat-, fundi < *-túnda)
            q_esito = ((self.lessemi.get(esito) or {}).get('lemma') or '').lstrip('*')
            if q_esito and not (q_esito.startswith('-') or q_esito.endswith('-')):
                for c in [c for c in conta if ((self.lessemi.get(c[0]) or {}).get('lemma') or '').lstrip('*').startswith('-')]:
                    if (esito, c[0]) in self.voti_da_affissi or TEMI_LEGATI.match(self.lessemi[c[0]]['lingua']):
                        self.stat['intermedi_affissi_dalle_pagine_di_affissi'] += 1
                        continue
                    self.stat['intermedi_scartati_affisso_per_una_parola'] += 1
                    del conta[c]
            if not conta:
                continue
            # l'ordine in cui i candidati sono stati votati la prima volta (l'ordine delle pagine): decide i pareggi
            primo_voto = {}
            for c in conta:
                primo_voto.setdefault(c[0], len(primo_voto))
            # lo stesso etimo votato con certezze o forme diverse è un candidato solo, con la certezza più alta: ang:croft
            # < *kruftaz «uncertain, but possibly» dalla pagina inglese (1) e «possibly» dal medio inglese (2) diventava
            # un'accolta a 1 con la stessa parola alternativa a 2
            # E lo stesso etimo con tipi diversi è un candidato solo, con il tipo più votato e, a pari voti, il più preciso
            # (goh:kisil < *kisil «eredita» e «generico» erano due candidati, e l'accolta passava a *kesul; frm:ombrage)
            uniti = {}
            for (etimo, tipo, conf, forma), freq in sorted(conta.items(), key=lambda v: (-v[1], tipo_generico(v[0][1]), v[0][1])):
                if etimo in uniti:
                    e, f = uniti[etimo]
                    uniti[etimo] = ((e[0], e[1], max(e[2], conf), e[3]), f + freq)
                    self.stat['intermedi_voti_uniti'] += 1
                else:
                    uniti[etimo] = ((etimo, tipo, conf, forma), freq)
            conta = dict(uniti.values())
            # tra due candidati vince il più vicino: se *rēks discende da *h₃rḗǵs, per rēx l'etimo è *rēks
            # anche quando più voci saltano il passaggio intermedio
            candidati = {c[0] for c in conta}
            # l'identificativo non conta: *h₂eḱs-i-s < *h₂eḱs-@axle è più vicino del candidato *h₂eḱs- (la:axis)
            generici = {c.split('@', 1)[0] for c in candidati}

            def piu_vicino(voce):
                (etimo, _, _, _), _ = voce
                g = etimo.split('@', 1)[0]
                return any(e2 in candidati or (e2.split('@', 1)[0] in generici and e2.split('@', 1)[0] != g)
                           for (e2, _, _, _) in self.intermedi.get(etimo, {}))

            def tema_di_un_candidato(voce):
                # a pari voti un tema ricostruito (con il trattino interno) vince sulla sua radice, anche senza un voto
                # verso di lei: *(s)keistéi < *(s)kʷéyt-t, non < *kʷeyt- (la pagina del tema non dà un etimo, e il
                # pareggio dava la radice, lasciando il tema senza la sua)
                le = self.lessemi.get(voce[0][0]) or {}
                return bool(le.get('ricostruito')) and '-' in le['lemma'].strip('-') and forma_ricostruita(le) != 'radice' and any(
                    c != voce[0][0] and forma_ricostruita(self.lessemi.get(c) or {}) == 'radice'
                    and self.lessemi[c]['lingua'] == le['lingua'] and ha_la_forma_della_radice(le['lemma'], self.lessemi[c]['lemma'])
                    for c in candidati)

            def lemma_di(e):
                return (self.lessemi.get(e) or {}).get('lemma') or ''

            def contiene(e):
                # la locuzione intera vince sulla sua prima parola: de:Aquamarin < la:aqua marina, non la:aqua
                l = self.lessemi.get(e) or {}
                return any(x != e and (self.lessemi.get(x) or {}).get('lingua') == l.get('lingua') and lemma_di(x)
                           and lemma_di(e).startswith(lemma_di(x) + ' ') for x in candidati)
            # a pari voti vince l'ipotesi più certa (la:tortuca: tartarucchus a 2, non tartarucha a 1), poi la locuzione
            # che contiene l'altro candidato, poi il primo votato: non più l'ordine alfabetico delle chiavi, che dava sempre
            # fro-nor:-esse prima di fro:-esse e *h₂eḱs- prima di *h₂eḱs-i-s
            ordinati = sorted(conta.items(), key=lambda v: (not piu_vicino(v), -v[1], -v[0][2], not contiene(v[0][0]),
                                                           not tema_di_un_candidato(v), primo_voto.get(v[0][0], len(primo_voto))))
            # gli antenati del vincitore non sono un'altra ipotesi (odt:bōm < *baum, non anche < *baumaz), nemmeno nella
            # forma generica (*h₂eḱs- per *h₂eḱs-i-s < *h₂eḱs-@axle)
            if ordinati:
                catena_v, x = set(), ordinati[0][0][0]
                for _ in range(6):
                    sopra = {e2 for (e2, _, _, _) in self.intermedi.get(x, {})}
                    sopra |= etimi_pagina.get(x, set()) if x in self.ipotesi else set()
                    if len(sopra) != 1:
                        break
                    x = next(iter(sopra))
                    catena_v.add(x)
                catena_g = {c.split('@', 1)[0] for c in catena_v}
                ordinati = ordinati[:1] + [v for v in ordinati[1:] if v[0][0] not in catena_v and v[0][0] not in catena_g]
            # un pareggio vero (stessi voti, stessa certezza, nessuno più vicino né locuzione dell'altro): la scelta è del
            # primo votato, e l'accolta scende a certezza 2 con l'altro accanto (nl:door e nl:deur, dum:dōre < thuro o duri)
            pari = len(ordinati) > 1 and not piu_vicino(ordinati[0]) and ordinati[0][1] == ordinati[1][1] \
                and ordinati[0][0][2] == ordinati[1][0][2] and not contiene(ordinati[0][0][0])
            if pari and tema_di_un_candidato(ordinati[0]) and not tema_di_un_candidato(ordinati[1]):
                self.stat['intermedi_pari_vinti_dal_tema'] += 1     # sempre a certezza 2, con la radice accanto
            if pari and ordinati[0][0][2] >= 3:
                self.stat['intermedi_pari_voti_a_certezza_2'] += 1
            for rango, ((etimo, tipo, conf, forma), freq) in enumerate(ordinati[:3]):
                kh = esito + ('#wikt' if rango == 0 else f'#wikt-alt{rango}')
                self.ipotesi[kh] = {'chiave': kh, 'esito': esito, 'etichetta': 'Wiktionary' if rango == 0 else f'Wiktionary (alternativa {rango})',
                                    'stato': 'accolta' if rango == 0 and conf >= 3 else 'alternativa',
                                    'confidenza': (min(conf, 2) if pari else conf) if rango == 0 else min(conf, 2),
                                    'origine': 'etimo', 'nota': None}
                self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': etimo, 'esito': esito, 'tipo': tipo,
                                       'ordine': 1, 'affisso': None, 'conf': conf, 'forma': forma})
                if rango == 0:
                    etimi_pagina[esito].add(etimo)
                    dai_voti.add((esito, etimo))
            if len(conta) > 1:
                self.stat['intermedi_con_alternative'] += 1
        # i composti a metà catena (-чьнии < *-ťь + *-ьňь, *malnos < *mel- + *-nós): valgono per la forma che non ha
        # un'etimologia sua né un voto semplice, con gli stessi controlli dei voti semplici, una volta per parte
        for esito, cc in self.intermedi_composti.items():
            if esito in self.ipotesi or esito + '#wikt' in self.ipotesi or self.intermedi.get(esito):
                continue
            if self.lessemi.get(esito, {}).get('lingua') == 'ine-pro' and (esito in self.lette or self.ha_pagina(esito)):
                continue
            validi = [(parti, freq) for parti, freq in cc.items()
                      if parti and not any(self.arco_impossibile(x[0], esito) or self.eredita_impossibile(x[0], esito, x[1])
                                           or x[0] == esito for x in parti)]
            if not validi:
                self.stat['intermedi_composti_scartati'] += 1
                continue
            parti, _ = max(validi, key=lambda v: v[1])     # a pari voti il primo letto
            conf = min(x[3] for x in parti)
            kh = esito + '#wikt'
            self.ipotesi[kh] = {'chiave': kh, 'esito': esito, 'etichetta': 'Wiktionary',
                                'stato': 'accolta' if conf >= 3 else 'alternativa', 'confidenza': conf,
                                'origine': 'etimo', 'nota': None}
            for i, (etimo, tipo, affisso, conf_x) in enumerate(parti):
                self.relazioni.append({'chiave': f'{kh}#{i}', 'ipotesi': kh, 'etimo': etimo, 'esito': esito, 'tipo': tipo,
                                       'ordine': i + 1, 'affisso': affisso, 'conf': conf_x, 'forma': None})
            self.stat['intermedi_da_un_composto'] += 1
        if self.parti_dei_composti:
            # le parti di un composto scartato che nessun arco, nessuna pagina e nessuna radice dichiarata usano: voci
            # senza archi, che il pacchetto non deve avere (un indice costruito una volta)
            usate = {r['etimo'] for r in self.relazioni} | {r['esito'] for r in self.relazioni} | {x[1] for x in self.radici}
            orfane = [k for k in self.parti_dei_composti if k in self.lessemi and k not in usate and k not in self.lette
                      and k not in self.ipotesi and k + '#wikt' not in self.ipotesi]
            for k in orfane:
                del self.lessemi[k]
            self.stat['parti_di_composti_scartati_tolte'] += len(orfane)
            self.parti_dei_composti = set()

    def glossa_della_pagina(self, k):
        """La glossa della pagina di una voce, anche di una ricostruita senza un etimo leggibile; vuota se non c'è."""
        l = self.lessemi.get(k) or {}
        if l.get('propria'):
            return l['propria']
        sezione = self.sezioni_ricostruite(k).get(l['omografo']) if l.get('ricostruito') and not l.get('ident') else None
        return sezione.glossa if sezione else ''

    # ---- radici omografe: dal nodo generico alla radice precisa ----
    def precisa_omografe(self):
        """carne < caro < *karō < *(s)ker-: Wiktionary cita la radice senza dire quale delle omografe (*(s)ker-
        «tagliare», «girare»), e il nodo generico mescola famiglie diverse. Se le parole sotto un arco verso il nodo
        generico dichiarano tutte la stessa omografa ({{root}}: *(s)ker-@cut), l'arco passa a quella; se ne dichiarano
        di diverse, resta com'è."""
        varianti = defaultdict(set)
        for k, l in self.lessemi.items():
            if '@' in k:
                varianti[k.split('@', 1)[0]].add(k)
            elif l['ricostruito'] and l['omografo'] != 1 and not l['lemma'].endswith('-'):
                # la seconda etimologia della pagina, citata per numero: *lěpъ@beautiful si è unita a lei (*lěpъ:2), e chi cita
                # *lěpъ «beautiful» senza dire quale (cu:лѣпъ) restava sotto la prima, «glue»
                varianti[chiave(l['lingua'], '*' + l['lemma'])].add(k)
        if not varianti:
            return
        accolte = {h['esito']: h['chiave'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        primo = {}
        for r in self.relazioni:
            if r['ordine'] == 1 and accolte.get(r['esito']) == r['ipotesi']:
                primo.setdefault(r['esito'], r)
        voti, archi = defaultdict(Counter), {}
        for parola, radice in self.radici:
            generica = radice.split('@', 1)[0]
            if radice not in varianti.get(generica, ()):
                continue
            k, visti = parola, {parola}
            while k in primo:
                r = primo[k]
                if r['etimo'] == generica:
                    voti[id(r)][radice] += 1
                    archi[id(r)] = r
                    break
                if r['etimo'] in visti:
                    break
                k = r['etimo']
                visti.add(k)
        # La glossa con cui la pagina cita il nodo generico (carne: *(s)ker- «to cut off») porta a una sola delle
        # omografe (*(s)ker-@cut, non @turn)? Una linea di senso con il suo identificativo o con le sue glosse, e con
        # nessun'altra. Prima di usarla la regola si misura sugli archi che le dichiarazioni {{root}} decidono da sole:
        # vale solo se concorda con loro almeno nove volte su dieci, su almeno 50 archi (OMOGRAFE_PER_GLOSSA).
        sensi = {k: [p for p in (parole(x) for x in [self.lessemi[k].get('ident') or ''] + list(self.lessemi[k]['glosse'])) if p]
                 for ks in varianti.values() for k in ks}
        # Una parola ricostruita senza identificativo non è un nodo generico, come una radice: è la prima etimologia della sua
        # pagina, ed è una candidata anche lei. L'arco le resta se la glossa della citazione le somiglia più che alla variante,
        # per un pezzo uguale o per le parole in comune (*divъ «astonishment», non *divъ@unusual «astonishing»; ang:agan «to
        # own», non *aigan@participle «own»); non se una variante è già la prima etimologia, con il suo identificativo
        prime = {}
        for k, ks in varianti.items():
            sezione = self.sezioni_ricostruite(k).get(1) if k in self.lessemi and not k.endswith('-') else None
            if k in self.lessemi and not k.endswith('-') and not (
                    sezione and any(self.lessemi[x].get('ident') in (*sezione.etimologia, *sezione.sensi) for x in ks)):
                prime[k] = self.glossa_della_pagina(k)
        per_glossa, della_prima = {}, set()
        for r in self.relazioni:
            if r['etimo'] not in varianti or accolte.get(r['esito']) != r['ipotesi']:
                continue
            citata = self.glossa_arco.get((r['esito'], r['etimo'])) or ''
            prima = prime.get(r['etimo'])
            if prima and ';' in citata:
                # «*wistiz (“food; stay”)» di non:vist «a stay»: dei due sensi conta quello della parola che cita
                suo = parole(self.glossa_della_pagina(r['esito']))
                citata = ';'.join(x for x in citata.split(';') if legate(parole(x), suo)) or citata
            pg = parole(citata)
            if not pg:
                continue
            legati = [k for k in sorted(varianti[r['etimo']]) if any(legate(pg, s) for s in sensi[k])]
            if len(legati) == 1 and prima:
                altra = '; '.join(self.lessemi[legati[0]]['glosse'])
                somiglia = [(bool(pezzi_di_glossa(citata) & pezzi_di_glossa(x)), len(pg & s))
                            for x, s in ((prima, parole(prima)), (altra, set().union(*sensi[legati[0]])))]
                if somiglia[0] > somiglia[1]:
                    della_prima.add(id(r))
                    self.stat['omografe_glossa_della_prima_etimologia'] += 1
                    continue
            if len(legati) == 1:
                per_glossa[id(r)] = (r, legati[0])
            else:
                self.stat['omografe_glossa_non_decide'] += 1
        for rid, (r, k) in per_glossa.items():
            if rid in voti and len(voti[rid]) == 1:
                self.stat['omografe_glossa_concorde' if next(iter(voti[rid])) == k else 'omografe_glossa_discorde'] += 1
        prove = self.stat['omografe_glossa_concorde'] + self.stat['omografe_glossa_discorde']
        vale = prove >= OMOGRAFE_PER_GLOSSA[0] and self.stat['omografe_glossa_concorde'] >= OMOGRAFE_PER_GLOSSA[1] * prove
        # Il campo di senso delle omografe (*kap-@head «head, cap, hat…», *kap-@seize «seize, grasp, take…»): se la
        # pagina non dà una glossa della citazione, vale la glossa della parola che cita la radice (*kaput «head»). Una
        # sola omografa con una parola in comune, e tutte le omografe con il loro campo; la regola si misura come quella
        # delle glosse, sugli archi che le dichiarazioni decidono da sole (OMOGRAFE_PER_CAMPO), e mai contro di loro.
        campi = self.campi_di_senso()
        per_campo = {}
        for r in self.relazioni:
            if r['etimo'] not in varianti or accolte.get(r['esito']) != r['ipotesi'] or id(r) in per_glossa or id(r) in della_prima:
                continue
            if not all(k in campi for k in varianti[r['etimo']]):
                continue
            le = self.lessemi.get(r['esito']) or {}
            g = self.glossa_arco.get((r['esito'], r['etimo'])) or le.get('propria') or \
                next((x for x, _ in (le.get('glosse') or Counter()).most_common(1)), '')
            pg = parole(g)
            if not pg:
                continue
            legati = [k for k in sorted(varianti[r['etimo']]) if legate(pg, campi[k])]
            if len(legati) == 1:
                per_campo[id(r)] = (r, legati[0])
            else:
                self.stat['omografe_campo_non_decide'] += 1
        for rid, (r, k) in per_campo.items():
            if rid in voti and len(voti[rid]) == 1:
                self.stat['omografe_campo_concorde' if next(iter(voti[rid])) == k else 'omografe_campo_discorde'] += 1
        prove_c = self.stat['omografe_campo_concorde'] + self.stat['omografe_campo_discorde']
        vale_c = prove_c >= OMOGRAFE_PER_CAMPO[0] and self.stat['omografe_campo_concorde'] >= OMOGRAFE_PER_CAMPO[1] * prove_c
        # le dichiarazioni si applicano dopo le misure: prima, gli archi che decidono non puntavano più al nodo
        # generico, e la regola del campo non aveva prove (22 novembre 2026: 0 su 762 proposte)
        for rid, conta in voti.items():
            if len(conta) == 1:
                archi[rid]['etimo'] = next(iter(conta))
                self.stat['omografe_precisate'] += 1
            else:
                self.stat['omografe_ambigue'] += 1
        for regola, scelte, ok in (('glossa', per_glossa, vale), ('campo', per_campo, vale_c)):
            for rid, (r, k) in scelte.items():
                if rid in voti and len(voti[rid]) == 1:
                    continue                        # l'ha già decisa la dichiarazione
                if rid in voti and k not in voti[rid]:
                    self.stat[f'omografe_{regola}_contro_le_dichiarazioni'] += 1
                    continue                        # le parole sotto dichiarano altre omografe: resta com'è
                self.stat[f'omografe_{regola}_' + ('precisate' if ok else 'in_attesa')] += 1
                if ok:
                    if regola == 'campo' and self.stat['omografe_campo_esempi'] < 30:
                        self.stat['omografe_campo_esempi'] += 1
                        print(f"  omografa per campo: {r['esito']} < {r['etimo']} → {k}", file=sys.stderr)
                    r['etimo'] = k

    def derivati_dichiarati(self, gruppi):
        """I «Derived terms» che le pagine elencano per etimologia (filtra.py con TERMINI_DERIVATI, --termini-derivati):
        (lingua, pagina della base) → parola derivata → i numeri d'etimologia che la elencano. Solo le basi che nel
        dizionario hanno omografi (gruppi): il file ha le pagine con più etimologie di tutte le lingue lette."""
        out = defaultdict(dict)
        righe = 0
        for lingua_f, percorso in self.termini_derivati:
            if not percorso or not os.path.exists(percorso):
                continue
            lingua = codice_lingua(lingua_f)
            lingua = VARIETA_ATTESTATE.get(lingua, lingua)
            for riga in open(percorso, encoding='utf-8'):
                c = riga.rstrip('\n').split('\t')
                if len(c) < 3 or not c[1].isdigit() or not c[2]:
                    continue
                pagina = nome_pagina(lingua, c[0])
                if (lingua, pagina) not in gruppi:
                    continue
                d = nome_pagina(lingua, c[2])
                gia = out[(lingua, pagina)].get(d, ())
                if int(c[1]) not in gia:
                    out[(lingua, pagina)][d] = gia + (int(c[1]),)
                    righe += 1
        self.stat['omografi_derivati_righe_caricate'] = righe
        self.stat['omografi_derivati_basi_con_elenco'] = len(out)
        return out

    def precisa_omografi_parole(self):
        """ὄψις «From ὄψ (óps, “eye”) + -σῐς»: Wiktionary cita la parola senza dire quale degli omografi (ὄψ «voce»,
        ὄψ² «occhio»), e il parser prendeva il primo: ὄψις, -οψία, *autopsia*, ὀπτικός finivano sotto *wekʷ- «parlare».
        Prima vale l'identificativo che la citazione dichiara. Poi tre regole, nell'ordine: la parola che cita è tra i
        «Derived terms» di uno solo degli omografi (boiler sotto boil², il verbo; OMOGRAFI_PER_DERIVATI); la glossa della
        citazione ha una linea di senso con uno solo degli omografi (OMOGRAFI_PER_GLOSSA); i sensi del derivato hanno più
        parole piene in comune con quelli di un omografo (devolo < volo² «to fly»; OMOGRAFI_PER_DERIVATO, misurata a parte
        per l'inglese, dove resta spenta), e lo stesso per i sensi di una parola ereditata o presa in prestito (mondo «world» <
        mundus² «world», non mundus «clean»; OMOGRAFI_PER_TRASMESSO); o la glossa ha una linea di senso con il campo della
        radice da cui ciascuno viene (OMOGRAFI_PER_CAMPO). Ogni regola si misura sul banco pulito, gli archi in cui l'omografo l'ha
        deciso un identificativo o un numero dichiarato (BANCO_OMOGRAFI, self.scelta_omografo), e vale solo se concorda
        nove volte su dieci, su almeno 50 archi. Una regola sposta solo un arco verso l'omografo 1 scelto per difetto o
        dalle forme di risolvi(), mai contro un identificativo o un numero dichiarato."""
        gruppi = defaultdict(list)
        for k, l in self.lessemi.items():
            if not l.get('ricostruito'):
                gruppi[(l['lingua'], l['lemma'])].append(k)
        gruppo_di = {k: ks for ks in gruppi.values() if len(ks) > 1 for k in ks}
        if not gruppo_di:
            return
        gruppi = {g for g, ks in gruppi.items() if len(ks) > 1}
        # la glossa della pagina di ogni omografo, non quelle delle citazioni: ὄψ «voice» aveva raccolto anche «eye» da
        # tutte le pagine che lo citavano per ὄψ², e la regola vedeva due omografi compatibili
        sensi = {k: [p for p in (parole(x) for x in ([self.lessemi[k]['propria']] if self.lessemi[k].get('propria')
                                                     else self.lessemi[k]['glosse'])) if p] for k in gruppo_di}

        def scelta(r):
            pg = parole(self.glossa_arco.get((r['esito'], r['etimo'])) or '')
            if not pg:
                return None
            legati = [k for k in sorted(gruppo_di[r['etimo']]) if any(legate(pg, s) for s in sensi[k])]
            return legati[0] if len(legati) == 1 else None

        def generica(k):
            return k == chiave(self.lessemi[k]['lingua'], self.lessemi[k]['lemma'], 1)

        def modo(r):
            return self.scelta_omografo.get((r['esito'], r['etimo']), 'difetto')

        # l'omografo che la citazione dichiara con il suo identificativo (ὄψις: «ὄψ<id:eye>», e ὄψ² si dà id=eye) è
        # quello: è Wiktionary che lo dice, non una somiglianza di glosse
        per_ident = {}
        for k in gruppo_di:
            if self.id_proprio.get(k):
                per_ident.setdefault((tuple(sorted(gruppo_di[k])), self.id_proprio[k]), k)
        for r in self.relazioni:
            ident = self.ident_citato.get((r['esito'], r['etimo']))
            if not ident or r['etimo'] not in gruppo_di:
                continue
            s = per_ident.get((tuple(sorted(gruppo_di[r['etimo']])), ident))
            if s and s != r['etimo']:
                self.glossa_arco[(r['esito'], s)] = self.glossa_arco.get((r['esito'], r['etimo']))
                r['etimo'] = s
                self.stat['omografi_per_identificativo'] += 1
            elif s:
                self.stat['omografi_identificativo_gia_giusto'] += 1
            else:
                self.stat['omografi_identificativo_senza_pagina'] += 1
            # un identificativo che nessun omografo si dà resta una dichiarazione: nessuna regola gli va contro
            self.scelta_omografo[(r['esito'], s or r['etimo'])] = 'identificativo' if s else 'identificativo_senza_pagina'

        # La regola dei derivati dichiarati: la pagina di boil elenca boiler tra i derivati dell'etimologia 2 (il verbo
        # bollire), non dell'1 (il foruncolo). Mai verso l'esito stesso, mai verso un omografo che viene dall'esito
        derivati = self.derivati_dichiarati(gruppi) if self.termini_derivati else {}
        etimi_di = defaultdict(set)
        if derivati:
            for x in self.relazioni:
                if x['esito'] in gruppo_di:
                    etimi_di[x['esito']].add(x['etimo'])

        def scelta_derivati(r):
            le, lb = self.lessemi[r['esito']], self.lessemi[r['etimo']]
            if le['lingua'] != lb['lingua'] or le.get('ricostruito'):
                return None
            omo = (derivati.get((lb['lingua'], lb['lemma'])) or {}).get(le['lemma'])
            if not omo:
                return None
            if len(omo) > 1:
                self.stat['omografi_derivati_sotto_piu_omografi'] += 1
                return None             # elencato sotto due omografi: nessuna scelta
            k = chiave(lb['lingua'], lb['lemma'], omo[0])
            if k not in gruppo_di[r['etimo']]:
                self.stat['omografi_derivati_omografo_assente'] += 1
                return None             # l'omografo dichiarato non è una voce del dizionario
            if k == r['esito'] or r['esito'] in etimi_di.get(k, ()):
                self.stat['omografi_derivati_circolari'] += 1
                return None
            return k

        # La seconda regola: la glossa della citazione contro il senso di ogni omografo allargato al campo della radice
        # da cui viene (αἶθοψ «face, appearance»: ὄψ² < *h₃ekʷ- «eye, face, look, sight», non ὄψ < *wekʷ- «speak,
        # voice»). Solo dove la prima non decide, tutti gli omografi con un campo, misurata a parte (OMOGRAFI_PER_CAMPO).
        campi = self.campi_di_senso()
        accolte = {h['esito']: h['chiave'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        primo = {}
        for r in self.relazioni:
            if r['ordine'] == 1 and accolte.get(r['esito']) == r['ipotesi']:
                primo.setdefault(r['esito'], r['etimo'])

        def campo_di(k):
            visti = {k}
            for _ in range(8):
                k = primo.get(k)
                if k is None or k in visti:
                    return None
                if k in campi:
                    return campi[k]
                visti.add(k)
            return None
        allargati = {}
        for k in gruppo_di:
            c = campo_di(k)
            if c:
                allargati[k] = sensi[k] + [c]

        def scelta_campo(r):
            pg = parole(self.glossa_arco.get((r['esito'], r['etimo'])) or '')
            membri = sorted(gruppo_di[r['etimo']])
            if not pg or not all(k in allargati for k in membri):
                return None
            legati = [k for k in membri if any(legate(pg, x) for x in allargati[k])]
            return legati[0] if len(legati) == 1 else None

        # La terza regola: i sensi del derivato contro i sensi di ogni omografo (devolo «to fly down»: volo² «to fly», non
        # volo «to want»), con tutti i sensi della voce (le sezioni di ogni parte del discorso, aggiungi_sensi), e allo
        # stesso modo i sensi della parola ereditata o presa in prestito (feo «ugly»: foedus² «filthy, ugly»). Vince
        # l'omografo con più parole piene in comune, con un massimo unico, almeno una parola e un distacco di almeno una;
        # prima si tolgono le parole simili al lemma della base e del derivato, e nei composti le parole delle glosse
        # degli altri elementi. Mai un affisso, mai l'esito stesso o un omografo che viene dall'esito, mai un omografo
        # senza sensi; e se l'omografo attuale ha un'etimologia ma non ha sensi, il confronto non si fa
        pp_cache = {}

        def parole_voce(k):
            # la glossa della pagina (o, senza pagina, la più citata) e tutti i sensi
            c = pp_cache.get(k)
            if c is None:
                c = pp_cache[k] = set().union(*(parole_piene(t) for t in (*sensi_di(k), glossa_di(k))))
            return c

        def sensi_di(k):
            l = self.lessemi.get(k) or {}
            return [x[0] for x in ((l.get('sensi') or {}).get('s') or []) if x and isinstance(x[0], str)]

        def glossa_di(k):
            l = self.lessemi.get(k) or {}
            return l.get('propria') or (l['glosse'].most_common(1)[0][0] if l.get('glosse') else '')

        def con_sensi(k):
            return bool(((self.lessemi.get(k) or {}).get('sensi') or {}).get('s'))
        esiti_con_etimo = {x['esito'] for x in self.relazioni}
        lemmi_etimi = defaultdict(set)
        altri_elementi = defaultdict(list)
        for x in self.relazioni:
            if x['esito'] in gruppo_di:
                lx = self.lessemi.get(x['etimo']) or {}
                lemmi_etimi[x['esito']].add((lx.get('lingua'), lx.get('lemma')))
            if x['tipo'] == 'composizione':
                altri_elementi[x['ipotesi']].append(x['etimo'])

        def affisso(k):
            l = self.lessemi[k]
            return (l.get('pos') in ('suff.', 'pref.') or (l.get('lemma') or '').startswith('-')
                    or (l.get('lemma') or '').endswith('-'))

        def altra_parte_del_discorso(esito, attuale, nuovo):
            """La parola che cita ha la parte del discorso dell'omografo attuale e il nuovo non ce l'ha: un nome non passa a un verbo,
            né un verbo a un nome o a un aggettivo, né un aggettivo a un nome (es:culto «educated»: cultus, il participio, non cultus²
            «care»). Tra due lingue la parte del discorso passa con la parola, e una somiglianza di sensi non basta a dire il contrario."""
            parti = []
            for k in (esito, attuale, nuovo):
                l = self.lessemi[k]
                p = (l.get('sensi') or {}).get('p') or ()
                if not p and nome_pagina(l['lingua'], l['lemma']) in (self.chiusura.get(l['lingua']) or {}).get('participi_di_lemmi', ()):
                    p = 'adj'           # la voce del participio, che nella pagina non è un lemma
                parti.append([p] if isinstance(p, str) else list(p))
            sua, qui, la = parti
            if not sua or sua[0] not in qui or not la or sua[0] in la:
                return False
            return {'noun': 'verb' in la and not {'adj', 'name'} & set(la), 'adj': bool({'noun', 'verb'} & set(la)),
                    'verb': bool({'noun', 'adj'} & set(la))}.get(sua[0], False)

        def senso_principale_di_un_altro(esito, scelto, candidati, lemmi):
            """Il primo senso, con quello che dice tra parentesi, ha più parole in comune con un altro omografo."""
            suo = {w for w in parole_piene((sensi_di(esito) or [glossa_di(esito)])[0], True)
                   if not any(simile_al_lemma(w, x) for x in lemmi)}
            comuni = {k: len(suo & set().union(*(parole_piene(x, True) for x in sensi_di(k)))) for k in candidati if sensi_di(k)}
            return max(comuni.values(), default=0) > comuni.get(scelto, 0)

        def scelta_sensi(r):
            if r['tipo'] == 'variante':
                return None
            le, lb = self.lessemi[r['esito']], self.lessemi[r['etimo']]
            if le.get('ricostruito') or affisso(r['etimo']):
                return None
            if not con_sensi(r['etimo']) and r['etimo'] in esiti_con_etimo:
                return None             # l'omografo attuale ha una pagina con un'etimologia ma senza sensi
            fonte = (le['lingua'], le['lemma'])
            candidati = [k for k in sorted(gruppo_di[r['etimo']]) if k != r['esito'] and con_sensi(k)
                         and fonte not in lemmi_etimi.get(k, ())]
            if not candidati:
                return None
            lemmi = (le['lemma'], lb['lemma'])

            def piene(ps):
                return {w for w in ps if not any(simile_al_lemma(w, x) for x in lemmi)}
            pe = piene(parole_voce(r['esito']))
            if r['tipo'] == 'composizione':
                for k in altri_elementi.get(r['ipotesi'], ()):
                    if k != r['etimo']:
                        pe -= parole_voce(k)
                        pe -= parole_piene(self.glossa_arco.get((r['esito'], k)) or '')
            if not pe:
                return None
            punti = {k: len(pe & piene(parole_voce(k))) for k in candidati}
            punti.setdefault(r['etimo'], 0)
            ordinati = sorted(punti.values(), reverse=True)
            migliore = ordinati[0]
            primi = [k for k, n in punti.items() if n == migliore]
            if migliore < 1 or len(primi) != 1 or migliore - (ordinati[1] if len(ordinati) > 1 else 0) < 1:
                return None
            if r['tipo'] not in ('derivazione', 'composizione'):
                # il senso principale non deve dire un altro omografo (milia «thousand» è mille, non mille² «a mile»), e qui
                # contano anche le parole simili al lemma (baschet «basketball»: basket «basketball», non basket² «sneaker»);
                # nemmeno la pagina che traduce proprio con questa parola inglese (trap: trappe «trap», non trappe² «a trapping»)
                principale = parole_piene((sensi_di(r['esito']) or [glossa_di(r['esito'])])[0])
                suoi = {k: len(principale & parole_voce(k)) for k in punti}
                tradotti = [k for k in candidati if any(traduce_con(x, le['lemma']) for x in sensi_di(k))] \
                    if le['lingua'] == 'en' and le.get('omografo') == 1 else []
                if max(suoi.values()) > suoi[primi[0]] or (len(tradotti) == 1 and tradotti[0] != primi[0]):
                    self.stat['omografi_trasmessi_senso_principale_di_un_altro'] += 1
                    return None
                if base_lingua(le['lingua']) != base_lingua(lb['lingua']):
                    if altra_parte_del_discorso(r['esito'], r['etimo'], primi[0]):
                        self.stat['omografi_trasmessi_altra_parte_del_discorso'] += 1
                        return None
                    if senso_principale_di_un_altro(r['esito'], primi[0], {*candidati, r['etimo']}, lemmi):
                        self.stat['omografi_trasmessi_senso_principale_tra_parentesi'] += 1
                        return None
            return primi[0]

        def gruppo_sensi(r):
            # si misurano a parte i derivati e le parole ereditate o prese in prestito, e l'inglese, la lingua della base
            return ('sensi' if r['tipo'] in ('derivazione', 'composizione') else 'trasmessi') + (
                '_en' if base_lingua(self.lessemi[r['etimo']]['lingua']) == 'en' else '_altre')

        def una_parola_sola(k):
            # la pagina ha un solo lemma, che non è l'etimologia 1 (contactus: l'1 è il participio, il nome è il 2): non sono
            # due omografi ma una parola in due voci, quella citata senza numero e quella della pagina. Spostarne solo le
            # citazioni con un senso in comune toglieva alla prima i voti per la radice (contactus, 94 parole; emendo, coitus)
            idx = self.chiusura.get(self.lessemi[k]['lingua']) or {}
            return nome_pagina(self.lessemi[k]['lingua'], self.lessemi[k]['lemma']) in idx.get('omo_unico', {})

        cambi = []
        modi = Counter()
        trasmessi = defaultdict(Counter)    # lingua dell'etimo -> quante volte la regola dei trasmessi concorda, sul banco
        for r in self.relazioni:
            if r['etimo'] not in gruppo_di:
                continue
            m = modo(r)
            modi[m] += 1
            if m not in BANCO_OMOGRAFI and not (m in ('difetto', 'forme') and generica(r['etimo'])):
                continue                # un omografo dichiarato senza pagina, o scelto dalle forme o dalla radice
            if m not in BANCO_OMOGRAFI:
                self.stat['omografi_citazioni_generiche'] += 1
            d = scelta_derivati(r) if derivati else None
            g = scelta(r)
            s_ = scelta_sensi(r)
            if s_ is not None and gruppo_sensi(r).startswith('trasmessi') and una_parola_sola(r['etimo']):
                self.stat['omografi_trasmessi_di_una_parola_sola'] += 1
                s_ = None
            c = scelta_campo(r) if g is None else None
            proposte = [(x, n) for x, n in ((d, 'derivati'), (g, 'glossa'), (s_, gruppo_sensi(r)), (c, 'campo'))
                        if x is not None]
            if m in BANCO_OMOGRAFI:
                for x, n in proposte:
                    self.stat[f'omografi_{n}_concorde' if x == r['etimo'] else f'omografi_{n}_discorde'] += 1
                    if n.startswith('trasmessi'):
                        trasmessi[self.lessemi[r['etimo']]['lingua']][x == r['etimo']] += 1
                        if x != r['etimo']:
                            print(f"  omografo per {n}, discorde sul banco: {r['esito']} < {r['etimo']}, non {x}", file=sys.stderr)
            elif proposte:
                if d is not None:
                    self.stat['omografi_derivati_decidono'] += 1
                cambi.append((r, proposte))
        for m, n in modi.items():
            self.stat[f'omografi_scelti_{m}'] = n
        self.stat['omografi_banco_pulito'] = sum(modi[m] for m in BANCO_OMOGRAFI)
        vale = {}
        for regola, soglia in (('derivati', OMOGRAFI_PER_DERIVATI), ('glossa', OMOGRAFI_PER_GLOSSA), ('campo', OMOGRAFI_PER_CAMPO),
                               ('sensi_altre', OMOGRAFI_PER_DERIVATO), ('sensi_en', OMOGRAFI_PER_DERIVATO),
                               ('trasmessi_altre', OMOGRAFI_PER_TRASMESSO), ('trasmessi_en', OMOGRAFI_PER_TRASMESSO)):
            prove = self.stat[f'omografi_{regola}_concorde'] + self.stat[f'omografi_{regola}_discorde']
            vale[regola] = prove >= soglia[0] and self.stat[f'omografi_{regola}_concorde'] >= soglia[1] * prove
        misurata = dict(vale)
        if 'en' in OMOGRAFI_PER_DERIVATO_SPENTA:
            vale['sensi_en'] = False    # spenta in inglese: si misura e basta
        for r, proposte in cambi:
            # decide la prima regola che vale; quelle in attesa si contano, con qualche esempio nel registro
            for x, n in proposte:
                if x != r['etimo'] and self.stat[f'omografi_{n}_esempi'] < 30:
                    self.stat[f'omografi_{n}_esempi'] += 1
                    g_ = self.glossa_arco.get((r['esito'], r['etimo']))
                    print(f"  omografo per {n} ({'vale' if vale[n] else 'in attesa'}): {r['esito']} < {r['etimo']} → {x}"
                          + (f" («{g_}»)" if g_ else ''), file=sys.stderr)
            decisa = next(((x, n) for x, n in proposte if vale[n] and not (
                n.startswith('sensi') and base_lingua(self.lessemi[r['etimo']]['lingua']) in OMOGRAFI_PER_DERIVATO_SPENTA)), None)
            if decisa is None:
                for x, n in proposte:
                    self.stat[f'omografi_{n}_in_attesa'] += x != r['etimo']
                continue
            x, n = decisa
            if x == r['etimo']:
                self.stat[f'omografi_{n}_confermati'] += 1
                continue
            self.stat[f'omografi_{n}_precisati'] += 1
            self.glossa_arco[(r['esito'], x)] = self.glossa_arco.get((r['esito'], r['etimo']))
            self.scelta_omografo[(r['esito'], x)] = n
            r['etimo'] = x

        nomi = {'sensi_altre': 'sensi del derivato (altre lingue)', 'sensi_en': 'sensi del derivato (inglese)',
                'trasmessi_altre': 'sensi della parola ereditata o presa in prestito (altre lingue)',
                'trasmessi_en': 'sensi della parola ereditata o presa in prestito (dall\'inglese)'}

        def misura(n):
            c_, d_ = self.stat[f'omografi_{n}_concorde'], self.stat[f'omografi_{n}_discorde']
            stato = 'vale' if vale[n] else 'spenta, la misura passerebbe' if misurata[n] else 'spenta' if n == 'sensi_en' \
                and 'en' in OMOGRAFI_PER_DERIVATO_SPENTA else 'ferma'
            return f"{nomi.get(n, n)} {c_} su {c_ + d_}" + (f" ({100 * c_ / (c_ + d_):.0f}%)" if c_ + d_ else '') + \
                f", {stato}, precisati {self.stat[f'omografi_{n}_precisati']}, in attesa {self.stat[f'omografi_{n}_in_attesa']}"
        print(f"  omografi delle parole: banco pulito {self.stat['omografi_banco_pulito']} archi "
              f"(identificativo {modi['identificativo']}, numero {modi['numero']}); scelte {dict(modi)}; citazioni generiche "
              f"{self.stat['omografi_citazioni_generiche']}, decise dai derivati {self.stat['omografi_derivati_decidono']}; "
              + '; '.join(misura(n) for n in ('derivati', 'glossa', 'sensi_altre', 'sensi_en', 'trasmessi_altre',
                                              'trasmessi_en', 'campo')), file=sys.stderr)
        if trasmessi:
            print('  omografi per i sensi della parola ereditata o presa in prestito, concordi sul banco per lingua dell\'etimo: '
                  + ', '.join(f'{l} {c[True]} su {c[True] + c[False]}' for l, c in sorted(
                      trasmessi.items(), key=lambda x: (-sum(x[1].values()), x[0]))[:20]), file=sys.stderr)

    def togli_archi_impossibili(self):
        """Ultimo controllo su tutti gli archi (arco_impossibile): quelli che non possono stare escono, e con loro le
        ipotesi rimaste senza archi; un'alternativa, se c'è, viene promossa alla scrittura."""
        via = set()
        for r in self.relazioni:
            if r['tipo'] == 'variante' and r['ipotesi'].endswith('#wikt-variante'):
                continue                    # due grafie della stessa radice (unisci_varianti): non è un etimo
            motivo = self.arco_impossibile(r['etimo'], r['esito'])
            if motivo:
                via.add(id(r))
                self.stat[f'archi_tolti_{motivo}'] += 1
        if not via:
            return
        prima = Counter(r['ipotesi'] for r in self.relazioni)
        self.relazioni = [r for r in self.relazioni if id(r) not in via]
        dopo = Counter(r['ipotesi'] for r in self.relazioni)
        tolte = {h['chiave'] for h in self.ipotesi.values() if prima[h['chiave']] and not dopo[h['chiave']]}
        self.ipotesi = {k: h for k, h in self.ipotesi.items() if h['chiave'] not in tolte}
        self.stat['ipotesi_tolte_archi_impossibili'] += len(tolte)

    # ---- elementi di composizione: un composto con due radici ----
    def elementi_di_composizione(self):
        """Un affisso che viene da una parola lessicale (radio- < radius, bio- < βίος, -metro < μέτρον, -fico < faciō, -φόρος <
        φέρω) è un elemento di composizione: la parola che lo usa (radioattivo = radio- + attivo) ne è un composto, e sta
        anche nella sua famiglia. Il parser la legava solo alla base, con l'affisso come nota; qui si aggiunge il secondo
        etimo. Non i suffissi diventati grammaticali (-mente, -ly), non gli affissi che vengono da un altro affisso o da
        una forma ricostruita, e solo se l'elemento comincia con lo stesso suono della parola (-ulentus non viene da
        frustum, come dice un legame sbagliato nei dati)."""
        accolte = {h['esito']: h['chiave'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        primo = {}
        for r in self.relazioni:
            if r['ordine'] == 1 and accolte.get(r['esito']) == r['ipotesi']:
                primo.setdefault(r['esito'], r['etimo'])

        def suono(lemma, translit):
            t = norm(translit or lemma).lstrip('-')
            for a_, b_ in (('ch', 'k'), ('kh', 'k'), ('ph', 'f'), ('th', 't'), ('c', 'k'), ('y', 'u')):
                t = t.replace(a_, b_)
            return t[:1]
        buoni = {}
        for k, l in self.lessemi.items():
            if not e_affisso(l['lemma']) or norm(l['lemma']) in ELEMENTI_GRAMMATICALI or k not in primo:
                continue
            e = self.lessemi.get(primo[k])
            if not e or e['ricostruito'] or e_affisso(e['lemma']) or e.get('pos') not in POS_LESSICALI:
                continue
            if suono(l['lemma'], None) != suono(e['lemma'], e.get('translit') or (translit_grc(e['lemma']) if base_lingua(e['lingua']) == 'grc' else None)):
                continue
            buoni[k] = primo[k]
        per_ipotesi = defaultdict(list)
        for r in self.relazioni:
            per_ipotesi[r['ipotesi']].append(r)
        nuovi = []
        for r in self.relazioni:
            if not r.get('affisso') or accolte.get(r['esito']) != r['ipotesi']:
                continue
            lingua = self.lessemi[r['esito']]['lingua'] if r['esito'] in self.lessemi else None
            for a in r['affisso'].split():
                ka = chiave(lingua, a) if lingua else None
                if ka not in buoni or ka == r['esito'] or any(x['etimo'] == ka for x in per_ipotesi[r['ipotesi']] + nuovi):
                    continue
                ordine = max(x['ordine'] for x in per_ipotesi[r['ipotesi']]) + 1 + sum(1 for x in nuovi if x['ipotesi'] == r['ipotesi'])
                nuovi.append({'chiave': f"{r['ipotesi']}#el{ordine}", 'ipotesi': r['ipotesi'], 'etimo': ka, 'esito': r['esito'],
                              'tipo': 'composizione', 'ordine': ordine, 'affisso': None, 'conf': r['conf'], 'forma': None})
        self.relazioni.extend(nuovi)
        self.stat['elementi_di_composizione'] = len(buoni)
        self.stat['composti_con_un_elemento'] = len(nuovi)

    # ---- ricostruzioni alternative: due grafie della stessa forma stanno in una famiglia sola ----
    def unisci_varianti(self):
        """Wiktionary scrive a volte la stessa radice in due modi, e le parole si dividono tra le due pagine: give dichiara
        *gʰebʰ-, habeō *gʰeh₁bʰ-. Quando una pagina ricostruita dice che un'altra forma ne è una ricostruzione alternativa
        (filtra.py, VARIANTI), la variante si lega alla forma principale con un passaggio «variante», e le due famiglie
        diventano una. È un dato di Wiktionary, non una somiglianza di grafia (*ker- e *ḱer- restano due radici). Solo tra
        voci che ci sono già, nella stessa lingua, per una variante senza etimo e con una sola forma principale; se le due
        pagine si citano a vicenda è principale quella con più parole sotto."""
        accolte = {h['esito'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        figli = Counter(r['etimo'] for r in self.relazioni)
        coppie = set()
        for lingua, idx in self.chiusura.items():
            for v, p in idx.get('varianti', ()):
                lc = 'la-vul' if lingua == 'la' and self.chiave_di('la-vul', '*' + v) in self.lessemi else lingua
                kv, kp = self.chiave_di(lc, '*' + v), self.chiave_di(lc, '*' + p)
                if kv != kp and kv in self.lessemi and kp in self.lessemi:
                    coppie.add((kv, kp))
        rango = lambda k: (figli[k], k)
        principali = defaultdict(set)
        for kv, kp in coppie:
            if (kp, kv) in coppie and rango(kp) < rango(kv):
                continue                                     # si citano a vicenda: vince quella con più parole sotto
            principali[kv].add(kp)
        for kv, kps in sorted(principali.items()):
            if len(kps) > 1:
                self.stat['varianti_con_più_principali'] += 1
                continue
            if kv in accolte:
                self.stat['varianti_con_un_etimo'] += 1
                continue
            kp = next(iter(kps))
            kh = kv + '#wikt-variante'
            self.ipotesi[kh] = {'chiave': kh, 'esito': kv, 'etichetta': 'Wiktionary (ricostruzione alternativa)',
                                'stato': 'accolta', 'confidenza': 3, 'origine': 'etimo', 'nota': None}
            self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': kp, 'esito': kv, 'tipo': 'variante',
                                   'ordine': 1, 'affisso': None, 'conf': 3, 'forma': None})
            self.stat['varianti_unite'] += 1

    # ---- radici dichiarate: la catena si chiude in cima con un legame indeterminato ----
    def chiudi_su_radici(self):
        """Una cima senza etimo si lega alla radice che dichiarano le parole che ci arrivano, con tre cautele:
        la radice di una parola che sta a metà della catena non va in cima (quintal dichiara la radice araba di qinṭār,
        non quella di centum); una forma ricostruita non deriva dalla radice di una lingua attestata (*ḱm̥tóm non viene
        dall'arabo); una cima grande non si lega per il voto di una parola sola che le sta sotto, perché quasi sempre
        è un composto che dichiara la radice dell'altro suo elemento (immaterial per *méh₂tēr, omicidio per *ǵʰmṓ).
        Vale però il voto del figlio immediato con un solo etimo (vincio < *wi-n-k-), e la radice che la pagina di chi
        vota scrive subito dopo la cima («*dʰh₂bʰ-ró-s, from *dʰh₂ebʰ-»). Una forma che le parole dichiarano come radice è
        una cima (*ob-). La radice dichiarata che non va in cima resta un'alternativa della prima pagina incerta della
        catena (radici_come_alternative), e le co-forme rimaste alternative la prendono con la catena accolta
        (co_forme_sulla_radice)."""
        # le ipotesi principali con certezza 2 sono già accolte (accogli_principali): exemplum = ex + emō, *ǵr̥h₂nóm <
        # *ǵerh₂- non prendono la radice dichiarata al posto della loro etimologia. Un'accolta senza archi («origine ignota»
        # con le proposte alternative, secus) non è un etimo: la radice dichiarata può scegliere una delle proposte
        con_archi = {r['ipotesi'] for r in self.relazioni}
        accolte, vuote, altre, senza_archi = {}, {}, defaultdict(list), defaultdict(list)
        for kk, h in self.ipotesi.items():
            if h['chiave'] not in con_archi:
                senza_archi[h['esito']].append(kk)
            if h['stato'] == 'accolta':
                if h['chiave'] in con_archi:
                    accolte[h['esito']] = h['chiave']
                else:
                    vuote[h['esito']] = kk
            elif h['chiave'] in con_archi and '#wikt-alt' not in h['chiave']:
                # (non i voti di altre pagine su una forma intermedia, #wikt-alt: non sono teorie della sua pagina)
                altre[h['esito']].append(h)
        primo_etimo = {}
        archi_di, archi_per_ipotesi = defaultdict(list), defaultdict(list)
        for r in self.relazioni:
            if r['ordine'] == 1 and accolte.get(r['esito']) == r['ipotesi']:
                primo_etimo.setdefault(r['esito'], r['etimo'])
            archi_di[r['ipotesi']].append(r['etimo'])
            archi_per_ipotesi[r['ipotesi']].append(r)
        per_chiave = {h['chiave']: h for h in self.ipotesi.values()}   # self.ipotesi ha per chiave anche l'esito
        memo = {}

        def portata(h):
            """Gli etimi di un'ipotesi e le catene accolte che salgono da loro, senza identificativo: una teoria che arriva
            alla radice anche in fondo alla sua catena (*jak-i- < *(H)ih₁-k-(i-) < …)."""
            out = set()
            for x in archi_di.get(h['chiave'], ()):
                visti = set()
                while x and x not in visti:
                    visti.add(x)
                    out.add(x.split('@', 1)[0])
                    x = primo_etimo.get(x)
            return out

        def cima_di(k):
            cam, x = [], k
            while x in primo_etimo and x not in memo and x not in cam:
                cam.append(x)
                x = primo_etimo[x]
            top = memo.get(x, x)
            for y in cam:
                memo[y] = top
            return top

        def forma_nel_testo(k):
            l = self.lessemi[k]
            return ('*' if l['ricostruito'] else '') + l['lemma']

        def nel_testo(forma, testo):
            # la forma intera: «*der-» non è dentro «*derḱ-»
            return re.search(re.escape(forma) + r'(?![\w\u0300-\u036f₀-₉ʰʷ])', testo)

        def nota_di(parola):
            return (per_chiave.get(accolte.get(parola, '')) or {}).get('nota') or ''

        def detta_dopo_la_cima(forma, dopo):
            # il testo subito dopo la cima, senza glosse tra parentesi, nella stessa frase: la radice entro un'ottantina
            # di caratteri, dopo un connettore di derivazione e senza un confronto («*polh₁ús (“much”), o-grade
            # derivative of the root *pleh₁-», «*dʰh₂bʰ-ró-s, from *dʰh₂ebʰ-»)
            tratto = re.split(r'[.;]\s', re.sub(r'\([^()]*\)', ' ', dopo), maxsplit=1)[0][:120]
            m_r = nel_testo(forma, tratto)
            if not m_r or m_r.start() > 80:
                return False
            prima_r = tratto[:m_r.start()]
            return bool(re.search(r'\b(?:from|deriv\w*|root)\b', prima_r, re.I)) and not CONFRONTO.search(prima_r) \
                and not INTERROMPE.search(prima_r)
        sotto = Counter(cima_di(k) for k in primo_etimo)     # quante parole salgono fino a ogni cima
        voti, diretti = defaultdict(Counter), defaultdict(Counter)
        # le forme che le parole dichiarano come radice ({{root|sla-pro|sla-pro|*ob-}}): sono cime anche fuori dalle
        # protolingue con radici, e non prendono la radice di un'altra parola (*ob- < *delh₁- per il voto di *odolěti)
        dichiarate = {r for _, r in self.radici} | {r.split('@', 1)[0] for _, r in self.radici}
        chi_dichiara = defaultdict(set)                # radice → le voci la cui pagina la dichiara
        for p_, r_ in self.radici:
            chi_dichiara[r_].add(p_)
        scartate, chi_vota = [], defaultdict(list)     # le radici che non vanno in cima: forse restano alternative
        note_voti = defaultdict(list)                  # cima → il testo che le pagine di chi vota scrivono dopo di lei
        for parola, radice in sorted(self.radici):     # in ordine: un insieme cambia ordine da un giro all'altro
            cima, visti, cammino = parola, {parola}, [parola]
            while cima in primo_etimo and primo_etimo[cima] not in visti:
                cima = primo_etimo[cima]
                visti.add(cima)
                cammino.append(cima)
            if radice in visti or cima == radice:
                self.stat['radici_gia_raggiunte'] += 1
                continue
            if visti & self.formazioni_ambigue and cima != parola:
                # Εὔβοια dichiara *h₁es- per il prefisso εὐ-, ma la catena sale per βοῦς: la radice non va in cima
                self.stat['radici_ambigue_non_attaccate'] += 1
                scartate.append((parola, radice, cammino))
                continue
            if cima in accolte:
                continue                        # «accolte» ha già tutti gli esiti delle ipotesi accolte: niente ripassi
            if cima in vuote and not altre.get(cima) and not self.ipotesi.get(vuote[cima], {}).get('svuotata'):
                continue                        # origine ignota senza proposte: resta ignota
            erede = cima in dichiarate and forma_ricostruita(self.lessemi[cima]) != 'radice' \
                and cima_erede_della_radice(self.lessemi[cima], self.lessemi[radice])
            if erede:
                self.stat['cime_dichiarate_eredi_della_radice'] += 1
            if forma_ricostruita(self.lessemi[cima]) == 'radice' or (cima in dichiarate and not erede):
                lc, lr_ = self.lessemi[cima], self.lessemi[radice]
                if cima != parola and cima not in self.lette and cima not in self.ipotesi and lc['ricostruito'] \
                        and lr_['ricostruito'] and lc['lingua'] == lr_['lingua'] \
                        and re.search(re.escape(forma_nel_testo(cima)) + r'(?![\w\u0300-\u036f₀-₉ʰʷ])[^.;]{0,60}?\bvariant\s+of\s+'
                                      + re.escape(forma_nel_testo(radice)) + r'(?![\w\u0300-\u036f₀-₉ʰʷ])', nota_di(parola)):
                    # la radice senza pagina che il testo dice variante della radice dichiarata: «*terbʰ-, which appears
                    # to be a variant of *terp-» (*terba). La variante si lega alla radice, come le ricostruzioni
                    # alternative di unisci_varianti(), con certezza 2
                    kh = cima + '#wikt-variante'
                    self.ipotesi[kh] = {'chiave': kh, 'esito': cima, 'etichetta': 'Wiktionary (variante dichiarata)',
                                        'stato': 'accolta', 'confidenza': 2, 'origine': 'etimo', 'nota': None}
                    self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': radice, 'esito': cima, 'tipo': 'variante',
                                           'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
                    accolte[cima] = kh
                    self.stat['radici_varianti_dichiarate_nel_testo'] += 1
                    continue
                if forma_ricostruita(lc) == 'radice':
                    self.stat['radici_dichiarate_in_conflitto'] += 1   # una radice non discende da un'altra radice
                else:
                    self.stat['cime_dichiarate_come_radici'] += 1      # la cima è la radice che altre parole dichiarano
                scartate.append((parola, radice, cammino))
                continue
            lr = self.lessemi[radice]['lingua']
            if lr != self.lessemi[cima]['lingua'] and any(self.lessemi[x]['lingua'] == lr for x in visti if x != cima):
                self.stat['radici_di_una_parola_intermedia'] += 1
                scartate.append((parola, radice, cammino))
                continue
            if self.lessemi[cima]['ricostruito'] and not self.lessemi[radice]['ricostruito']:
                self.stat['radici_attestate_per_forme_ricostruite'] += 1
                continue
            voti[cima][radice] += 1
            chi_vota[(cima, radice)].append((parola, cammino))
            # la pagina di chi vota scrive la cima e dopo di lei la radice («*dʰh₂bʰ-ró-s, from *dʰh₂ebʰ-», *faβros; «a
            # derivative of *tm̥-ne-h₁-ti, a nasal-infix from *temh₁-», temnō): il passo cima → radice è suo
            if cima != parola:
                nota, fc = nota_di(parola), forma_nel_testo(cima)
                m_c = nel_testo(fc, nota) if nota else None
                if m_c:
                    note_voti[cima].append(nota[m_c.end():])
            if parola == cima or (primo_etimo.get(parola) == cima and parola not in self.formazioni_ambigue
                                  and len(archi_per_ipotesi.get(accolte.get(parola), ())) == 1):
                # anche il figlio immediato con un solo etimo (vincio < *wi-n-k-, «from the root *weyk-»): non è un
                # composto che dichiara la radice del suo altro elemento
                diretti[cima][radice] += 1
                if parola != cima:
                    self.stat['radici_votate_dal_figlio_immediato'] += 1
        for cima, conta in voti.items():
            if cima in accolte:
                continue        # il tema in cima a una teoria appena scelta ha già preso da lì la radice (*bʰólǵʰ-i-s)
            # *leǵ- e *leǵ-@gather sono la stessa radice: la forma generica conta per l'unica variante precisa
            for r in [r for r in conta if '@' in r]:
                generica = r.split('@', 1)[0]
                if generica in conta and sum(1 for x in conta if x.startswith(generica + '@')) == 1:
                    conta[r] += conta.pop(generica)
                    chi_vota[(cima, r)] += chi_vota.pop((cima, generica), [])
                    diretti[cima][r] += diretti[cima].pop(generica, 0)
            # una maggioranza chiara, o niente: audience dichiara *h₂ew- e *dʰeh₁- (audiō = «mettere nell'orecchio»),
            # e scegliere a caso tra le due ha dato ad audientia la radice di «porre»
            (radice, n1), *resto = conta.most_common()
            # la radice che la pagina di chi vota scrive subito dopo la cima vale da sola, se è una sola (πολύς: «*polh₁ús
            # …, o-grade derivative of the root *pleh₁-» decide tra *pelh₁- e *pleh₁-)
            # (solo il passo che segue la cima, nella stessa frase e con un connettore di derivazione, senza un confronto in
            # mezzo; e non contro una maggioranza: decide un pareggio o porta oltre la soglia della cima grande la radice
            # che è anche la più votata. «*kwikwaz. Compare Latin vīvus, from *gʷeyh₃-» non toglie *kwikwaz a *kʷek-)
            if n1 >= 2:
                # la stessa radice in una protolingua intermedia non è una rivale: *wardah «rose», con 516 parole, ha nove voti per
                # *Hwerdʰ- e cinque per iir-pro:*Hwardʰ-, che chi la dichiara dichiara insieme a lei
                resto = [(r, n) for r, n in resto if not (
                    self.lessemi[r]['ricostruito'] and discende_da(self.lessemi[r]['lingua'], self.lessemi[radice]['lingua'])
                    and len(chi_dichiara[r] & chi_dichiara[radice]) >= 0.8 * len(chi_dichiara[r]))]
            if resto and n1 < 2 * resto[0][1] and not altre.get(cima):
                # la radice che la pagina della cima dichiara da sé vale più di quella di una parola che le sta sotto (non:ver²
                # «case» < *wes- «dress», contro *wer- «heed» di nn:var), ma non sceglie tra le teorie della pagina (pullus)
                proprie = [r for r in conta if any(p_ == cima for p_, _ in chi_vota[(cima, r)])]
                if len(proprie) == 1:
                    radice, n1, resto = proprie[0], max(conta[proprie[0]], 2), []
                    self.stat['radici_della_pagina_della_cima'] += 1
            dette = sorted(r for r in conta if any(detta_dopo_la_cima(forma_nel_testo(r), n) for n in note_voti.get(cima, ())))
            if len(dette) == 1 and conta[dette[0]] == n1:
                radice, n1, resto = dette[0], max(n1, 2), []
                self.stat['radici_scritte_dopo_la_cima'] += 1
            elif len(dette) == 1:
                self.stat['radici_scritte_dopo_la_cima_contro_la_maggioranza'] += 1
            if resto and n1 < 2 * resto[0][1]:
                self.stat['radici_dichiarate_senza_maggioranza'] += 1
                scartate.extend((p_, r_, c_) for r_ in conta for p_, c_ in chi_vota[(cima, r_)])
                continue
            if n1 < 2 and not diretti[cima][radice] and sotto[cima] >= CIMA_GRANDE:
                self.stat['radici_con_un_solo_voto_lontano'] += 1
                scartate.extend((p_, radice, c_) for p_, c_ in chi_vota[(cima, radice)])
                continue
            # nella stessa lingua la cima ha la forma della sua radice: *dwóh₁ «due» non viene da *pel- «piegare»
            # (twofold), *úp non viene da *men- (i composti con mind). Il 17 novembre 2026 toglie 26 archi su circa 1.100:
            # una dozzina sbagliati, che trascinavano famiglie intere, e otto giusti ma piccoli (*téḱsneh₂ < *tetḱ-, metatesi).
            # Gli affissi no: -stasis < *steh₂-, -γένεια < *ǵenh₁- vengono da una parola, e il ripiego è quasi sempre giusto
            lc = self.lessemi[cima]
            if lc['ricostruito'] and lc['lingua'] == self.lessemi[radice]['lingua'] \
                    and not ha_la_forma_della_radice(lc['lemma'], self.lessemi[radice]['lemma']):
                self.stat['radici_senza_la_forma_della_cima'] += 1
                scartate.extend((p_, radice, c_) for p_, c_ in chi_vota[(cima, radice)])
                continue
            # una parola che ha la sua pagina e non dichiara una radice non la prende dai voti di poche parole lontane se non
            # ne ha la forma intera, laringali comprese: *h₁nómn̥ «nome» stava sotto *nem- per due voti (norvegese nomen,
            # pracrito 𑀡𑀸𑀫), con 1.704 parole, e *pótis «signore» sotto *peh₃- «bere» per πόσις «bevanda», con 859
            if lc['ricostruito'] and lc['lingua'] == self.lessemi[radice]['lingua'] and n1 < VOTI_SENZA_LA_FORMA \
                    and not diretti[cima][radice] and self.ha_pagina(cima, accento=False) \
                    and not ha_la_forma_intera(lc['lemma'], self.lessemi[radice]['lemma']):
                self.stat['radici_senza_la_forma_intera'] += 1
                print(f"    radice senza la forma intera: {cima} non < {radice} ({sotto[cima]} parole sotto; voti: "
                      f"{', '.join(sorted(p_ for p_, _ in chi_vota[(cima, radice)]))})", file=sys.stderr)
                scartate.extend((p_, radice, c_) for p_, c_ in chi_vota[(cima, radice)])
                continue
            # le teorie della pagina (le alternative): la radice dichiarata decide solo se coincide con una di loro, anche
            # in fondo alla sua catena, e allora si accoglie quella, con la sua catena e certezza al massimo 2 (secus <
            # *sekʷ-, «Perhaps: * From *sekʷ- … * Others refer it to …»). Se coincide con la prima teoria, scritta solo a
            # parole (iacio: «From *(H)yeh₁-. … Schrijver and De Vaan, however, derive the term from *jak-i-»), vale il
            # ripiego e la seconda resta alternativa; se non coincide con nessuna, nessuna scelta
            generica = radice.split('@', 1)[0]
            prima = self.prima_teoria.get(cima) or ''
            lr_ = self.lessemi[radice]

            def tema_della_radice(h):
                # la cima della teoria è un tema della radice, senza etimo suo: *siuniz < *sekʷ-ní- (< *sekʷ-); una forma
                # ricostruita della lingua della radice, con un trattino interno e la forma della radice
                for x in archi_di.get(h['chiave'], ()):
                    top = cima_di(x)
                    lt = self.lessemi.get(top) or {}
                    if lt.get('ricostruito') and lt.get('lingua') == lr_['lingua'] and '-' in lt['lemma'].strip('-') \
                            and top.split('@', 1)[0] != generica and top not in accolte \
                            and ha_la_forma_della_radice(lt['lemma'], lr_['lemma']):
                        return top
                return None
            colpite = [h for h in altre.get(cima, ()) if generica in portata(h) or tema_della_radice(h)]
            # la teoria principale scritta solo a parole («From Proto-Indo-European *lewg-. Alternatively from *dluk-s-u-»,
            # luxus²; smidgen) o non letta: la radice dichiarata è il suo ripiego, come se fosse la prima teoria, e le
            # altre restano alternative. Non se la pagina dice solo che l'origine è ignota, né con le proposte elencate
            # alla pari (iuxta: nessuna teoria è la principale)
            nota_p = (self.ipotesi.get(cima) or {}).get('nota') or ''
            ripiego_p = not colpite and bool(altre.get(cima)) and (cima + '#wikt') not in con_archi \
                and cima not in self.proposte_alla_pari
            if ripiego_p and re.match(r'^\W*(?:(?:of\s+)?unknown(?:\s+origin)?|origin\s+unknown)\b', nota_p, re.I):
                # la pagina comincia dicendo l'origine ignota («Of unknown origin. Perhaps related to … Alternatively
                # borrowed from Etruscan …», fulmen): la radice dichiarata non prende il posto dell'origine ignota
                ripiego_p = False
                self.stat['radici_ripiego_negato_origine_ignota'] += 1
            if ripiego_p:
                # né se la principale, scritta a parole prima della prima alternativa, nomina un altro etimo ricostruito
                # («Disputed. From *bʰeh₂- …, through an unattested noun. Alternatively … from *dluk-s-u-»: *lewg- non è
                # in nessuna teoria); un tema della radice (la sua forma) o la radice in un'altra notazione sì
                testa_p = re.split(r'\b(?:alternatively|another|others?|or\s+(?:else|perhaps|possibly|maybe|from))\b',
                                   nota_p, maxsplit=1, flags=re.I)[0]
                if any(not ha_la_forma_della_radice(f, lr_['lemma'])
                       for f in re.findall(r'(?<=[ (“"])\*([^\s,;.()“”"]+)', testa_p)):
                    ripiego_p = False
                    self.stat['radici_ripiego_negato_da_un_altro_etimo'] += 1
            if colpite or altre.get(cima) and not ('*' + lr_['lemma'] in prima and lr_['ricostruito']):
                if not colpite and not ripiego_p:
                    self.stat['radici_fuori_dalle_teorie'] += 1
                    scartate.extend((p_, radice, c_) for p_, c_ in chi_vota[(cima, radice)])
                    continue
            tutte = len(colpite) > 1 and len(colpite) == len(altre.get(cima, ())) \
                and not any(h['chiave'].endswith('#wikt') for h in colpite)
            if tutte:
                # tutte le teorie, nessuna principale, arrivano alla radice dichiarata (accubito: ad- + cubitō o ad- +
                # cubitum + -ō): scegliere sarebbe a caso, e la radice comune è il ripiego, con le teorie alternative
                self.stat['radici_comuni_a_tutte_le_teorie'] += 1
            elif colpite or altre.get(cima) and not ripiego_p and not ('*' + lr_['lemma'] in prima and lr_['ricostruito']):
                scelta = sorted(colpite, key=lambda h: (not h['chiave'].endswith('#wikt'), -h['confidenza']))[0]
                scelta['stato'], scelta['confidenza'] = 'accolta', min(scelta['confidenza'], 2)
                tema = tema_della_radice(scelta) if generica not in portata(scelta) else None
                if tema and tema + '#wikt-radice' not in self.ipotesi:
                    # il tema in cima alla teoria scelta prende la radice: *siuniz < *sekʷ-ní- < *sekʷ-@see
                    kt = tema + '#wikt-radice'
                    self.ipotesi[kt] = {'chiave': kt, 'esito': tema, 'etichetta': 'Wiktionary (radice dichiarata)', 'stato': 'accolta',
                                        'confidenza': 2, 'origine': 'etimo', 'nota': None}
                    self.relazioni.append({'chiave': kt + '#0', 'ipotesi': kt, 'etimo': radice, 'esito': tema, 'tipo': 'generico',
                                           'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
                    primo_etimo[tema], accolte[tema] = radice, kt
                    self.stat['temi_legati_alla_radice_della_teoria'] += 1
                if '@' in radice:
                    # l'arco della teoria sul nodo generico va alla radice precisa che le parole dichiarano (Μοῦσα <
                    # *men-@think, non *men-)
                    # (dall'indice: scorrere tutti i passaggi per ogni cima era quadratico)
                    for r in archi_per_ipotesi.get(scelta['chiave'], ()):
                        if r['etimo'] == generica:
                            r['etimo'] = radice
                # l'«origine ignota» senza archi lascia il posto alla teoria scelta, con la sua nota
                for kk in senza_archi.get(cima, ()):
                    if kk in self.ipotesi:
                        scelta['nota'] = scelta.get('nota') or self.ipotesi[kk].get('nota')
                        del self.ipotesi[kk]
                self.stat['radici_che_scelgono_una_teoria'] += 1
                continue
            if prima:
                self.stat['radici_della_prima_teoria'] += 1
            nota = None
            if ripiego_p and cima not in vuote and cima in self.ipotesi and self.ipotesi[cima]['chiave'] not in con_archi:
                # la principale senza archi lascia il posto alla radice, con la sua nota
                nota = self.ipotesi.pop(cima).get('nota')
                self.stat['radici_ripiego_della_teoria_a_parole'] += 1
            elif ripiego_p:
                self.stat['radici_ripiego_della_teoria_a_parole'] += 1
            if cima in vuote:
                # un'accolta rimasta vuota (per un ciclo, o l'«origine ignota» delle teorie) lascia il posto alla radice,
                # con la sua nota
                nota = self.ipotesi[vuote[cima]].get('nota')
                del self.ipotesi[vuote[cima]]
            kh = cima + '#wikt-radice'
            self.ipotesi[kh] = {'chiave': kh, 'esito': cima, 'etichetta': 'Wiktionary (radice dichiarata)', 'stato': 'accolta',
                                'confidenza': 2, 'origine': 'etimo', 'nota': nota}
            self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': radice, 'esito': cima, 'tipo': 'generico',
                                   'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
            self.stat['catene_chiuse_su_radice'] += 1
        self.radici_come_alternative(scartate, accolte, altre, portata, primo_etimo, per_chiave, archi_per_ipotesi)
        self.co_forme_sulla_radice()

    def radici_come_alternative(self, scartate, accolte, altre, portata, primo_etimo, per_chiave, archi_per_ipotesi):
        """Una radice dichiarata che la catena accolta non raggiunge e che non può andare in cima (la cima è un'altra
        radice, una forma senza la sua forma, una cima grande con un voto solo, nessuna maggioranza) resta un'alternativa
        della prima pagina incerta della catena (accolta con certezza al massimo 2), se quella pagina, o la pagina che la
        dichiara, la nomina: λάσιος «Perhaps from *welH- … or *h₂welh₁-», 𒌓𒋻 «Kloekhorst derives it instead from
        *weth₂-», *dungō «Often cited … from *dʰengʰ-». Prima di accogli_principali la radice prendeva il posto
        dell'ipotesi incerta; ora l'ipotesi resta accolta e la radice le sta accanto, con la sua certezza e al massimo 2.
        Una teoria alternativa che si ferma su una forma con la forma della radice (*h₁worseye- < *h₁wers-, οὐρανός)
        prende lì la radice, come una cima."""
        confine = r'(?![\w\u0300-\u036f₀-₉ʰʷ])'

        def nomina(testo, radice):
            g = self.lessemi[radice]['lemma'].split('@', 1)[0]
            if not testo:
                return False
            if re.search(re.escape(g) + confine, testo):
                return True
            if not self.lessemi[radice]['ricostruito']:
                return False
            # la stessa radice in un'altra notazione: *tewH- e *tewh₂-, *bʰelg- e *bʰelǵ-
            sr = scheletro(g)
            return any(f.endswith('-') and scheletro(f) == sr for f in re.findall(r'\*[^\s,;.()“”"]+', testo))

        def nota(k):
            return (per_chiave.get(k + '#wikt') or {}).get('nota') or ''
        fatte, n_alt = set(), Counter()
        for parola, radice, cammino in scartate:
            x_inc = None
            for x in cammino:
                hk = accolte.get(x)
                if hk is None:
                    if altre.get(x) and x in self.lette:
                        x_inc = x               # origine ignota con le proposte alternative (pullus, «two etymologies»)
                    break
                h = per_chiave.get(hk) or {}
                if h.get('confidenza', 3) <= 2 and hk == x + '#wikt' and x in self.lette:
                    x_inc = x
                    break
            if x_inc is None or (x_inc, radice) in fatte:
                continue
            g_ = re.escape(self.lessemi[radice]['lemma'].split('@', 1)[0])
            if x_inc in self.formazioni_ambigue and not re.search(r'\b(?:or|alternatively)\b[^.;]*?' + g_, nota(x_inc)):
                # in un composto la radice dichiarata è quasi sempre quella di un elemento (Εὔβοια, *h₁es- per εὐ-):
                # vale solo se il testo la propone come un'altra ipotesi («or perhaps a separate derivation from *wreyt-»)
                continue
            lettere = self.lessemi[radice]['lemma'].split()
            if len(lettere) >= 2 and all(len(c) == 1 for c in lettere):
                # una radice semitica non si scrive nel testo: vale se le sue consonanti stanno, in ordine, nella parola
                # (نغمة e ن غ م, dichiarata da नग़मा), e la parola è della lingua della radice
                it_ = iter(self.lessemi[x_inc]['lemma'])
                if self.lessemi[x_inc]['lingua'] != self.lessemi[radice]['lingua'] or not all(c in it_ for c in lettere):
                    continue
            elif x_inc == parola and parola in self.lette and not nomina(nota(x_inc), radice):
                # la pagina incerta dichiara lei la radice ({{root}}), anche senza scriverla: è la sua altra ipotesi (en:bee²
                # «from been … *bōniz» con la radice *bʰeh₂-@speak; roa-opt:cheirar < flagrō con *bʰreHg-, la radice di fragrō)
                self.stat['radici_alternative_della_pagina_stessa'] += 1
            elif not (nomina(nota(x_inc), radice) or nomina(nota(parola), radice)):
                self.stat['radici_alternative_non_nominate'] += 1
                continue
            generica = radice.split('@', 1)[0]
            teorie = ([per_chiave[accolte[x_inc]]] if x_inc in accolte else []) + list(altre.get(x_inc, ()))
            if any(generica in portata(h) for h in teorie):
                continue
            fatte.add((x_inc, radice))
            # una teoria alternativa che si ferma su una forma con la forma della radice la prende in cima
            preso = False
            for h in altre.get(x_inc, ()):
                for r in archi_per_ipotesi.get(h['chiave'], ()):
                    t, visti = r['etimo'], set()
                    while t in primo_etimo and t not in visti:
                        visti.add(t)
                        t = primo_etimo[t]
                    lt = self.lessemi.get(t) or {}
                    if t in accolte or forma_ricostruita(lt) == 'radice' or not lt.get('ricostruito') \
                            or lt.get('lingua') != self.lessemi[radice]['lingua'] \
                            or not ha_la_forma_della_radice(lt['lemma'], self.lessemi[radice]['lemma']) or self.arco_impossibile(radice, t):
                        continue
                    kh = t + '#wikt-radice'
                    if kh not in self.ipotesi:
                        self.ipotesi[kh] = {'chiave': kh, 'esito': t, 'etichetta': 'Wiktionary (radice dichiarata)', 'stato': 'accolta',
                                            'confidenza': 2, 'origine': 'etimo', 'nota': None}
                        self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': radice, 'esito': t, 'tipo': 'generico',
                                               'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
                        accolte[t] = kh
                        self.stat['radici_in_cima_a_una_teoria'] += 1
                    preso = True
            if preso or self.arco_impossibile(radice, x_inc):
                continue
            n_alt[x_inc] += 1
            kh = f'{x_inc}#wikt-radice-alt{n_alt[x_inc]}'
            conf = min(2, per_chiave[accolte[x_inc]]['confidenza']) if x_inc in accolte else 1
            self.ipotesi[kh] = {'chiave': kh, 'esito': x_inc, 'etichetta': 'Wiktionary (radice dichiarata)', 'stato': 'alternativa',
                                'confidenza': conf, 'origine': 'etimo', 'nota': None}
            self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': radice, 'esito': x_inc, 'tipo': 'generico',
                                   'ordine': 1, 'affisso': None, 'conf': conf, 'forma': None})
            self.stat['radici_dichiarate_come_alternative'] += 1

    def co_forme_sulla_radice(self):
        """Le co-forme rimaste alternative su una forma intermedia: gmh:donern < donarōn (accolta) o thonarōn (alternativa,
        a pari voti). Una forma attestata della lingua dell'etimo accolto, senza ipotesi sue, prende la radice che la catena
        accolta raggiunge e che le parole sotto dichiarano (thonarōn < *(s)tenh₂-, gibūro < *bʰuH-), come quando era lei
        la cima. Solo se la catena accolta arriva già a quella radice: un'alternativa di un'altra famiglia non la prende.
        E solo una co-forma, con le consonanti dell'etimo accolto a meno della grafia (scheletro_grafico): un altro etimo
        votato da un'altra pagina (la:orca accanto a varcus, fro:baillier accanto a barer) resta senza la radice."""
        primo_ora, alt_di = {}, defaultdict(list)
        acc_ora = {h['esito']: h['chiave'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        for r in self.relazioni:
            if r['ordine'] != 1:
                continue
            if acc_ora.get(r['esito']) == r['ipotesi']:
                primo_ora.setdefault(r['esito'], r['etimo'])
            elif '#wikt-alt' in r['ipotesi']:
                alt_di[r['esito']].append(r['etimo'])
        if not alt_di:
            return
        con_ipotesi = {h['esito'] for h in self.ipotesi.values()}
        omografe = None                 # le basi delle voci omografe con un identificativo (i nodi generici)
        for parola, radice in self.radici:
            x, visti = parola, [parola]
            while x in primo_ora and primo_ora[x] not in visti:
                x = primo_ora[x]
                visti.append(x)
            if radice.split('@', 1)[0] not in {v.split('@', 1)[0] for v in visti}:
                continue
            for n_ in visti:
                m_ = primo_ora.get(n_)
                for y in alt_di.get(n_, ()):
                    if m_ and y not in con_ipotesi and y in self.lessemi and m_ in self.lessemi \
                            and self.lessemi[y]['lingua'] == self.lessemi[m_]['lingua'] \
                            and self.lessemi[y]['ricostruito'] == self.lessemi[m_]['ricostruito']:
                        # anche due forme ricostruite, se sono la stessa forma in un'altra notazione o con un altro accento
                        # (*bʰudʰros e *bʰudʰrós, *sh₂ey-tro-m e *sh₂ey-trom, *pl̥h₂-nó-s e *pleh₂-no-s): mai un'altra teoria
                        # (una laringale diversa, un segmento facoltativo: scheletro_notazione), mai una radice, il nodo di
                        # radici omografe o la radice stessa (*gʰebʰ- accanto a *gʰeh₁bʰ-: una radice è la cima della sua
                        # famiglia, e solo unisci_varianti() la lega a una variante che Wiktionary dichiara)
                        ricostruite = self.lessemi[y]['ricostruito']
                        if ricostruite:
                            if omografe is None:
                                omografe = {k.split('@', 1)[0] for k in self.lessemi if '@' in k}
                            if y.split('@', 1)[0] == radice.split('@', 1)[0] or y in omografe \
                                    or forma_ricostruita(self.lessemi[y]) == 'radice' or self.arco_impossibile(radice, y):
                                con_ipotesi.add(y)
                                self.stat['co_forme_ricostruite_radici_senza_radice'] += 1
                                continue
                        sch = scheletro_notazione if ricostruite else scheletro_grafico
                        if sch(self.lessemi[y]['lemma']) != sch(self.lessemi[m_]['lemma']):
                            # solo una co-forma, cioè un'altra grafia dell'etimo accolto: un altro etimo della stessa
                            # lingua (orca per varcus, baillier per barer) è un'altra teoria, non prende la radice
                            con_ipotesi.add(y)
                            self.stat['alternative_non_co_forme_senza_radice'] += 1
                            continue
                        kh = y + '#wikt-radice'
                        self.ipotesi[kh] = {'chiave': kh, 'esito': y, 'etichetta': 'Wiktionary (radice dichiarata)', 'stato': 'accolta',
                                            'confidenza': 2, 'origine': 'etimo', 'nota': None}
                        self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': radice, 'esito': y, 'tipo': 'generico',
                                               'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
                        con_ipotesi.add(y)
                        self.stat['co_forme_ricostruite_sulla_radice' if ricostruite else 'co_forme_alternative_sulla_radice'] += 1

    # ---- i discendenti dichiarati: l'albero, le parole nuove, le etimologie per chi non ne ha ----
    def archi_discendenti(self, percorsi):
        """Gli archi dell'albero dei discendenti (filtra.py con DISCENDENTI): genitore e figlio come voci del
        dizionario (None se la voce non c'è, o se ce n'è più d'una con quella forma), poi lingua, parola e segni del
        figlio. Un nodo senza parola è il nome di un ramo («Hellenic:»): ciò che gli sta sotto discende dal nodo che gli
        sta sopra. Un nodo segnato incerto o un calco non porta la discendenza, nemmeno ai nodi sotto di lui. Da una
        radice con omografe vale solo quella che la pagina dichiara con il suo identificativo, mai il nodo generico."""
        pagine = Counter()
        for l in self.lessemi.values():
            pagine[(l['lingua'], l['lemma'])] += 1

        def voce(lingua, parola, omografo=None):
            lingua = codice_lingua(lingua)
            parola = parola.strip()
            if not lingua or not parola:
                return None
            if lingua.endswith('-pro') and not parola.startswith('*'):
                parola = '*' + parola
            k = self.chiave_di(lingua, parola)
            base = k
            if omografo and omografo > 1:
                k = f'{k}:{omografo}'
            if base in self.con_ident:
                proprio = base + '@' + self.id_proprio[k] if omografo and k in self.id_proprio else None
                # una parola con omografi citati per identificativo (*bukъ «echo», *bukъ@beech): dopo l'unione la prima
                # etimologia della pagina è la voce senza identificativo; di una radice mai il nodo generico
                k = proprio if proprio in self.lessemi else base if omografo == 1 and self.identificativi_decisi \
                    and not base.endswith('-') else None
            l = self.lessemi.get(k)
            if not l or (not omografo and pagine[(l['lingua'], l['lemma'])] > 1):
                return None
            return k

        for lingua_pagina, percorso in percorsi:
            if not os.path.exists(percorso):
                continue
            corrente, pila = None, []
            for riga in open(percorso, encoding='utf-8'):
                c = riga.rstrip('\n').split('\t')
                if len(c) < 7:
                    continue
                omo = int(c[1].split('.')[0]) if c[1].split('.')[0].isdigit() else 1
                prof = int(c[3] or 1)
                if (c[0], c[1]) != corrente:
                    corrente = (c[0], c[1])
                    pila = [(0, voce(lingua_pagina, ('*' if c[2] and not c[0].startswith('*') else '') + c[0], omo))]
                while pila and pila[-1][0] >= prof:
                    pila.pop()
                if not pila:
                    continue
                genitore = pila[-1][1]
                segni = set(c[6].split(','))
                if not c[5].strip():
                    pila.append((prof, None if segni & {'unc', 'clq'} else genitore))
                    continue
                if segni & {'unc', 'clq'}:
                    pila.append((prof, None))
                    continue
                figlio = voce(c[4], c[5])
                pila.append((prof, figlio))
                yield genitore, figlio, c[4], c[5], segni

    def sole_varianti(self, lingua):
        """Le pagine di una lingua di chiusura che sono solo la grafia o la forma alternativa di un'altra parola
        («alternative form of cwic», «Glagolitic spelling of правъ») e non hanno un'etimologia loro: seminarle farebbe
        entrare ogni grafia come voce nuova."""
        idx = self.chiusura[lingua]
        if 'sole_varianti' not in idx:
            con_etimologia, varianti = set(idx['voci'].pagine) if hasattr(idx['voci'], 'pagine') else set(), set()
            if idx.get('file_glosse') and os.path.exists(idx['file_glosse']):
                for riga in open(idx['file_glosse'], encoding='utf-8'):
                    c = riga.rstrip('\n').split('\t')
                    if len(c) > 3 and SOLA_VARIANTE.match(c[3]):
                        varianti.add(nome_pagina(lingua, c[0]))
            idx['sole_varianti'] = varianti - con_etimologia
        return idx['sole_varianti']

    def togli_seminati_orfani(self):
        """Una parola entrata dall'albero dei discendenti che alla fine non ha né un'etimologia né una parola che ne
        deriva non collega niente: esce."""
        legate = {h['esito'] for h in self.ipotesi.values()} | {r['etimo'] for r in self.relazioni}
        via = {k for k in self.seminati if k in self.lessemi and k not in legate}
        self.togli(via, 'ipotesi_di_seminati_orfani')
        self.stat['discendenti_seminati_orfani'] = len(via)

    def semina_discendenti(self, percorsi, lingue):
        """Le parole che l'albero dichiara e il dizionario non ha entrano, se il loro genitore è una voce di una delle
        lingue date (i rami antichi: indoeuropeo, protoellenico, greco, protogermanico, protoslavo) e se hanno la loro
        pagina, come lemma e senza omografi, in una lingua di chiusura: la pagina si legge poi con chiudi(), e vale la
        sua etimologia; se non ne ha, l'arco lo dà collega_discendenti(). Mai una locuzione, mai una parola
        indoeuropea (le pagine indoeuropee entrano dalle catene). Rende il numero delle parole entrate."""
        nuove = 0
        for genitore, figlio, lingua, parola, segni in list(self.archi_discendenti(percorsi)):
            if not genitore or figlio or base_lingua(self.lessemi[genitore]['lingua']) not in lingue:
                continue
            lingua, parola = codice_lingua(lingua), parola.strip()
            idx = self.chiusura.get(lingua)
            if not idx or base_lingua(lingua) == 'ine-pro' or ' ' in parola:
                continue
            pagina = nome_pagina(lingua, parola.lstrip('*'))
            if pagina not in idx['lemmi'] or pagina in idx['omografi']:
                self.stat['discendenti_senza_pagina_o_omografi'] += 1
                continue
            if pagina in self.sole_varianti(lingua):
                self.stat['discendenti_sole_varianti'] += 1
                continue
            ricostruita = parola.startswith('*') or lingua.endswith('-pro')
            if self.chiave_di(lingua, ('*' if ricostruita else '') + pagina) in self.lessemi:
                continue                    # c'è già (con omografi o identificativi: l'albero non dice quale)
            self.seminati.add(self.lessema(lingua, ('*' if ricostruita else '') + pagina))
            nuove += 1
            self.stat[f'discendenti_seminati_{lingua}'] += 1
        self.stat['discendenti_seminati'] += nuove
        return nuove

    def collega_discendenti(self, percorsi):
        """Le pagine di Wiktionary elencano i loro discendenti ramo per ramo (filtra.py con DISCENDENTI): ogni nodo
        dell'albero dice che la parola viene da quella che le sta sopra. Una parola del dizionario senza nessuna
        etimologia prende quell'arco, con certezza 2 e la sua etichetta. Mai un arco segnato incerto o un calco; mai
        verso una parola con omografi (l'albero non dice quale); mai una parola indoeuropea (non prende etimi dalle
        pagine altrui); mai contro la genealogia delle lingue; e se due pagine danno alla parola due genitori che non
        stanno uno sopra l'altro, nessuno dei due. La regola si misura a ogni giro sulle parole che hanno già la loro
        etimologia (l'albero le mette nella stessa famiglia?) e vale solo sopra la soglia (DISCENDENTI_DICHIARATI)."""
        etimi = defaultdict(set)
        accolte = {h['chiave'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        con_ipotesi = {h['esito'] for h in self.ipotesi.values()}
        for r in self.relazioni:
            if r['ipotesi'] in accolte:
                etimi[r['esito']].add(r['etimo'])

        def antenati(k):
            visti, giro = set(), {k}
            for _ in range(12):
                giro = {e for x in giro for e in etimi.get(x, ())} - visti
                if not giro:
                    break
                visti |= giro
            return visti

        candidati, concordi, discordi = defaultdict(dict), 0, 0
        for genitore, figlio, lingua, parola, segni in self.archi_discendenti(percorsi):
            self.stat['discendenti_archi'] += 1
            if not genitore or not figlio or genitore == figlio:
                continue
            if base_lingua(self.lessemi[figlio]['lingua']) == 'ine-pro' or self.arco_impossibile(genitore, figlio):
                self.stat['discendenti_esclusi_dalle_regole'] += 1
                continue
            if base_lingua(self.lessemi[figlio]['lingua']) == base_lingua(self.lessemi[genitore]['lingua']) \
                    and all(self.lessemi[k]['lemma'].startswith('-') for k in (figlio, genitore)):
                # le pagine dei suffissi elencano le loro altre forme (*-y, *-ę, *-ě: le desinenze di un caso), non i figli
                self.stat['discendenti_affissi_della_stessa_lingua'] += 1
                continue
            if figlio in con_ipotesi:
                if figlio in etimi:
                    su = antenati(figlio)
                    if genitore in su or su & (antenati(genitore) | {genitore}):
                        concordi += 1
                    else:
                        discordi += 1
                continue
            tipo = 'prestito' if segni & {'bor', 'lbor', 'slb'} else 'derivazione' if 'der' in segni \
                or base_lingua(self.lessemi[figlio]['lingua']) == base_lingua(self.lessemi[genitore]['lingua']) \
                else 'eredita' if discende_da(self.lessemi[figlio]['lingua'], self.lessemi[genitore]['lingua']) else 'generico'
            candidati[figlio].setdefault(genitore, tipo)
        self.stat['discendenti_concordi'], self.stat['discendenti_discordi'] = concordi, discordi
        minimo, soglia = DISCENDENTI_DICHIARATI
        if concordi + discordi < minimo or concordi < soglia * (concordi + discordi):
            self.stat['discendenti_regola_non_applicata'] = len(candidati)
            return
        for figlio, genitori in candidati.items():
            # tra più genitori vale il più vicino: quello che non sta sopra un altro (latino, non protoitalico)
            vicini = [g for g in genitori if not any(g in antenati(x) for x in genitori if x != g)]
            if len(vicini) != 1 or figlio in antenati(vicini[0]):
                self.stat['discendenti_con_più_genitori'] += len(vicini) != 1
                continue
            genitore = vicini[0]
            kh = figlio + '#wikt-discendente'
            self.ipotesi[kh] = {'chiave': kh, 'esito': figlio, 'etichetta': 'Wiktionary (discendente dichiarato)', 'stato': 'accolta',
                                'confidenza': 2, 'origine': 'etimo', 'nota': None}
            self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': genitore, 'esito': figlio, 'tipo': genitori[genitore],
                                   'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
            etimi[figlio].add(genitore)
            self.stat['discendenti_collegati'] += 1
            self.stat[f"discendenti_collegati_{self.lessemi[figlio]['lingua']}"] += 1

    def collega_radici_corrispondenti(self, percorsi):
        """Le pagine delle radici ebraiche dichiarano la radice araba corrispondente («ש־ל־ם: From Proto-Semitic
        *š-l-m. Cognate with Arabic root س ل م»; RADICI_CORRISPONDENTI di filtra.py). Se la radice che dichiara ha un etimo
        protosemitico e quella corrispondente non ne ha nessuno, la corrispondente prende lo stesso etimo: due radici
        cognate continuano la stessa forma. Certezza 2, con la sua etichetta; mai da una radice senza etimo protosemitico."""
        accolte = {h['chiave'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        con_ipotesi = {h['esito'] for h in self.ipotesi.values()}
        etimo_di = defaultdict(list)
        for r in self.relazioni:
            if r['ipotesi'] in accolte:
                etimo_di[r['esito']].append(r)
        for lingua, percorso in percorsi:
            file = os.path.join(os.path.dirname(percorso), 'radici_corrispondenti.tsv')
            if not os.path.exists(file):
                continue
            for riga in open(file, encoding='utf-8'):
                c = riga.rstrip('\n').split('\t')
                if len(c) < 3:
                    continue
                ka, kb = self.chiave_di(lingua, c[0]), self.chiave_di(c[1], c[2])
                self.stat['radici_corrispondenti_dichiarate'] += 1
                proto = [r for r in etimo_di.get(ka, []) if self.lessemi.get(r['etimo'], {}).get('lingua') in NOTAZIONE_SEMITICA]
                if len(proto) != 1 or kb not in self.lessemi or kb in con_ipotesi:
                    continue
                kh = kb + '#wikt-corrispondente'
                self.ipotesi[kh] = {'chiave': kh, 'esito': kb, 'etichetta': 'Wiktionary (radice corrispondente dichiarata)',
                                    'stato': 'accolta', 'confidenza': 2, 'origine': 'etimo', 'nota': None}
                self.relazioni.append({'chiave': kh + '#0', 'ipotesi': kh, 'etimo': proto[0]['etimo'], 'esito': kb,
                                       'tipo': proto[0]['tipo'], 'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
                con_ipotesi.add(kb)
                self.stat['radici_corrispondenti_collegate'] += 1

    # ---- niente cicli: si toglie l'arco che chiude il ciclo (tipicamente un prestito di ritorno) ----
    def togli_cicli(self):
        """Gli archi che chiudono un ciclo. Dentro ogni gruppo di voci che si raggiungono a vicenda restano prima gli archi
        delle ipotesi accolte, poi i più certi, e cade l'arco che chiuderebbe il ciclo: un'alternativa debole (stûken <
        stûke) o «May be related to Latin alucinor» sulla pagina di ἀλύω non tagliano più l'arco accolto e certo
        (stûke < stûken, alucinor < ἀλύω); a pari certezza degli archi cade quello che nessuna pagina dichiara (la forma
        flessa di uitbouwen legata al suo lemma, contro la pagina di uitbouw), poi quello dell'ipotesi meno certa (goccia «from
        gocciare or from a Vulgar Latin *guttia», gocciare «from goccia + -are»). Un'accolta rimasta senza archi prende
        quelli di un'altra ipotesi della sua pagina, se ce n'è una (goccia < *guttia); se no torna «ignota» (svuotata):
        chiudi_su_radici le mette al posto la radice dichiarata, se c'è."""
        figli = defaultdict(list)
        for r in self.relazioni:
            figli[r['etimo']].append(r['esito'])
        # i gruppi fortemente connessi (Tarjan, senza ricorsione)
        indice, basso, sulla_pila, pila, gruppo, n = {}, {}, set(), [], {}, 0
        for u0 in list(figli):
            if u0 in indice:
                continue
            lavoro = [(u0, iter(figli.get(u0, ())))]
            indice[u0] = basso[u0] = n; n += 1
            pila.append(u0); sulla_pila.add(u0)
            while lavoro:
                u, it = lavoro[-1]
                w = next(it, None)
                if w is not None:
                    if w not in indice:
                        indice[w] = basso[w] = n; n += 1
                        pila.append(w); sulla_pila.add(w)
                        lavoro.append((w, iter(figli.get(w, ()))))
                    elif w in sulla_pila:
                        basso[u] = min(basso[u], indice[w])
                    continue
                lavoro.pop()
                if lavoro:
                    basso[lavoro[-1][0]] = min(basso[lavoro[-1][0]], basso[u])
                if basso[u] == indice[u]:
                    while True:
                        x = pila.pop(); sulla_pila.discard(x)
                        gruppo[x] = u
                        if x == u:
                            break
        stato = {h['chiave']: h['stato'] for h in self.ipotesi.values()}
        certezza = {h['chiave']: h['confidenza'] or 0 for h in self.ipotesi.values()}
        senza_testo = {h['chiave'] for h in self.ipotesi.values() if not h.get('nota')}
        interni = defaultdict(list)
        for i, r in enumerate(self.relazioni):
            if r['etimo'] == r['esito'] or gruppo.get(r['etimo']) == gruppo.get(r['esito']):
                interni[gruppo.get(r['esito'])].append((i, r))
        tolti = set()
        # la componente più grande: la scelta avida dentro una componente è quadratica nella sua grandezza
        if interni:
            self.stat['cicli_archi_della_componente_massima'] = max(self.stat['cicli_archi_della_componente_massima'],
                                                                    max(len(a) for a in interni.values()))
        for archi in interni.values():
            tenuti = defaultdict(set)

            def raggiunge(a, b):
                visti, coda = {a}, [a]
                while coda:
                    x = coda.pop()
                    if x == b:
                        return True
                    for y in tenuti[x] - visti:
                        visti.add(y)
                        coda.append(y)
                return False
            # un calco semantico spiega un senso, non la parola: cade per primo (ar:نوبة «semantic loan from Ottoman نوبت»
            # tagliava fa-cls:نوبت < ar:نوبة)
            for i, r in sorted(archi, key=lambda x: (stato.get(x[1].get('ipotesi')) != 'accolta', x[1].get('tipo') == 'calco_semantico',
                                                     -(x[1].get('conf') or 0), x[1].get('ipotesi') in senza_testo,
                                                     -certezza.get(x[1].get('ipotesi'), 0), x[0])):
                if r.get('tipo') == 'calco_semantico' and r['etimo'] != r['esito'] and raggiunge(r['esito'], r['etimo']):
                    self.stat['cicli_calchi_semantici_tolti'] += 1
                if r['etimo'] == r['esito'] or raggiunge(r['esito'], r['etimo']):
                    tolti.add(i)
                else:
                    tenuti[r['etimo']].add(r['esito'])
        prima = len(self.relazioni)
        svuotate = {self.relazioni[i]['ipotesi'] for i in tolti}
        self.relazioni = [r for i, r in enumerate(self.relazioni) if i not in tolti]
        self.stat['archi_tolti_per_cicli'] += prima - len(self.relazioni)
        con_archi = {r['ipotesi'] for r in self.relazioni}
        svuotate -= con_archi
        # le altre ipotesi della pagina per le accolte svuotate, e i loro archi
        esiti = {h['esito'] for h in self.ipotesi.values() if h['chiave'] in svuotate and h['stato'] == 'accolta'}
        altre, archi_di = defaultdict(list), defaultdict(list)
        for ko, o in self.ipotesi.items():
            if o['esito'] in esiti and o['stato'] != 'accolta' and o['chiave'] in con_archi \
                    and o['chiave'].startswith(o['esito'] + '#wikt-o'):
                altre[o['esito']].append(ko)
        scelte = {self.ipotesi[ko]['chiave'] for ks in altre.values() for ko in ks}
        for r in self.relazioni if scelte else ():
            if r['ipotesi'] in scelte:
                archi_di[r['ipotesi']].append(r)
        for kk, h in list(self.ipotesi.items()):
            if h['chiave'] in svuotate and h['stato'] == 'accolta':
                alt1 = self.ipotesi.get(h['esito'] + '#wikt-alt1')
                if h['chiave'] == h['esito'] + '#wikt' and alt1 and alt1['chiave'] in con_archi and alt1['stato'] != 'accolta':
                    # il voto più forte su una forma intermedia chiudeva un ciclo (hu:pántlika < sh:пантљика < pántlika):
                    # vale il voto che segue (pántlika < bar:Bantl), con certezza al massimo 2
                    alt1['stato'], alt1['confidenza'], alt1['etichetta'] = 'accolta', min(alt1['confidenza'], 2), 'Wiktionary'
                    del self.ipotesi[kk]
                    self.stat['intermedi_al_voto_dopo_un_ciclo'] += 1
                    continue
                if h['chiave'] == h['esito'] + '#wikt' and altre.get(h['esito']):
                    # l'altra ipotesi della pagina, la più certa: i suoi archi passano all'accolta, che tiene la nota
                    ko = max(altre[h['esito']], key=lambda x: self.ipotesi[x]['confidenza'])
                    o = self.ipotesi[ko]
                    for n_, r in enumerate(archi_di[o['chiave']]):
                        r['ipotesi'], r['chiave'] = h['chiave'], f"{h['chiave']}#{n_}"
                    h['confidenza'] = min(h['confidenza'], o['confidenza'], 2)
                    del self.ipotesi[ko]
                    self.stat['altra_ipotesi_dopo_un_ciclo'] += 1
                    continue
                h['origine'], h['svuotata'] = 'ignota', True
                self.stat['accolte_svuotate_dai_cicli'] += 1

    def accogli_principali(self):
        """L'unica proposta della pagina, anche incerta, è l'etimologia della parola (certezza al massimo 2): l'ipotesi
        principale si accoglie qui, prima dei passi che guardano le accolte (precisa_omografe, precisa_omografi_parole,
        elementi_di_composizione, unisci_varianti, chiudi_su_radici), che così vedono tutti le stesse (Ἄτλας < *telh₂-
        prende la radice precisa @bear). Anche nelle parole PIE della loro pagina: *ǵr̥h₂nóm < *ǵerh₂- («Possibly …»),
        *supnós < *swep-, *káput < *kap- «head» non restano cime staccate dalla loro radice. Restano fuori le radici PIE,
        le parole PIE che hanno l'ipotesi dalle catene di altre pagine, e la seconda teoria dopo una prima scritta solo a
        parole (iacio), che resta alternativa."""
        hanno = {h['esito'] for h in self.ipotesi.values() if h['stato'] == 'accolta'}
        con_archi = {r['ipotesi'] for r in self.relazioni}
        for h in self.ipotesi.values():
            if h['esito'] in hanno or not h['chiave'].endswith('#wikt') or h['chiave'] not in con_archi:
                continue
            l = self.lessemi.get(h['esito']) or {}
            if l.get('lingua') == 'ine-pro' and (forma_ricostruita(l) == 'radice' or h['esito'] not in self.lette):
                continue
            h['stato'] = 'accolta'
            hanno.add(h['esito'])
            self.stat['principali_accolte' + ('_pie' if l.get('lingua') == 'ine-pro' else '')] += 1

    def scegli_alla_pari(self):
        """Tra due ipotesi alla pari («From *saulijǭ or directly from its antecedent … *sowl-», «Either from berschn or from … bars»)
        il testo non sceglie, e la prima era accolta solo perché è la prima. Se la sua parola non porta a niente e quella dell'altra
        ha un'etimologia, o è una forma ricostruita di un'altra lingua, si accoglie l'altra, e la prima resta l'alternativa: tutte e
        due con certezza al massimo 2. Qui, e non leggendo la pagina, perché solo ora si sa che cosa c'è sopra."""
        archi = defaultdict(list)
        con_archi = set()
        for r in self.relazioni:
            con_archi.add(r['ipotesi'])
            if r['esito'] in self.ipotesi_alla_pari:
                archi[r['ipotesi']].append(r)
        accolte = {h['esito'] for h in self.ipotesi.values() if h['stato'] == 'accolta' and h['chiave'] in con_archi}

        def porta(k, ipotesi):
            for r in archi[ipotesi]:
                l = self.lessemi[r['etimo']]
                if e_affisso(('*' if l['ricostruito'] else '') + l['lemma']):
                    continue            # (l'asterisco dice che «*sowl-» è una radice, non un prefisso)
                if r['etimo'] in accolte or l['ricostruito'] and base_lingua(l['lingua']) != base_lingua(self.lessemi[k]['lingua']):
                    return True
            return False
        for k in sorted(self.ipotesi_alla_pari):
            prima, altra = self.ipotesi.get(k), self.ipotesi.get(k + '#wikt-o1')
            if not prima or not altra or prima['stato'] != 'accolta' or not archi[altra['chiave']] \
                    or porta(k, prima['chiave']) or not porta(k, altra['chiave']):
                continue
            for h, nuovi in ((prima, archi[altra['chiave']]), (altra, archi[prima['chiave']])):
                for i, r in enumerate(nuovi):
                    r['ipotesi'], r['chiave'], r['conf'] = h['chiave'], f"{h['chiave']}#{i}", min(r['conf'], 2)
                h['confidenza'] = min([prima['confidenza'], altra['confidenza'], *(r['conf'] for r in nuovi)])
            self.stat['alternative_alla_pari_con_un_etimologia'] += 1

    # ---- uscita ----
    def promuovi_alternative(self):
        """Una parola che ha solo alternative (etimologie dubbie) accoglie la più sicura: resta la sua certezza bassa,
        e il lettore vede l'etimologia con il suo dubbio invece del vuoto."""
        per_esito = defaultdict(list)
        for h in self.ipotesi.values():
            per_esito[h['esito']].append(h)
        con_archi = {r['ipotesi'] for r in self.relazioni}
        for hs in per_esito.values():
            if any(h['stato'] == 'accolta' for h in hs):
                continue
            # l'ipotesi principale del testo con un etimo resta la principale, anche con una certezza più bassa di
            # un'alternativa (favela: «probably … from Latin faba … An alternative etymology may be favo + -ela»); senza
            # etimo, a parità di certezza vince lei, non un'altra ipotesi («or …», «alternatively …»)
            principale = [h for h in hs if h['chiave'].endswith('#wikt') and h['chiave'] in con_archi]
            migliore = principale[0] if principale else \
                max(enumerate(hs), key=lambda x: (x[1]['confidenza'], x[1]['chiave'].endswith('#wikt'), -x[0]))[1]
            l = self.lessemi.get(migliore['esito']) or {}
            if l.get('lingua') == 'ine-pro' and migliore['confidenza'] < 3:
                # l'unica proposta della sua pagina è già accolta (accogli_principali): qui restano le teorie concorrenti
                # di una parola PIE (*wiHrós, «Various theories») e gli etimi che una forma PIE prende dalle catene di
                # altre pagine, visibili come alternative
                self.stat['alternative_pie_non_promosse'] += 1
                continue
            migliore['stato'] = 'accolta'
            self.stat['alternative_promosse'] += 1

    def scrivi(self, cartella):
        self.promuovi_alternative()
        os.makedirs(cartella, exist_ok=True)
        usate = Counter(l['lingua'] for l in self.lessemi.values())
        with open(os.path.join(cartella, 'lingue.tsv'), 'w', encoding='utf-8') as f:
            # anche le lingue del seme: nel database l'antenato viene dal pacchetto, e con quello scritto a mano nel seme
            # (inglese < antico inglese, tedesco < protogermanico, russo < protoslavo) un'eredità inglese < medio inglese
            # diventava un legame generico: 70.845 su 186.392 il 17 novembre 2026 (eredita_fuori_genealogia)
            presenti = set(usate) | NOTE
            for c in sorted(presenti):
                nome_en = self.nomi_lingua[c].most_common(1)[0][0] if self.nomi_lingua[c] else c
                cur = CURATE.get(c)
                if cur:
                    nit, sit, nen, sen, fam, ramo, ant, var, lat, lon = cur
                else:
                    nome_en = NOMI_MANCANTI.get(c, nome_en)
                    nit, sit, nen, sen, fam, ramo, ant, var, lat, lon = nome_en, c, nome_en, c, None, None, None, None, None, None
                    if c in ALTRE:
                        fam, ramo, var = ALTRE[c]
                    else:
                        pref = c.split('-')[0]
                        if pref in PREFISSO_FAMIGLIA:
                            fam, ramo = PREFISSO_FAMIGLIA[pref]
                        # en-US, grc-dor, scn-old, fro-nor: varietà della lingua madre; mai di una famiglia (roa-opt non è
                        # una varietà di «lingua romanza (non precisata)», gmq-osw non lo è delle germaniche settentrionali)
                        if '-' in c and not c.endswith('-pro') and (pref in usate or pref in NOTE or pref in CURATE) \
                                and pref not in PREFISSO_FAMIGLIA:
                            var = pref
                        if c in ('oc-pro', 'oc-pro-old'):
                            var = 'oc'
                    if c in ANTENATI_GERMANICI:
                        fam, ramo = fam or 'indoeuropea', ramo or 'germanica'
                    elif c in ANTENATI_SLAVI:
                        fam, ramo = fam or 'indoeuropea', ramo or 'slava'
                # l'antenato immediato che il dizionario ha (gli intermedi che mancano si saltano); senza, quello curato
                if base_lingua(c) == c:
                    ant = primo_antenato(c, presenti) or (ant if ant in presenti else None)
                else:
                    ant = None          # latino volgare, greco della koinè: varietà della loro lingua, non lingue figlie
                if var and ant:
                    var = None          # una lingua con un antenato non è una varietà (lingue_ascendenti parte dalla madre)
                # ricostruita: -pro su un codice di famiglia (oc-pro è il provenzale, non una protolingua)
                ric = c.endswith('-pro') and len(c.split('-')[0]) >= 3
                f.write('\t'.join(esc(x) for x in (c, nit, sit, nen, sen, fam, ramo, ant, var, 't' if ric else 'f', lat, lon)) + '\n')
        per_radice = defaultdict(set)
        for l in self.lessemi.values():
            if l.get('ident'):
                per_radice[(l['lingua'], l['lemma'])].add(l['ident'])
        for l in self.lessemi.values():
            if l.get('ident'):
                l['omografo'] = 2 + sorted(per_radice[(l['lingua'], l['lemma'])]).index(l['ident'])
        self.stat['radici_omografe_distinte'] = sum(len(v) for v in per_radice.values())
        # e le parole ricostruite con una seconda etimologia numerata: la prima, di una pagina senza un etimo leggibile, ha la glossa
        # della sua sezione (*lěpъ «glue»), non quella delle citazioni, che è anche dell'altra («beautiful»)
        numerate = {(l['lingua'], l['lemma']) for l in self.lessemi.values()
                    if l['ricostruito'] and not l.get('ident') and l['omografo'] != 1 and not l['lemma'].endswith('-')}
        for l in self.lessemi.values():
            if l['omografo'] == 1 and l['ricostruito'] and not l.get('propria') and (l['lingua'], l['lemma']) in numerate:
                g = self.glossa_della_pagina(l['chiave'])
                if g:
                    l['propria'], l['glosse'] = g, Counter({g: 1})
                    self.stat['glosse_della_prima_etimologia'] += 1
        if os.environ.get('GLOSSE_RADICI'):
            # le glosse candidate di ogni radice ricostruita, per import/controlla_omografe.py: radice, lingua, lemma,
            # glossa, quante volte, se è quella della sua pagina, se la radice ha omografe dichiarate, chi la cita
            with open(os.environ['GLOSSE_RADICI'], 'w', encoding='utf-8') as f:
                for l in self.lessemi.values():
                    if not (l['ricostruito'] and l['lemma'].endswith('-')):
                        continue
                    generico = not l.get('ident') and (l['lingua'], l['lemma']) in per_radice
                    for g, n in l['glosse'].most_common() or ([(l['ident'], 0)] if l.get('ident') else []):
                        f.write('\t'.join(esc(x) for x in (
                            l['chiave'], l['lingua'], l['lemma'], g, n, 't' if g == l.get('propria') else 'f',
                            't' if generico else 'f', ' | '.join(l.get('citanti', {}).get(g, [])[:5]))) + '\n')
        for l in self.lessemi.values():
            if l.get('ident') and not l['glosse']:
                l['glosse'][l['ident']] += 1          # l'identificativo di Wiktionary è un'indicazione di senso: «cut»
            elif not l.get('ident') and l['ricostruito'] and (l['lingua'], l['lemma']) in per_radice \
                    and (l['lemma'].endswith('-') or not l.get('propria')):
                # nodo generico di radici omografe: nessuna glossa indovinata. Una parola di cui si è letta la pagina ha la
                # sua (*bukъ «echo», accanto a *bukъ@beech)
                l['glosse'].clear()
        with open(os.path.join(cartella, 'lessemi.tsv'), 'w', encoding='utf-8') as f:
            for l in self.lessemi.values():
                g = self.scegli_glossa(l)
                tr = l['translit']
                if not tr and base_lingua(l['lingua']) == 'grc' and GRECO.search(l['lemma']):
                    tr = translit_grc(l['lemma'])     # senza tr= di Wiktionary: lo schema di Wiktionary, calcolato qui
                    self.stat['traslitterazioni_greche_calcolate'] += 1
                f.write('\t'.join(esc(x) for x in (l['chiave'], l['lingua'], l['lemma'], l['omografo'], 't' if l['ricostruito'] else 'f',
                                                   tr, l['pos'], g)) + '\n')
        # la pronuncia (IPA con la varietà, sillabazione, audio di Commons), per la scheda della voce
        with open(os.path.join(cartella, 'pronunce.tsv'), 'w', encoding='utf-8') as f:
            for l in self.lessemi.values():
                if l.get('pronuncia'):
                    f.write(l['chiave'] + '\t' + esc(json.dumps(l['pronuncia'], ensure_ascii=False)) + '\n')   # COPY legge le \\
                    self.stat['pronunce'] += 1
        # la riga delle forme e le accezioni, per la scheda della voce
        with open(os.path.join(cartella, 'sensi.tsv'), 'w', encoding='utf-8') as f:
            for l in self.lessemi.values():
                if l.get('sensi'):
                    # 'p' solo con più parti del discorso: con una sola il pacchetto non cambia
                    se = l['sensi'] if not isinstance(l['sensi'].get('p'), str) else {x: y for x, y in l['sensi'].items() if x != 'p'}
                    f.write(l['chiave'] + '\t' + esc(json.dumps(se, ensure_ascii=False)) + '\n')
                    self.stat['sensi'] += 1
        with open(os.path.join(cartella, 'ipotesi.tsv'), 'w', encoding='utf-8') as f:
            for h in self.ipotesi.values():
                f.write('\t'.join(esc(x) for x in (h['chiave'], h['esito'], h['etichetta'], h['stato'], h['confidenza'], h['origine'], h['nota'])) + '\n')
        doppie = [k for k, n in Counter(r['chiave'] for r in self.relazioni).items() if n > 1]
        if doppie:      # l'import si fermerebbe sulla chiave primaria: meglio fermare qui il giro, con gli esempi
            raise SystemExit(f'relazioni con la stessa chiave: {len(doppie)}, per esempio {doppie[:5]}')
        with open(os.path.join(cartella, 'relazioni.tsv'), 'w', encoding='utf-8') as f:
            for r in self.relazioni:
                f.write('\t'.join(esc(x) for x in (r['chiave'], r['ipotesi'], r['esito'], r['etimo'], r['tipo'], r['ordine'],
                                                   r['forma'], r['affisso'], r['conf'])) + '\n')
        with open(os.path.join(cartella, 'attestazioni.tsv'), 'w', encoding='utf-8') as f:
            for k, (da, a_, prec) in sorted(self.attestazioni.items()):
                f.write('\t'.join(esc(x) for x in (k + '#data', k, da, a_, prec)) + '\n')
        self.stat['attestazioni'] = len(self.attestazioni)
        with open(os.path.join(cartella, 'doppioni.tsv'), 'w', encoding='utf-8') as f:
            for a, b in sorted(self.doppioni):
                f.write(f'{esc(a)}\t{esc(b)}\n')
        with open(os.path.join(cartella, 'radici.tsv'), 'w', encoding='utf-8') as f:
            for a, b in sorted(self.radici):
                f.write(f'{esc(a)}\t{esc(b)}\n')
        # le parole ricostruite citate con e senza identificativo (unisci_identificativi): chiave con l'identificativo, voce
        # a cui si è unita (vuota se è una parola a sé), regola. Per la misura (controlla_identificativi.py) e per portare
        # sulla voce rimasta le definizioni, i campi e le aree dei registri (rimappa_registri.py)
        with open(os.path.join(cartella, 'identificativi.tsv'), 'w', encoding='utf-8') as f:
            for k, dove, regola in sorted(self.identificativi, key=lambda x: x[0]):
                f.write(f"{esc(k)}\t{esc(dove) if dove else ''}\t{regola}\n")
        self.stat.update({'lessemi': len(self.lessemi), 'ipotesi': len(self.ipotesi), 'relazioni': len(self.relazioni),
                          'lingue': len(usate), 'doppioni_dichiarati': len(self.doppioni), 'radici_dichiarate': len(self.radici)})
        json.dump(dict(self.stat), open(os.path.join(cartella, 'rapporto_parser.json'), 'w'), indent=1)
        return self.stat


def completa_glosse(imp, percorso, lingua=None):
    lingua = lingua or LINGUA
    """Glosse e parti del discorso dei lemmi senza etimologia: servono alle basi delle derivazioni (virus in
    retrovirus), e una parte del discorso dice che Haus, in tedesco, è un nome comune e non un nome proprio."""
    gl, cat, pr, gf, sezioni = {}, {}, {}, {}, defaultdict(list)
    for riga in open(percorso, encoding='utf-8'):
        c = riga.rstrip('\n').split('\t') + [''] * 9
        parola, etimn, pos, g = c[:4]
        omo = int(etimn) if etimn.isdigit() else 1
        k = chiave(lingua, nome_pagina(lingua, parola), omo)
        if k not in imp.lessemi:        # servono solo le voci che ci sono: la memoria non cresce con il dump
            continue
        if g:
            gl.setdefault(k, g)
        if c[8]:                        # la prima glossa della pagina, una forma (fiori, «plural of fiore»)
            gf.setdefault(k, c[8][:200])
        if pos:
            cat.setdefault(k, POS.get(pos) or ('s.' if pos == 'noun' else None))
        if c[6]:
            pr.setdefault(k, c[6])
        if c[7]:                        # tutte le sezioni della stessa etimologia, ciascuna con la sua parte del discorso
            sezioni[k].append((pos, c[7]))
    n = np_ = 0
    for k, l in imp.lessemi.items():
        if l['lingua'] != lingua:
            continue
        if not l['glosse'] and k in gl:
            l['glosse'][gl[k]] += 1
            if k in gf:                 # resta se è la glossa pubblicata (scegli_glossa)
                l.setdefault('glossa_forma', gf[k])
            n += 1
        if not l['pos'] and cat.get(k) and not l['ricostruito']:
            l['pos'] = cat[k]
            np_ += 1
        if not l.get('pronuncia') and k in pr:
            l['pronuncia'] = json.loads(pr[k])
        # le sezioni della pagina nell'ordine della pagina: aggiungi_sensi() salta quelle già lette (anche dalla voce, che
        # può avere letto solo il verbo, se il nome non ha un'etimologia nei modelli) e legge il JSON solo quando serve
        for pos_s, js in sezioni.get(k, ()):
            imp.aggiungi_sensi(k, pos_s, js)
    imp.stat[f'glosse_completate_{lingua}'] = n
    imp.stat[f'categorie_completate_{lingua}'] = np_


if __name__ == '__main__':
    # wiktionary.py lemmi.jsonl uscita/ [glosse.tsv] [--chiudi la=lemmi.jsonl,glosse.tsv,forme.tsv]… [--passi N]
    #               [--forme-base it=forme.tsv]
    #               [--discendenti la=discendenti.tsv]…
    #               [--termini-derivati en=termini_derivati.tsv]…
    #               [--semina-discendenti ine-pro,grk-pro,grc,gem-pro,sla-pro] [--risali hit,xcl,ae]
    #               [--intere la,grc] [--con-etimologia en] [--senza-nomi he] [--elenco en=../dati/frequenze_en.tsv.gz] [--esterni en]
    #               [--glosse-precedenti ../dati/lessemi.tsv.gz] [--definizioni ../dati/definizioni.tsv.gz]
    args, chiusure, passi, intere, con_etimologia, elenchi, esterni, precedenti, comuni = [], [], 1, set(), set(), {}, set(), {}, {}
    senza_nomi = set()
    definite = {}       # --definizioni: le glosse da cui sono nate le definizioni (scegli_glossa, glossa_della_voce_unita)
    in_famiglia = {}    # --in-famiglia en=elenco.tsv: entrano anche le voci con un etimo nel pacchetto (stima_derivati.py)
    derivati = {}       # --derivati en=derivati.tsv: i derivati trasparenti senza etimologia (stima_derivati.py --scrivi)
    risali = set()      # --risali hit,xcl: lingue antiche di cui entrano i lemmi con un etimo già nel dizionario
    semina = set()      # --semina-discendenti ine-pro,grc: sotto le voci di queste lingue entrano anche le parole nuove
    discendenti = []    # --discendenti la=discendenti.tsv: gli alberi dei discendenti dichiarati (filtra.py con DISCENDENTI)
    termini_derivati = []   # --termini-derivati en=termini_derivati.tsv: i «Derived terms» per etimologia (filtra.py con
                            # TERMINI_DERIVATI), per scegliere l'omografo della base (precisa_omografi_parole)
    forme_base = None   # --forme-base it=forme.tsv: le forme flesse della lingua di partenza (filtra.py con FORME)
    it_ = iter(sys.argv[1:])
    for x in it_:
        if x == '--chiudi':
            chiusure.append(next(it_))
        elif x == '--passi':
            passi = int(next(it_))
        elif x == '--intere':
            intere = {c for c in next(it_).split(',') if c}
        elif x == '--elenco':
            lingua_e, percorso_e = next(it_).split('=', 1)
            with (gzip.open(percorso_e, 'rt', encoding='utf-8') if percorso_e.endswith('.gz') else open(percorso_e, encoding='utf-8')) as f:
                # le colonne di dati/frequenze_*.tsv.gz: lingua, forma, rango, conteggio, fonte
                elenchi[lingua_e] = {r.split('\t')[1].lower() for r in f if r.count('\t') >= 1}
        elif x == '--comuni':
            lingua_c, percorso_c = next(it_).split('=', 1)
            with (gzip.open(percorso_c, 'rt', encoding='utf-8') if percorso_c.endswith('.gz') else open(percorso_c, encoding='utf-8')) as f:
                comuni[lingua_c] = {r.split('\t')[1].lower() for r in f if r.count('\t') >= 1}
        elif x == '--glosse-precedenti':
            with gzip.open(next(it_), 'rt', encoding='utf-8') as f:
                for r in f:
                    c = r.rstrip('\n').split('\t')
                    if len(c) > 7 and c[7] != '\\N':
                        precedenti[c[0]] = c[7].replace('\\\\', '\\')
        elif x == '--definizioni':
            with gzip.open(next(it_), 'rt', encoding='utf-8') as f:
                definite = {c[0]: (c[1].replace('\\\\', '\\'), len(c) > 3 and bool(c[3]))
                            for c in (r.rstrip('\n').split('\t') for r in f) if len(c) > 2 and c[1] not in ('', '\\N')}
        elif x == '--esterni':
            esterni = {c for c in next(it_).split(',') if c}
        elif x == '--semina-discendenti':
            semina = {c for c in next(it_).split(',') if c}
        elif x == '--risali':
            risali = {c for c in next(it_).split(',') if c}
        elif x == '--discendenti':
            discendenti.append(tuple(next(it_).split('=', 1)))
        elif x == '--termini-derivati':
            termini_derivati.append(tuple(next(it_).split('=', 1)))
        elif x == '--forme-base':
            forme_base = next(it_)
        elif x == '--senza-nomi':
            senza_nomi = {c for c in next(it_).split(',') if c}
        elif x == '--in-famiglia':
            lingua_f, percorso_f = next(it_).split('=', 1)
            in_famiglia[lingua_f] = {r.split('\t')[0] for r in open(percorso_f, encoding='utf-8') if r.strip()}
        elif x == '--derivati':
            lingua_d, percorso_d = next(it_).split('=', 1)
            derivati[lingua_d] = {r.split('\t')[0] for r in open(percorso_d, encoding='utf-8') if r.strip()}
        elif x == '--con-etimologia':
            con_etimologia = {c for c in next(it_).split(',') if c}
        else:
            args.append(x)
    imp = Importatore()
    imp.intere = intere
    imp.risalita = risali
    imp.con_etimologia = con_etimologia
    imp.senza_nomi = senza_nomi
    imp.in_famiglia = in_famiglia
    imp.elenco = elenchi
    imp.comuni = comuni
    imp.esterni = esterni
    imp.glosse_precedenti = precedenti
    imp.glosse_definite = definite
    imp.termini_derivati = termini_derivati
    for c in chiusure:
        lingua, percorsi = c.split('=', 1)
        p = percorsi.split(',') + ['', '', '']
        imp.carica_chiusura(lingua, p[0], p[2] or None, p[1] or None, varianti=p[3] or None)
    if forme_base:
        lingua_b, percorso_b = forme_base.split('=', 1)
        imp.carica_chiusura(lingua_b, os.devnull, percorso_b, args[2] if len(args) > 2 else None, base=True)
    for riga in open(args[0], encoding='utf-8'):
        imp.voce(json.loads(riga))
    if len(args) > 2:
        completa_glosse(imp, args[2])
    imp.collega_participi()
    imp.chiudi(passi)
    # le parole che gli alberi dei discendenti dichiarano sotto i rami antichi: entrano, e le loro pagine si leggono
    for _ in range(3 if discendenti and semina else 0):
        if not imp.semina_discendenti(discendenti, semina):
            break
        imp.chiudi(passi)
    imp.collega_participi()
    imp.lega_participi_muti()
    imp.racconta_participi()
    for c in chiusure:
        lingua, percorsi = c.split('=', 1)
        p = percorsi.split(',') + ['', '']
        if p[1]:
            completa_glosse(imp, p[1], lingua)
    imp.nomi_tedeschi()
    # i passi dopo la lettura, ciascuno con i suoi secondi e il picco di memoria: se un passo scala male (o la
    # macchina del workflow si ferma), il registro dice quale
    import resource, time

    def passo(nome, f, *a):
        t0 = time.time()
        r = f(*a)
        print(f'[parser] {nome}: {time.time() - t0:.0f} s, picco {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576:.1f} GB, '
              f'{len(imp.lessemi)} voci, {len(imp.relazioni)} passaggi', file=sys.stderr, flush=True)
        return r
    passo('letture', lambda: None)
    passo('unisci_identificativi', imp.unisci_identificativi)
    passo('risolvi_intermedi', imp.risolvi_intermedi)
    passo('accogli_principali', imp.accogli_principali)
    passo('scegli_alla_pari', imp.scegli_alla_pari)
    passo('precisa_omografe', imp.precisa_omografe)
    passo('precisa_omografi_parole', imp.precisa_omografi_parole)
    passo('elementi_di_composizione', imp.elementi_di_composizione)
    passo('unisci_varianti', imp.unisci_varianti)
    if discendenti:
        passo('collega_discendenti', imp.collega_discendenti, discendenti)
        passo('collega_radici_corrispondenti', imp.collega_radici_corrispondenti, discendenti)
    passo('togli_cicli', imp.togli_cicli)
    passo('chiudi_su_radici', imp.chiudi_su_radici)
    passo('togli_cicli', imp.togli_cicli)
    # prima dei lemmi interi: un lemma latino o greco seminato e rimasto senza legami rientra come ogni lemma (Dionysia)
    passo('togli_seminati_orfani', imp.togli_seminati_orfani)
    passo('aggiungi_lemmi_interi', imp.aggiungi_lemmi_interi)
    for lingua_d, elenco_d in sorted(derivati.items()):
        passo(f'aggiungi_derivati_{lingua_d}', imp.aggiungi_derivati, lingua_d, elenco_d)
    if len(args) > 2:
        passo('aggiungi_lemmi_comuni', imp.aggiungi_lemmi_comuni, LINGUA, args[2])
    passo('togli_archi_impossibili', imp.togli_archi_impossibili)
    passo('togli_non_validi', imp.togli_non_validi)
    st = passo('scrivi', imp.scrivi, args[1])
    print(json.dumps(dict(st), indent=1))
