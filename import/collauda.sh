#!/usr/bin/env bash
# Collaudo dell'importatore su import/esempio/: voci reali italiane, latine, del francese antico e del greco antico.
# Latino e greco entrano interi (--intere): anche le voci che nessuna catena italiana raggiunge. In più alcuni lemmi
# dei dizionari del Perseus (esempio/dizionari.tsv, l'uscita di filtra_perseus.py).
# Richiede un database con 01–03 e 05 caricati: DATABASE_URL=… ./collauda.sh
set -euo pipefail
cd "$(dirname "$0")"
rm -rf esempio/tsv
# il ciclo completo del filtro su due voci in stile Kaikki: un lemma con etimologia, pronuncia e accezioni, e una forma
PROVA=$(mktemp -d)
cat > "$PROVA/kaikki.jsonl" <<'JSON'
{"word": "caro", "lang_code": "la", "pos": "noun", "etymology_templates": [{"name": "inh", "args": {"1": "la", "2": "itc-pro", "3": "*karō"}, "expansion": "*karō"}], "etymology_text": "From *karō.", "head_templates": [{"name": "la-noun", "args": {}, "expansion": "carō f (genitive carnis); third declension"}], "sounds": [{"ipa": "/ˈka.roː/", "tags": ["Classical-Latin"]}, {"audio": "a \"b\".ogg"}], "senses": [{"glosses": ["flesh"]}, {"glosses": ["the body"], "tags": ["figuratively"]}]}
{"word": "carnis", "lang_code": "la", "pos": "noun", "senses": [{"glosses": ["genitive singular of carō"], "form_of": [{"word": "carō"}]}]}
JSON
LINGUA=la python3 filtra.py "$PROVA/lemmi.jsonl" "$PROVA/glosse.tsv" < "$PROVA/kaikki.jsonl" 2> /dev/null
python3 - "$PROVA" <<'PY'
import json, sys
d = sys.argv[1]
lemmi = [json.loads(r) for r in open(f'{d}/lemmi.jsonl', encoding='utf-8')]
glosse = [r.rstrip('\n').split('\t') for r in open(f'{d}/glosse.tsv', encoding='utf-8')]
assert [l['w'] for l in lemmi] == ['caro'] and [g[0] for g in glosse] == ['caro'], 'la forma flessa resta fuori'
assert lemmi[0]['pr']['a'] == 'a "b".ogg' and lemmi[0]['se']['t'].startswith('carō f'), lemmi[0]
assert json.loads(glosse[0][6])['i'][0][1] == 'Classical-Latin' and json.loads(glosse[0][7])['s'][1] == ['the body', 'figuratively']
PY
rm -rf "$PROVA"
# la glossa di un lemma è il suo primo senso che non è una forma: in lettone la seconda persona plurale coincide con
# l'infinito, e la pagina di audzināt comincia con la forma; la prima glossa resta nel record (gf)
PROVA=$(mktemp -d)
cat > "$PROVA/kaikki.jsonl" <<'JSON'
{"word": "audzināt", "lang_code": "lv", "pos": "verb", "etymology_templates": [{"name": "suffix", "args": {"1": "lv", "2": "aug", "3": "ināt"}, "expansion": "aug + -ināt"}], "etymology_text": "From aug(t) + -ināt.", "senses": [{"glosses": ["second-person plural present indicative of audzināt"], "tags": ["form-of"], "form_of": [{"word": "audzināt"}]}, {"glosses": ["to raise, bring up"]}]}
{"word": "jūs", "lang_code": "lv", "pos": "pron", "etymology_templates": [{"name": "inh", "args": {"1": "lv", "2": "bat-pro", "3": "*jūs"}, "expansion": "*jūs"}], "senses": [{"glosses": ["second-person plural pronoun: you"]}, {"glosses": ["you (polite)"]}]}
JSON
LINGUA=lv python3 filtra.py "$PROVA/lemmi.jsonl" "$PROVA/glosse.tsv" < "$PROVA/kaikki.jsonl" 2> /dev/null
python3 - "$PROVA" <<'PY'
import json, sys
d = sys.argv[1]
lemmi = {l['w']: l for l in (json.loads(r) for r in open(f'{d}/lemmi.jsonl', encoding='utf-8'))}
glosse = {g[0]: g for g in (r.rstrip('\n').split('\t') for r in open(f'{d}/glosse.tsv', encoding='utf-8'))}
a = lemmi['audzināt']
assert a['g'][0] == 'to raise, bring up' and a['gf'] == 'second-person plural present indicative of audzināt', a
assert glosse['audzināt'][3] == 'to raise, bring up' and glosse['audzināt'][8] == a['gf'], glosse['audzināt']
j = lemmi['jūs']
assert j['g'][0] == 'second-person plural pronoun: you' and 'gf' not in j, 'la glossa di un pronome non è una forma'
PY
rm -rf "$PROVA"
# le sezioni della stessa etimologia con un'altra parte del discorso: boil² (nome, poi verbo) ha anche i sensi del verbo,
# ciascuno con la sua parte del discorso, e la glossa resta quella del nome. Una glossa che è il titolo di un gruppo di
# sottosensi («One who quits, as:», «Senses relating to…») non è la glossa: vale il sottosenso, e il registro le conta
PROVA=$(mktemp -d)
cat > "$PROVA/kaikki.jsonl" <<'JSON'
{"word": "boil", "lang_code": "en", "pos": "noun", "etymology_number": 2, "etymology_templates": [{"name": "inh", "args": {"1": "en", "2": "enm", "3": "boilen"}, "expansion": "Middle English boilen"}], "etymology_text": "From Middle English boilen.", "head_templates": [{"name": "en-noun", "args": {}, "expansion": "boil (plural boils)"}], "senses": [{"glosses": ["The point at which fluid begins to change to a vapour."]}]}
{"word": "boil", "lang_code": "en", "pos": "verb", "etymology_number": 2, "etymology_templates": [{"name": "inh", "args": {"1": "en", "2": "enm", "3": "boilen"}, "expansion": "Middle English boilen"}], "etymology_text": "From Middle English boilen.", "head_templates": [{"name": "en-verb", "args": {}, "expansion": "boil (third-person singular simple present boils)"}], "senses": [{"glosses": ["To heat (a liquid) to the point where it begins to turn into a gas."]}, {"glosses": ["To be agitated like boiling water."], "tags": ["figuratively"]}]}
{"word": "quitter", "lang_code": "en", "pos": "noun", "etymology_templates": [{"name": "suffix", "args": {"1": "en", "2": "quit", "3": "er"}, "expansion": "quit + -er"}], "etymology_text": "From quit + -er.", "senses": [{"glosses": ["One who quits, as:", "One who gives up easily."]}, {"glosses": ["One who quits, as:", "One who leaves a job."]}]}
{"word": "orb", "lang_code": "en", "pos": "noun", "etymology_templates": [{"name": "bor", "args": {"1": "en", "2": "la", "3": "orbis"}, "expansion": "Latin orbis"}], "etymology_text": "From Latin orbis.", "senses": [{"glosses": ["Senses relating to shape"]}, {"glosses": ["A spherical body."]}]}
JSON
LINGUA=en python3 filtra.py "$PROVA/lemmi.jsonl" "$PROVA/glosse.tsv" < "$PROVA/kaikki.jsonl" 2> "$PROVA/registro"
python3 - "$PROVA" <<'PY'
import json, sys, tempfile
from wiktionary import Importatore, completa_glosse
d = sys.argv[1]
lemmi = [json.loads(r) for r in open(f'{d}/lemmi.jsonl', encoding='utf-8')]
glosse = {(g[0], g[2]): g for g in (r.rstrip('\n').split('\t') for r in open(f'{d}/glosse.tsv', encoding='utf-8'))}
q = next(l for l in lemmi if l['w'] == 'quitter')
assert q['g'][0] == 'One who gives up easily.' and 'gf' not in q, f'il titolo «One who quits, as:» non è la glossa: {q}'
assert glosse[('quitter', 'noun')][3] == 'One who gives up easily.', glosse[('quitter', 'noun')]
o = next(l for l in lemmi if l['w'] == 'orb')
assert o['g'][0] == 'A spherical body.' and 'gf' not in o, f'un titolo senza sottosensi viene dopo i sensi: {o}'
assert 'glosse di titolo sostituite dal sottosenso 2,' in open(f'{d}/registro', encoding='utf-8').read(), 'il registro conta le glosse di titolo'
# solo in inglese: altrove una glossa con i due punti è spesso una glossa vera (medio inglese «To weigh (to measure the
# weight of):»), e una forma resta una forma («inflection of hispidus:»)
from filtra import glossa_senso
assert glossa_senso({'glosses': ['To weigh (to measure the weight of):', 'To weigh out.']}, 'enm') == 'To weigh (to measure the weight of):'
assert glossa_senso({'glosses': ['inflection of hispidus:', 'nominative feminine singular'], 'form_of': [{'word': 'hispidus'}]}, 'en') == 'inflection of hispidus:'
assert glossa_senso({'glosses': ['A mammal of the family Canidae:', 'The domestic dog.']}, 'en') == 'The domestic dog.'
# il parser: le due sezioni di boil² in una voce, con la glossa del nome
imp = Importatore()
for l in lemmi:
    imp.voce(l, lingua_voce='en')
b = imp.lessema('en', 'boil', omografo=2)
se = imp.lessemi[b]['sensi']
assert se['p'] == ['noun', 'verb'] and [x[2] for x in se['s']] == ['noun', 'verb', 'verb'], se
assert se['s'][2] == ['To be agitated like boiling water.', 'figuratively', 'verb'] and se['t'] == 'boil (plural boils)', se
assert imp.scegli_glossa(imp.lessemi[b]) == 'The point at which fluid begins to change to a vapour.', 'la glossa resta quella del nome'
imp.glosse_precedenti = {b: 'The point at which fluid begins to change to a vapour.'}
assert imp.scegli_glossa(imp.lessemi[b]) == 'The point at which fluid begins to change to a vapour.', 'la glossa pubblicata resta'
qk = imp.lessema('en', 'quitter')
assert imp.scegli_glossa(imp.lessemi[qk]) == 'One who gives up easily.'
imp.glosse_precedenti = {qk: 'One who quits, as:'}
imp.lessemi[qk]['glosse']['One who quits, as:'] += 1      # anche se una menzione la porta ancora tra le candidate
assert imp.scegli_glossa(imp.lessemi[qk]) == 'One who gives up easily.', 'una glossa di titolo pubblicata non resta'
imp.glosse_precedenti = {}
imp.voce(lemmi[1], lingua_voce='en')                         # la stessa sezione letta di nuovo non si aggiunge
assert len(imp.lessemi[b]['sensi']['s']) == 3, imp.lessemi[b]['sensi']
# sensi.tsv: la parte del discorso solo nelle voci che ne hanno più d'una
_d = tempfile.mkdtemp(); imp.scrivi(_d)
righe = dict(r.rstrip('\n').split('\t', 1) for r in open(f'{_d}/sensi.tsv', encoding='utf-8'))
assert json.loads(righe[b])['p'] == ['noun', 'verb'] and 'p' not in json.loads(righe[qk]), righe
# lo stesso dal file delle glosse, per le voci che una catena non legge con la loro sezione (completa_glosse, lemmi_da_glosse)
imp = Importatore()
b = imp.lessema('en', 'boil', omografo=2)
completa_glosse(imp, f'{d}/glosse.tsv', 'en')
assert [x[2] for x in imp.lessemi[b]['sensi']['s']] == ['noun', 'verb', 'verb'], imp.lessemi[b]
assert imp.scegli_glossa(imp.lessemi[b]) == 'The point at which fluid begins to change to a vapour.', imp.lessemi[b]
imp = Importatore()
imp.lemmi_da_glosse('en', f'{d}/glosse.tsv')
b = imp.lessema('en', 'boil', omografo=2)
assert imp.lessemi[b]['sensi']['p'] == ['noun', 'verb'] and imp.scegli_glossa(imp.lessemi[b]).startswith('The point'), imp.lessemi[b]
# la voce ha letto solo il verbo (il nome senza etimologia nei modelli): il nome arriva dal file delle glosse, dopo
imp = Importatore()
imp.voce(lemmi[1], lingua_voce='en')
b = imp.lessema('en', 'boil', omografo=2)
assert imp.lessemi[b]['sensi']['p'] == 'verb', imp.lessemi[b]
completa_glosse(imp, f'{d}/glosse.tsv', 'en')
assert imp.lessemi[b]['sensi']['p'] == ['verb', 'noun'] and [x[2] for x in imp.lessemi[b]['sensi']['s']] == ['verb', 'verb', 'noun'], imp.lessemi[b]
assert imp.chiave_di('en', 'quitter') not in imp.lessemi and len(imp.lessemi) == 2, 'completa_glosse non crea voci'
# una sezione con la sola riga delle forme non fa della voce una voce con più parti del discorso
imp.aggiungi_sensi(b, 'adj', {'t': 'boil (not comparable)'})
assert imp.lessemi[b]['sensi']['p'] == ['verb', 'noun'] and len(imp.lessemi[b]['sensi']['s']) == 3, imp.lessemi[b]
imp = Importatore()
k1 = imp.lessema('en', 'quitter')
imp.aggiungi_sensi(k1, 'noun', {'s': [['A quitter.', '']]})
imp.aggiungi_sensi(k1, 'verb', {'t': 'quitter'})
assert imp.lessemi[k1]['sensi'] == {'s': [['A quitter.', '']], 'p': 'noun'}, imp.lessemi[k1]
assert not imp.stat['voci_con_più_parti_del_discorso'], imp.stat
PY
rm -rf "$PROVA"
# i «Derived terms» delle pagine con più etimologie (TERMINI_DERIVATI): parola, numero dell'etimologia, derivato; non le
# locuzioni, non le pagine di servizio, non le pagine con un'etimologia sola, una riga sola per derivato
PROVA=$(mktemp -d)
cat > "$PROVA/kaikki.jsonl" <<'JSON'
{"word": "boil", "lang_code": "en", "pos": "noun", "etymology_number": 1, "etymology_templates": [{"name": "inh", "args": {"1": "en", "2": "enm", "3": "bile"}, "expansion": "Middle English bile"}], "senses": [{"glosses": ["A localized accumulation of pus."]}], "derived": [{"word": "blind boil"}, {"word": "boilover"}, {"word": "Thesaurus:boil"}]}
{"word": "boil", "lang_code": "en", "pos": "noun", "etymology_number": 2, "etymology_templates": [{"name": "inh", "args": {"1": "en", "2": "enm", "3": "boilen"}, "expansion": "Middle English boilen"}], "senses": [{"glosses": ["The point at which fluid begins to change to a vapour."]}], "derived": [{"word": "boiler"}, {"word": "boilover"}]}
{"word": "boil", "lang_code": "en", "pos": "verb", "etymology_number": 2, "etymology_templates": [{"name": "inh", "args": {"1": "en", "2": "enm", "3": "boilen"}, "expansion": "Middle English boilen"}], "senses": [{"glosses": ["To heat a liquid."], "derived": [{"word": "boiling"}]}], "derived": [{"word": "boiler"}, {"word": "boil"}]}
{"word": "quit", "lang_code": "en", "pos": "verb", "etymology_templates": [{"name": "inh", "args": {"1": "en", "2": "enm", "3": "quiten"}, "expansion": "Middle English quiten"}], "senses": [{"glosses": ["To leave."]}], "derived": [{"word": "quitter"}]}
JSON
LINGUA=en TERMINI_DERIVATI="$PROVA/termini_derivati.tsv" python3 filtra.py "$PROVA/lemmi.jsonl" "$PROVA/glosse.tsv" < "$PROVA/kaikki.jsonl" 2> "$PROVA/registro"
python3 - "$PROVA" <<'PY'
import sys
d = sys.argv[1]
righe = [r.rstrip('\n').split('\t') for r in open(f'{d}/termini_derivati.tsv', encoding='utf-8')]
assert righe == [['boil', '1', 'boilover'], ['boil', '2', 'boiler'], ['boil', '2', 'boilover'], ['boil', '2', 'boiling']], righe
assert 'termini derivati delle pagine con più etimologie: 3 voci, 4 righe' in open(f'{d}/registro', encoding='utf-8').read()
PY
rm -rf "$PROVA"
# le etimologie scritte solo nel testo: la prima menzione diventa un der («From the verb {{m|it|segare}}»)
python3 - <<'PY'
from filtra import menzione_come_der as f
v = {'lang_code': 'it', 'etymology_text': 'From the verb segare.', 'etymology_templates': [{'name': 'm', 'args': {'1': 'it', '2': 'segare'}, 'expansion': 'segare'}]}
assert f(v) == [{'n': 'der', 'a': {'1': 'it', '2': 'it', '3': 'segare'}, 'e': 'segare'}], f(v)
assert f({**v, 'etymology_text': 'Compare segare.'}) == [], 'solo i testi che cominciano con From'
assert f({**v, 'etymology_templates': v['etymology_templates'] + [{'name': 'inh', 'args': {}}]}) == [], 'solo senza modelli etimologici'
d = {'lang_code': 'it', 'etymology_text': 'From dividere, influenced by French devise.', 'etymology_templates': [{'name': 'm', 'args': {'1': 'fr', '2': 'devise'}, 'expansion': 'devise'}]}
assert f(d) == [], 'una menzione fuori dalla prima frase (un\'influenza) non è l\'etimo'
c = {'lang_code': 'it', 'etymology_text': 'From pesce + cane.', 'etymology_templates': [{'name': 'm', 'args': {'1': 'it', '2': 'pesce'}, 'expansion': 'pesce'}]}
assert f(c) == [], 'un composto non è una derivazione dalla prima parte'
# le forme flesse non sono voci: anche quando Wiktionary non marca il senso, la glossa lo dice
from filtra import forma_flessa as ff
s = lambda *g: {'senses': [{'glosses': [x]} for x in g]}
assert ff(s('second-person plural present passive indicative/imperative of contemperō')), 'forma dalla glossa'
assert ff({'senses': [{'glosses': ['genitive singular of nox'], 'form_of': [{'word': 'nox'}]}, {'tags': ['no-gloss']}]}), 'un senso vuoto non salva una forma'
assert not ff(s('perfect passive participle of amō', 'beloved, dear')), 'un senso lessicale e la voce resta'
assert not ff(s('alternative form of riappressare')) and not ff(s('comparative studies')), 'varianti e falsi amici restano'
assert ff(s('to-infinitive of הִכְעִיס (hikh\'ís)')) and ff(s('bare infinitive (infinitive construct or gerund) of יָשַׁב')), 'gli infiniti ebraici sono forme'
assert ff({'senses': [{'tags': ['form-i', 'no-gloss']}], 'head_templates': [{'expansion': 'أُنَّا • (ʔunnā) (form I)\n# first-person'}]}), 'una forma verbale araba senza glossa'
assert not ff({'senses': [{'tags': ['no-gloss']}], 'head_templates': [{'expansion': 'كَتَبَ • (kataba) I'}]}), 'senza glossa ma senza segni di forma: resta'
assert ff(s('construct state of שָׂכָר')) and not ff(s('defective spelling of קיבוץ')), 'lo stato costrutto è una forma, la grafia difettiva una variante'
# {{ety}}/{{etymon}}, il sistema nuovo di Wiktionary, diventa il modello classico equivalente
from filtra import da_ety
assert da_ety({'args': {'1': 'la', '2': ':af', '3': 'audiēns', '4': '-ia'}}, 'la')['args'] == {'1': 'la', '2': 'audiēns', '3': '-ia'}
assert da_ety({'args': {'1': 'it', '2': ':inh', '3': 'la:aquila'}}, 'it')['name'] == 'inh'
assert da_ety({'args': {'1': 'la', '2': ':bor', '3': 'grc:Α', '4': ':influence', '5': 'ett:𐌀'}}, 'la')['args']['3'] == 'Α', ':influence non è un etimo'
assert da_ety({'args': {'1': 'it', '2': ':influence', '3': 'fr:x'}}, 'it') is None
assert da_ety({'args': {'1': 'la', '2': ':af', '3': 'ad<id:to>', '4': 'quiēscō'}}, 'la')['args']['2'] == 'ad-<id:to>', 'il preverbo è un prefisso'
assert da_ety({'args': {'1': 'grc', '2': ':af', '3': 'κατά', '4': 'βαίνω'}}, 'grc')['args']['2'] == 'κατά-'
assert da_ety({'args': {'1': 'la', '2': ':inh', '3': 'itc-pro:<id:x>'}}, 'la') is None, 'un termine vuoto non è un etimo'
from filtra import porta_etimo
assert not porta_etimo({'name': 'suffix', 'args': {'1': 'la', '2': '-ia'}}), '{{suffix|la|-ia}} senza base non dà un etimo: vale {{ety}}'
# la sintassi ad albero di {{ety}}/{{etymon}}: i termini portano la loro etimologia annidata (φωνή, μύω, κριτής, φίλος
# erano cime senza etimologia: l'etimo diventava «<ety:der<ine-pro:*bʰeh₂->>», e il suffisso -τής una parola)
from filtra import radici_ety
fone = {'args': {'1': 'grc', '2': ':inh', '3': 'grk-pro:<alt:*pʰōnā́><ety:der<ine-pro:*bʰeh₂-<id:speak>>>', 'id': 'sound'}}
assert da_ety(fone, 'grc')['args'] == {'1': 'grc', '2': 'grk-pro', '3': '*pʰōnā́'}, da_ety(fone, 'grc')
assert radici_ety(fone, 'grc') == [('ine-pro', '*bʰeh₂-', 'speak')], 'la radice dichiarata nell\'albero, con il suo identificativo'
assert da_ety({'args': {'1': 'grc', '2': ':af', '3': '<alt:κρῐ-><ety:from<κρῑ́νω>>', '4': '-τής'}}, 'grc')['args'] == {'1': 'grc', '2': 'κρῑ́νω', '3': '-τής'}, 'il tema κρῐ- non è una voce: vale κρίνω'
myo = {'args': {'1': 'grc', '2': ':der', '3': 'ine-pro:<alt:*mewH-ye-><ety:from<*mewH->>'}}
assert da_ety(myo, 'grc')['args']['3'] == '*mewH-ye-' and radici_ety(myo, 'grc') == [('ine-pro', '*mewH-', None)], 'il tema *mewH-ye- non è una radice'
filos = {'args': {'1': 'grc', '2': ':inh', '3': 'ine-pro:<alt:*bʰil-o-s><ety:af<*bʰil-><*-os<id:athematic>>>', 'id': 'dear'}}
assert da_ety(filos, 'grc')['args']['3'] == '*bʰil-o-s' and radici_ety(filos, 'grc') == [('ine-pro', '*bʰil-', None)], 'il suffisso *-os non è una radice'
assert radici_ety({'args': {'1': 'it', '2': ':influence', '3': 'ine-pro:*bʰer-'}}, 'it') == [], ':influence non dichiara una radice'
sema = {'args': {'1': 'grc', '2': ':inh<unc:1>', '3': 'grk-pro:<alt:*tsā́mə><ety:inh<ine-pro:<alt:*dʰyéh₂mn̥><ety:af<ine-pro:<alt:*dʰyeh₂-><ety:from<*dʰeyh₂-<pos:root><unc:1>>>><*-mn̥>>>>', '4': ':afeq', '5': '-μα'}}
assert radici_ety(sema, 'grc') == [], 'un\'etimologia incerta (σῆμα) non dichiara una radice'
assert da_ety(sema, 'grc')['args'] == {'1': 'grc', '2': 'grk-pro', '3': '*tsā́mə'}, da_ety(sema, 'grc')
variante = {'args': {'1': 'grc', '2': ':inh', '3': 'ine-pro:<alt:*dʰyéh₂mn̥><ety:af<ine-pro:<alt:*dʰyeh₂-><ety:from<*dʰeyh₂->>><*-mn̥>>'}}
assert radici_ety(variante, 'grc') == [('ine-pro', '*dʰeyh₂-', None)], 'la radice è la più profonda: *dʰyeh₂- viene da *dʰeyh₂-'
assert da_ety({'args': {'1': 'grc', '2': ':from<text:from earlier>', '3': 'ζώῐ̈ον<ety:af<ζώς<ety:from<ζωός><-ῐον>>'}}, 'grc')['args']['3'] == 'ζώῐ̈ον', 'parentesi non chiuse nel dump: resta il termine'
assert da_ety({'args': {'1': 'la', '2': ':af', '3': 'fābula<id:discourse>', '4': '-lus<alt:-la>'}}, 'la')['args'] == {'1': 'la', '2': 'fābula<id:discourse>', '3': '-lus<alt:-la>'}, 'il caso semplice non cambia'
assert porta_etimo({'name': 'inh', 'args': {'1': 'grc', '2': 'grk-pro', '3': '', '4': '*pʰōnā́'}}), 'una forma ricostruita senza pagina è un etimo'
# le varianti senza etimologia: ὄνυμα e προτί (96 parole sotto) erano cime, staccate da ὄνομα e da πρός
from filtra import variante_di
onyma = {'word': 'ὄνυμα', 'lang_code': 'grc', 'senses': [{'glosses': ['Lyric, Aeolic, and Laconian form of ὄνομᾰ (ónomă)']}]}
assert variante_di(onyma) == [{'n': 'variante', 'a': {'1': 'grc', '2': 'ὄνομᾰ'}, 'e': ''}], variante_di(onyma)
assert variante_di({'word': 'προτί', 'lang_code': 'grc', 'senses': [{'glosses': ['Epic form of πρός (prós)']}]})[0]['a']['2'] == 'πρός'
assert variante_di({'word': 'caussa', 'lang_code': 'la', 'senses': [{'glosses': ['x'], 'alt_of': [{'word': 'causa'}]}]})[0]['a']['2'] == 'causa', 'alt_of di Kaikki'
assert variante_di({'word': 'color', 'lang_code': 'en', 'senses': [{'glosses': ['x'], 'alt_of': [{'word': 'colour'}]}]}) == [], 'solo nelle lingue che entrano intere'
assert variante_di({'word': 'x', 'lang_code': 'grc', 'senses': [{'glosses': ['Epic form of πρός']}, {'glosses': ['Doric form of ποτί']}]}) == [], 'due parole diverse: nessuna variante'
assert variante_di({'word': 'x', 'lang_code': 'grc', 'senses': [{'glosses': ['Epic form of πρός']}, {'glosses': ['a river']}]}) == [], 'un senso proprio: non è solo una variante'
assert variante_di({'word': 'amamus', 'lang_code': 'la', 'senses': [{'glosses': ['first-person plural of amo'], 'form_of': [{'word': 'amo'}]}]}) == [], 'una forma flessa non è una variante'
assert not porta_etimo({'name': 'suffix', 'args': {'1': 'grc', '2': '', '3': 'τής'}}), '{{suffix|grc||τής}} non ha una base'
assert not porta_etimo({'name': 'der', 'args': {'1': 'grc', '2': 'qsb-grc', '3': '-'}}), 'il sostrato senza parola non è un etimo'
# più forme in <alt:>: la prima; una frase al posto del termine non è un etimo
from filtra import termine_ety, base_dalla_menzione, prima_forma
assert termine_ety('itc-ala:<alt:*iowos, *iowez->', 'la')[:2] == ('itc-ala', '*iowos') and termine_ety('ine-pro:<alt:*h₂ér-ti-s ~ *h₂r̥-téy-s>', 'x')[1] == '*h₂ér-ti-s'
assert prima_forma('*kérp-t ` *kr̥p-énti') == '*kérp-t', 'due forme separate dall’accento grave'
assert da_ety({'args': {'1': 'la', '2': ':from', '3': 'trivius and trivium'}}, 'la') is None, 'una frase non è un etimo'
# «lie + -ing» scritto {{m|en|lie}} {{suffix|en||ing}}: la base è la menzione che precede
lying = {'etymology_templates': [{'name': 'm', 'args': {'1': 'en', '2': 'lie', '4': 'to rest'}}, {'name': 'suffix', 'args': {'1': 'en', '2': '', '3': 'ing'}}]}
assert base_dalla_menzione(lying, 'en')['args'] == {'1': 'en', '2': 'lie', '3': '-ing'}
prec = {'etymology_templates': [{'name': 'm', 'args': {'1': 'it', '2': 'precoce'}}, {'name': 'm', 'args': {'1': 'it', '2': '-izzare'}}, {'name': 'suf', 'args': {'1': 'it', '2': '', '3': 'ante'}}]}
assert base_dalla_menzione(prec, 'it')['args']['2'] == 'precoce', 'un affisso menzionato non è la base'
sed = {'etymology_templates': [{'name': 'der', 'args': {'1': 'en', '2': 'la', '3': '', '4': 'sēduct-'}}, {'name': 'm', 'args': {'1': 'la', '2': 'sēdūcere'}}, {'name': 'suffix', 'args': {'1': 'en', '2': '', '3': 'ive'}}]}
assert base_dalla_menzione(sed, 'en')['args'] == {'1': 'en', '2': 'la:sēdūcere', '3': '-ive'}
assert base_dalla_menzione({'etymology_templates': [{'name': 'suffix', 'args': {'1': 'it', '2': '', '3': 'metro'}}]}, 'it') is None, 'senza una menzione il suffisso resta solo'
assert porta_etimo({'name': 'suffix', 'args': {'1': 'la', '2': 'audiēns', '3': 'ia'}}) and porta_etimo({'name': 'inh', 'args': {'1': 'it', '2': 'la', '3': 'aquila'}})
from wiktionary import lemma_valido, senza_albero
# l'albero etimologico appiattito prima del testo di Wiktionary non è testo
assert senza_albero('Etymology tree Latin obstruō Proto-Indo-European *-tis Latin -tiō Latin obstrūctiō From obstruō + -tiō.') == 'From obstruō + -tiō.'
assert senza_albero('Etymology tree Proto-Indo-European *dem- Latin dominus Latin dominiumder') == ''
assert senza_albero('From Latin carō.') == 'From Latin carō.' and senza_albero('') == ''
assert senza_albero('PIE word  *wisós Etymology tree Proto-Indo-European *weys- Latin virus From Proto-Italic *weizos.') == 'From Proto-Italic *weizos.'
t = 'From Old English cyningdōm, from Proto-Germanic *kuningadōmaz. Equivalent to king + -dom. Etymology tree Proto-Indo-European *ǵenh₁- English kingdom'
assert senza_albero(t) == t[:t.index(' Etymology tree')], senza_albero(t)
assert not lemma_valido('itc-pro', '', True) and not lemma_valido('ine-pro', '*', True), 'un lemma vuoto non è una voce'
from filtra import lemma_della_forma as lf
assert lf(s('second-person plural present passive indicative/imperative of contemperō')) == ('contemperō', ['second-person', 'plural', 'present', 'passive', 'indicative', 'imperative'])
assert lf({'senses': [{'glosses': ['g'], 'form_of': [{'word': 'nox'}], 'tags': ['genitive']}]}) == ('nox', ['genitive'])
assert lf(s('genitive singular uncontracted of ζεῦγος (zeûgos)'))[0] == 'ζεῦγος'
# le catene non si rovesciano: una radice non ha etimi automatici, una parola non deriva da una lingua figlia
from wiktionary import Importatore
def arco(imp, esito, etimo, h=None):
    h = h or esito + '#wikt'
    imp.ipotesi[h] = {'chiave': h, 'esito': esito, 'etichetta': 'Wiktionary', 'stato': 'accolta', 'confidenza': 3, 'origine': 'etimo', 'nota': None}
    imp.relazioni.append({'chiave': h + '#0', 'ipotesi': h, 'etimo': etimo, 'esito': esito, 'tipo': 'generico', 'ordine': 1, 'affisso': None, 'conf': 3, 'forma': None})
ha = lambda imp, k: any(h['esito'] == k for h in imp.ipotesi.values())
imp = Importatore()
steh, stn = imp.lessema('ine-pro', '*steh₂-'), imp.lessema('ine-pro', '*stnéh₂ti')
kais, caes = imp.lessema('gem-pro', '*kaisaraz'), imp.lessema('la', 'Caesar')
imp.intermedi[steh][(stn, 'generico', 3, None)] += 1
imp.intermedi[kais][(caes, 'prestito', 3, None)] += 1
imp.risolvi_intermedi()
assert not ha(imp, steh), '*steh₂- non deriva dal suo derivato *stnéh₂ti'
tema, meh = imp.lessema('ine-pro', '*meh₂-tu-'), imp.lessema('ine-pro', '*meh₂-')
arco(imp, tema, meh)
imp.togli_archi_impossibili()
assert ha(imp, tema), 'un tema (*meh₂-tu-) deriva dalla sua radice (*meh₂-)'
assert ha(imp, kais), '*kaisaraz < Caesar resta: un prestito dal latino al germanico è possibile'
boln, palla = imp.lessema('ine-pro', '*bʰolnós'), imp.lessema('lng', '*palla')
laudo, lodare = imp.lessema('la', 'laudo'), imp.lessema('it', 'lodare')
arco(imp, boln, palla); arco(imp, laudo, lodare)
imp.togli_archi_impossibili()
assert not ha(imp, boln) and not ha(imp, laudo), 'nessuna parola deriva da una lingua figlia della sua'
# carne: dal nodo generico *(s)ker- alla radice dichiarata *(s)ker-@cut, se tutte le parole sotto concordano
imp = Importatore()
carne, caro, karo = imp.lessema('it', 'carne'), imp.lessema('la', 'caro'), imp.lessema('itc-pro', '*karō')
gen, cut, turn = imp.lessema('ine-pro', '*(s)ker-'), imp.lessema('ine-pro', '*(s)ker-', ident='cut'), imp.lessema('ine-pro', '*(s)ker-', ident='turn')
corte, cors = imp.lessema('it', 'cortina'), imp.lessema('itc-pro', '*korts')
arco(imp, carne, caro); arco(imp, caro, karo); arco(imp, karo, gen); arco(imp, corte, cors); arco(imp, cors, gen)
imp.radici = {(carne, cut), (corte, turn), (corte, cut)}
imp.precisa_omografe()
etimo = {r['esito']: r['etimo'] for r in imp.relazioni}
assert etimo[karo] == cut, '*karō punta a *(s)ker- «tagliare»'
assert etimo[cors] == gen, 'con dichiarazioni discordi l\'arco resta sul nodo generico'
# la glossa con cui una pagina cita il nodo generico porta a una sola omografa: la regola vale solo se, misurata sugli
# archi che le dichiarazioni decidono, concorda abbastanza spesso; una glossa che si lega a due omografe non decide
import wiktionary
def omografe_per_glossa(soglia):
    wiktionary.OMOGRAFE_PER_GLOSSA = soglia
    imp = Importatore()
    gen, cut, turn = imp.lessema('ine-pro', '*(s)ker-'), imp.lessema('ine-pro', '*(s)ker-', ident='cut'), imp.lessema('ine-pro', '*(s)ker-', ident='turn')
    imp.lessemi[turn]['glosse']['to turn, bend'] += 1
    curtus, corona, crux = imp.lessema('la', 'curtus'), imp.lessema('la', 'corona'), imp.lessema('la', 'crux')
    arco(imp, curtus, gen); arco(imp, corona, gen); arco(imp, crux, gen)
    imp.glossa_arco = {(curtus, gen): 'to cut off', (corona, gen): 'to bend; to turn', (crux, gen): 'to turn; to cut'}
    imp.radici = {(curtus, cut)}
    imp.precisa_omografe()
    return imp, {r['esito']: r['etimo'] for r in imp.relazioni}, (gen, cut, turn, curtus, corona, crux)
imp, etimo, (gen, cut, turn, curtus, corona, crux) = omografe_per_glossa((50, 0.9))
assert etimo[curtus] == cut and etimo[corona] == gen and etimo[crux] == gen, 'una prova sola non basta: la glossa non sposta archi'
assert (imp.stat['omografe_glossa_concorde'], imp.stat['omografe_glossa_in_attesa'], imp.stat['omografe_glossa_non_decide']) == (1, 1, 1), dict(imp.stat)
imp, etimo, (gen, cut, turn, curtus, corona, crux) = omografe_per_glossa((1, 0.9))
assert etimo[corona] == turn and etimo[crux] == gen, 'misurata, la glossa «to bend; to turn» porta a *(s)ker- «girare»; «to turn; to cut» non decide'
wiktionary.OMOGRAFE_PER_GLOSSA = (50, 0.9)
# il campo di senso delle omografe: senza la glossa della citazione vale la glossa della parola che cita la radice
# (*kaput «head» < *kap-: *kap-@head «head, cap, hat»), misurata come la regola delle glosse e mai contro le dichiarazioni
from wiktionary import parole as _parole
def omografe_per_campo(soglia):
    wiktionary.OMOGRAFE_PER_CAMPO = soglia
    imp = Importatore()
    gen, testa, prendo = imp.lessema('ine-pro', '*kap-'), imp.lessema('ine-pro', '*kap-', ident='head'), imp.lessema('ine-pro', '*kap-', ident='seize')
    imp.campi = {testa: _parole('head, cap, hat, cloak, cover'), prendo: _parole('seize, grasp, take, catch, hold')}
    kaput, kapio, haft = imp.lessema('itc-pro', '*kaput', glossa='head'), imp.lessema('itc-pro', '*kapiō', glossa='to take'), imp.lessema('gem-pro', '*haftaz', glossa='captive, seized')
    neutro = imp.lessema('gem-pro', '*hōbą', glossa='hoof')
    for k in (kaput, kapio, haft, neutro):
        arco(imp, k, gen)
    imp.radici = {(haft, prendo)}
    imp.precisa_omografe()
    return imp, {r['esito']: r['etimo'] for r in imp.relazioni}, (gen, testa, prendo, kaput, kapio, haft, neutro)
imp, etimo, (gen, testa, prendo, kaput, kapio, haft, neutro) = omografe_per_campo((50, 0.9))
assert etimo[haft] == prendo and etimo[kaput] == gen, 'senza misura il campo non sposta archi'
assert imp.stat['omografe_campo_in_attesa'] == 2, dict(imp.stat)
imp, etimo, (gen, testa, prendo, kaput, kapio, haft, neutro) = omografe_per_campo((0, 0.9))
assert etimo[kaput] == testa and etimo[kapio] == prendo and etimo[neutro] == gen, ('il campo sceglie; «hoof» non decide', etimo)
# un arco che la dichiarazione decide entra nella misura del campo (*kapiō «to take», dichiarato *kap-@seize)
wiktionary.OMOGRAFE_PER_CAMPO = (50, 0.9)
imp = Importatore()
gen, testa, prendo = imp.lessema('ine-pro', '*kap-'), imp.lessema('ine-pro', '*kap-', ident='head'), imp.lessema('ine-pro', '*kap-', ident='seize')
imp.campi = {testa: _parole('head, cap, hat'), prendo: _parole('seize, grasp, take')}
kapio = imp.lessema('itc-pro', '*kapiō', glossa='to take')
arco(imp, kapio, gen)
imp.radici = {(kapio, prendo)}
imp.precisa_omografe()
assert imp.stat['omografe_campo_concorde'] == 1 and [r['etimo'] for r in imp.relazioni] == [prendo], dict(imp.stat)
# audientia: il ripiego sulla radice dichiarata non sceglie a caso tra due radici
imp = Importatore()
aud, audience = imp.lessema('la', 'audientia'), imp.lessema('it', 'audience')
h2ew, dheh1 = imp.lessema('ine-pro', '*h₂ew-', ident='perceive'), imp.lessema('ine-pro', '*dʰeh₁-')
arco(imp, audience, aud)
imp.radici = {(audience, h2ew), (audience, dheh1)}
imp.chiudi_su_radici()
assert not ha(imp, aud), 'due radici dichiarate alla pari: nessun legame'
# quintal dichiara la radice araba di qinṭār, che sta a metà della sua catena: centum, in cima, non ci si lega
imp = Importatore()
quintal, qintar, centum = imp.lessema('en', 'quintal'), imp.lessema('ar', 'قنطار'), imp.lessema('la', 'centum')
qntr = imp.lessema('ar', 'ق ن ط ر')
arco(imp, quintal, qintar); arco(imp, qintar, centum)
imp.radici = {(quintal, qntr)}
imp.chiudi_su_radici()
assert not ha(imp, centum), 'la radice di una parola a metà della catena non va in cima'
# una forma ricostruita non deriva dalla radice di una lingua attestata
imp = Importatore()
km, cento, qntr = imp.lessema('ine-pro', '*ḱm̥tóm'), imp.lessema('it', 'cento'), imp.lessema('ar', 'ق ن ط ر')
arco(imp, cento, km)
imp.radici = {(cento, qntr)}
imp.chiudi_su_radici()
assert not ha(imp, km), '*ḱm̥tóm non viene da una radice araba'
# una cima grande non si lega per il voto di una sola parola che le sta sotto (immaterial e *méh₂tēr); una piccola sì,
# e la cima che dichiara da sé la sua radice si lega comunque
imp = Importatore()
mater, h2el = imp.lessema('ine-pro', '*méh₂tēr'), imp.lessema('ine-pro', '*h₂el-')
figli = [imp.lessema('la', f'parola{i}') for i in range(12)]
for f in figli:
    arco(imp, f, mater)
imp.radici = {(figli[0], h2el)}
imp.chiudi_su_radici()
assert not ha(imp, mater), 'una cima con dieci parole sotto non si lega per un voto solo'
imp = Importatore()
olens, olente, h3ed = imp.lessema('la', 'olens'), imp.lessema('it', 'olente'), imp.lessema('ine-pro', '*h₃ed-')
arco(imp, olente, olens)
imp.radici = {(olente, h3ed)}
imp.chiudi_su_radici()
assert ha(imp, olens), 'una cima piccola si lega anche per un voto solo'
imp = Importatore()
mater, h2el = imp.lessema('ine-pro', '*méh₂tēr'), imp.lessema('ine-pro', '*meh₂-')
figli = [imp.lessema('la', f'parola{i}') for i in range(12)]
for f in figli:
    arco(imp, f, mater)
imp.radici = {(mater, h2el)}
imp.chiudi_su_radici()
assert ha(imp, mater), 'una cima che dichiara da sé la sua radice si lega anche se è grande'
# la stessa radice in una protolingua intermedia, dichiarata insieme all'altra, non è una rivale (*wardah: *Hwerdʰ- e iir-pro:*Hwardʰ-);
# dichiarata da sola sì. E in un pareggio vale la radice che la pagina della cima dichiara da sé (ver² «case»: *wes-, non *wer- di var)
def _due_radici(protolingua, insieme, della_cima):
    imp = Importatore()
    cima = imp.lessema('ira-pro' if protolingua == 'iir-pro' else 'non', '*wardah' if protolingua == 'iir-pro' else 'ver')
    prima, altra = imp.lessema('ine-pro', '*Hwerdʰ-'), imp.lessema(protolingua, '*Hwardʰ-')
    figli = [imp.lessema('fa', f'parola{i}') for i in range(8)]
    for f in figli:
        arco(imp, f, cima)
    imp.radici = {(f, prima) for f in figli[:4]} | {(f, altra) for f in (figli[:3] if insieme else figli[4:7])}
    if della_cima:
        imp.radici |= {(cima, altra)}
    imp.chiudi_su_radici()
    return [imp.lessemi[r['etimo']]['lingua'] + ':' + imp.lessemi[r['etimo']]['lemma'] for r in imp.relazioni if r['esito'] == cima]
assert _due_radici('iir-pro', True, False) == ['ine-pro:*Hwerdʰ-'.replace('*', '')] and _due_radici('iir-pro', False, False) == [], \
    (_due_radici('iir-pro', True, False), _due_radici('iir-pro', False, False))
assert _due_radici('ine-pro', True, True) == ['ine-pro:Hwardʰ-'] and _due_radici('ine-pro', True, False) == [], _due_radici('ine-pro', True, True)
# il tema in cima alla teoria di una parola prende da lì la radice, e non la prende una seconda volta come cima con i voti delle
# sue parole: due passaggi con la stessa chiave fermavano il giro, ma solo se le radici dichiarate (un insieme, ora in ordine
# alfabetico) uscivano prima dalla teoria e poi dal voto (*bʰólǵʰ-i-s, 24 dicembre 2026)
for _lingua in ('enm', 'sco'):
    imp = Importatore()
    tema, bhelgh = imp.lessema('ine-pro', '*bʰólǵʰ-i-s'), imp.lessema('ine-pro', '*bʰelǵʰ-')
    belu, barjhis = imp.lessema(_lingua, 'belu'), imp.lessema('iir-pro', '*bʰarȷ́ʰíš')
    arco(imp, barjhis, tema)
    arco(imp, belu, tema, belu + '#wikt-o1')
    imp.ipotesi[belu + '#wikt-o1']['stato'] = 'alternativa'
    imp.radici = {(belu, bhelgh), (barjhis, bhelgh)}
    imp.chiudi_su_radici()
    assert [r['etimo'] for r in imp.relazioni if r['esito'] == tema] == [bhelgh], (_lingua, [r for r in imp.relazioni if r['esito'] == tema])
# una parola con la sua pagina, che non dichiara una radice, non la prende da due voti lontani se non ne ha la forma intera,
# laringali comprese: *h₁nómn̥ «nome» stava sotto *nem-, *pótis «signore» sotto *peh₃- «bere», *h₁en (la pagina è *h₁én)
# sotto *h₂en-. *pénkʷe resta sotto *penkʷ-; senza una pagina, con il voto di un figlio o con sette voti il ripiego vale
from wiktionary import ha_la_forma_intera, senza_accento, VOTI_SENZA_LA_FORMA, primo_antenato, nome_pagina
def _voti_lontani(parola, radice, pagine, voti=2, diretto=False):
    imp = Importatore()
    imp.chiusura['ine-pro'] = {'lemmi': {nome_pagina('ine-pro', x) for x in pagine}, 'ricostruite': {}}
    cima, r = imp.lessema('ine-pro', parola), imp.lessema('ine-pro', radice)
    imp.radici = set()
    for i in range(12):
        figlio, nipote = imp.lessema('la', f'figlio{i}'), imp.lessema('it', f'nipote{i}')
        arco(imp, figlio, cima)
        arco(imp, nipote, figlio)
        if i < voti:
            imp.radici.add((figlio if diretto else nipote, r))
    imp.chiudi_su_radici()
    return ha(imp, cima), imp.stat['radici_senza_la_forma_intera']
for _p, _r, _pag in [('*h₁nómn̥', '*nem-', ['h₁nómn̥']), ('*pótis', '*peh₃-', ['pótis']), ('*h₁en', '*h₂en-', ['h₁én']),
                     ('*ǵénus', '*ǵneh₃-', ['ǵénus'])]:
    assert _voti_lontani(_p, _r, _pag) == (False, 1), f'{_p} non ha la forma intera di {_r}'
    assert _voti_lontani(_p, _r, []) == (True, 0), f'{_p}, senza una pagina, tiene il ripiego'
    assert _voti_lontani(_p, _r, _pag, voti=VOTI_SENZA_LA_FORMA) == (True, 0), 'sette voti bastano'
    assert _voti_lontani(_p, _r, _pag, diretto=True) == (True, 0), 'il voto di un figlio vale'
assert _voti_lontani('*pénkʷe', '*penkʷ-', ['pénkʷe']) == (True, 0), '*pénkʷe resta sotto *penkʷ-'
assert all(ha_la_forma_intera(a, b) for a, b in [('*h₂ŕ̥tḱos', '*h₂retḱ-'), ('*pī́ts', '*peyH-'), ('*snḗh₁wr̥', '*(s)neh₁-'),
                                                 ('*stnéh₂ti', '*steh₂-'), ('*suHnús', '*sewH-'), ('*teh₂', '*(s)teh₂-')])
assert (senza_accento('*h₁én'), senza_accento('*h₂ŕ̥tḱos'), senza_accento('*ḱḿ̥tóm')) == ('*h₁en', '*h₂r̥tḱos', '*ḱm̥tom')
# il protoalbanese (sqj-pro) discende dall'indoeuropeo e l'albanese dal protoalbanese: *túh₂ «tu» non viene da *twā, e
# l'eredità ty < *twā resta
imp = Importatore()
tuh2, twa, ty = imp.lessema('ine-pro', '*túh₂'), imp.lessema('sqj-pro', '*twā'), imp.lessema('sq', 'ty')
assert imp.arco_impossibile(twa, tuh2) == 'etimo_in_una_lingua_figlia' and not imp.arco_impossibile(tuh2, twa)
assert not imp.eredita_impossibile(twa, ty, 'eredita') and not imp.eredita_impossibile(tuh2, twa, 'eredita')
assert primo_antenato('sq', {'sq', 'sqj-pro', 'ine-pro'}) == 'sqj-pro'
# le etimologie del Lewis & Short e dell'LSJ (filtra_perseus.py --etimi): la base, il composto, il prefisso; non le radici
# né i confronti con parole affini
import xml.etree.ElementTree as ET
from filtra_perseus import etimo_ls, etimo_lsj
E = ET.fromstring
assert etimo_ls(E('<etym>anguis</etym>')) == [('la', 'anguis', 'derivazione', None)]
assert etimo_ls(E('<etym>anguis-coma</etym>')) == [('la', 'anguis', 'composizione', None), ('la', 'coma', 'composizione', None)]
assert etimo_ls(E('<etym>ab-dūco</etym>')) == [('la', 'duco', 'derivazione', 'ab-')], 'il prefisso resta un affisso, la catena va alla base'
assert etimo_ls(E('<etym>root ten; v. teneo</etym>')) is None and etimo_ls(E('<etym>Sanscr. tris; cf. tres</etym>')) is None
assert etimo_ls(E('<etym>Gr. <foreign lang="greek">ἄροτρον</foreign></etym>')) is None, 'aratrum e ἄροτρον sono affini, non un prestito'
assert etimo_lsj(E('<etym lang="greek">a)gei/rw</etym>')) == [('grc', 'ἀγείρω', 'derivazione', None)]
assert etimo_lsj(E('<etym lang="greek">gai=a, gh=</etym>'))[0][1:3] == ('γαῖα', 'generico')
assert etimo_lsj(E('<etym lang="greek">kata-</etym>')) is None
# l'analisi della forma: prefisso e base nota, mai un nome proprio come base, ἀ- privativo solo davanti a consonante,
# i prefissi latini assimilati solo davanti alla loro consonante; niente per le voci che hanno già un'etimologia
from analisi_composti import analizza
voci = [('g1', 'grc', 'καταδάπτω', 'v.'), ('g2', 'grc', 'δάπτω', 'v.'), ('g3', 'grc', 'ἐπικάρπιος', None), ('g4', 'grc', 'Κάρπιος', 'np'),
        ('g5', 'grc', 'ἀεργός', None), ('g6', 'grc', 'ἐργός', None), ('g7', 'grc', 'ἐφίστημι', 'v.'), ('g8', 'grc', 'ἵστημι', 'v.'),
        ('l1', 'la', 'transtollo', 'v.'), ('l2', 'la', 'tollo', 'v.'), ('l3', 'la', 'affero', 'v.'), ('l4', 'la', 'fero', 'v.'),
        ('l5', 'la', 'acfero', 'v.'), ('l6', 'la', 'perlego', 'v.'), ('l7', 'la', 'lego', 'v.')]
righe, _ = analizza(voci, {'l6'})
trovate = {r[2]: (r[5], r[7]) for r in righe}
assert trovate.get('καταδάπτω') == ('δάπτω', 'κατα-') and trovate.get('ἐφίστημι') == ('ἵστημι', 'ἐφ-'), trovate
assert trovate.get('transtollo') == ('tollo', 'trans-') and trovate.get('affero') == ('fero', 'ad-'), trovate
assert 'ἐπικάρπιος' not in trovate and 'ἀεργός' not in trovate and 'acfero' not in trovate and 'perlego' not in trovate, trovate
# greco: suffissi regolari e composti di due parole note con -ο-; non i composti con elisione o parole corte
voci = [('s1', 'grc', 'σκοτίζω', 'v.'), ('s2', 'grc', 'σκότος', None), ('s3', 'grc', 'μοσχομάγειρος', None), ('s4', 'grc', 'μόσχος', None),
        ('s5', 'grc', 'μάγειρος', None), ('s6', 'grc', 'ἄκραντος', None), ('s7', 'grc', 'ἄκρος', None), ('s8', 'grc', 'ἄντος', None)]
righe, _ = analizza(voci, set())
per = {}
for r in righe:
    per.setdefault(r[2], []).append((r[5], r[6], r[7]))
assert per.get('σκοτίζω') == [('σκότος', 'derivazione', '-ίζω')], per
assert per.get('μοσχομάγειρος') == [('μόσχος', 'composizione', None), ('μάγειρος', 'composizione', None)], per
assert 'ἄκραντος' not in per, per
# una radice ricostruita è la base del suo derivato, non un prefisso; un suffisso ricostruito resta un affisso
from wiktionary import e_affisso
assert e_affisso('-ente') and e_affisso('ab-') and e_affisso('*-eti') and not e_affisso('*bʰer-') and not e_affisso('casa')
imp = Importatore()
imp.voce({'w': '*bʰéreti', 'l': 'ine-pro', 'rec': True, 'tpl': [{'n': 'af', 'a': {'1': 'ine-pro', '2': '*bʰer-', '3': '*-eti'}, 'e': ''}]},
         lingua_voce='ine-pro', parola='*bʰéreti')
archi = [(r['etimo'], r['affisso']) for r in imp.relazioni if r['esito'] == imp.lessema('ine-pro', '*bʰéreti')]
assert archi == [(imp.lessema('ine-pro', '*bʰer-'), '*-eti')], archi
# le etimologie discusse hanno tutte le loro ipotesi: le proposte elencate, l'ipotesi dichiarata alternativa, due ipotesi
# dubbie in fila sono ipotesi alternative (certezza al massimo 2), non una composizione o una catena accolta
def ipotesi_di(lingua, parola, testo, modelli, **kw):
    imp_x = Importatore()
    imp_x.voce({'w': parola, 'l': lingua, 't': testo, 'tpl': [{'n': n, 'a': a, 'e': e} for n, a, e in modelli], **kw},
               lingua_voce=lingua, parola=parola)
    imp_x.promuovi_alternative()
    k0 = imp_x.lessema(lingua, parola)
    return {h['etichetta']: (h['stato'], h['confidenza'], h['origine'],
                             [imp_x.lessemi[r['etimo']]['lemma'] for r in imp_x.relazioni if r['ipotesi'] == h['chiave']])
            for h in imp_x.ipotesi.values() if h['esito'] == k0}
h = ipotesi_di('la', 'laedo', "Of uncertain origin; proposed derivations include:\n* From a Proto-Indo-European root common to Ancient "
               "Greek λίθος (líthos, “stone”).\n* From Proto-Indo-European *slaid-, *sled-, a root common to Proto-Germanic *slītaną.\n"
               "* From Proto-Indo-European *deh₂y-dʰeh₁-e/o- (“to put in one's share”), a compound of *deh₂y- + *dʰeh₁-.",
               [('der', {'1': 'la', '2': 'ine-pro', '3': '*slaid-'}, 'Proto-Indo-European *slaid-'),
                ('der', {'1': 'la', '2': 'ine-pro', '3': '*deh₂y-dʰeh₁-e/o-'}, "Proto-Indo-European *deh₂y-dʰeh₁-e/o- (“to put in one's share”)"),
                ('af', {'1': 'ine-pro', '2': '*deh₂y-', '3': '*dʰeh₁-'}, '*deh₂y- + *dʰeh₁-')])
assert h == {'Wiktionary': ('accolta', 1, 'ignota', []), 'Wiktionary (altra ipotesi 1)': ('alternativa', 1, 'etimo', ['slaid-'])}, \
    f'laedo: le proposte sono alternative, e *deh₂y- + *dʰeh₁- è il composto di *deh₂y-dʰeh₁-e/o-, non di laedo: {h}'
h = ipotesi_di('fr', 'camion', "Unknown origin, however, most likely early 19th century. Possibly from chemin (“way, route”), see Spanish "
               "camino, or from Latin chamūlcus (“chariot”), from Ancient Greek χᾰμουλκός (khămoulkós, “crane”), from χθών (khthṓn, "
               "“earth, ground”) + ἑλκέω (helkéō, “to drag”).",
               [('af', {'1': 'grc', '2': 'χθών', '3': 'ἑλκέω'}, 'χθών (khthṓn, “earth, ground”) + ἑλκέω (helkéō, “to drag”)')])
assert h == {'Wiktionary': ('accolta', 1, 'ignota', [])}, f'camion: χθών + ἑλκέω è il composto di χαμουλκός: {h}'
h = ipotesi_di('la', 'ploro', "Uncertain, though possibly sound-symbolically motivated in formation. An alternative theory taking the word "
               "as a dissimilation of an unattested *prōrāre < *prō ōrāre, i.e. from prō (“for”) + ōrō (“to orate, plead”), appears "
               "strange and unlikely. Perhaps from Proto-Indo-European *pleh₃(w)- (“to flow”).",
               [('af', {'1': 'la', '2': 'prō', '3': 'ōrō'}, 'prō (“for”) + ōrō (“to orate, plead”)'),
                ('der', {'1': 'la', '2': 'ine-pro', '3': '*pleh₃(w)-'}, 'Proto-Indo-European *pleh₃(w)- (“to flow”)')])
assert h == {'Wiktionary': ('accolta', 1, 'etimo', ['pleh₃(w)-'])}, f'ploro non è prō + ōrō, il composto di *prō ōrāre: {h}'
h = ipotesi_di('la', 'portio', "Traditionally related to the same root as pars, possibly from Proto-Indo-European *perh₂- (“to sell”). "
               "De Vaan offers an alternative etymology where portiō would instead be a dissimilated and syncopated compound of prō + "
               "ratiō: prō ratiōne > prōrtiōne > portiōne.", [('af', {'1': 'la', '2': 'prō', '3': 'ratiō'}, 'prō + ratiō')])
assert h == {'Wiktionary (altra ipotesi 1)': ('accolta', 2, 'etimo', ['pro', 'ratio'])}, f'portio = prō + ratiō è l\'ipotesi alternativa: {h}'
# due sezioni della stessa etimologia (nome e verbo) con le sole alternative: le relazioni si scrivono una volta
imp_x = Importatore()
for pos in ('noun', 'verb'):
    imp_x.voce({'w': 'portio', 'l': 'la', 'p': pos, 't': "Traditionally related to the same root as pars, possibly from Proto-Indo-European "
                "*perh₂- (“to sell”). De Vaan offers an alternative etymology where portiō would instead be a dissimilated and syncopated "
                "compound of prō + ratiō: prō ratiōne > prōrtiōne > portiōne.",
                'tpl': [{'n': 'af', 'a': {'1': 'la', '2': 'prō', '3': 'ratiō'}, 'e': 'prō + ratiō'}]}, lingua_voce='la', parola='portio')
chiavi = [r['chiave'] for r in imp_x.relazioni]
assert len(chiavi) == len(set(chiavi)) == 2, f'portio letta due volte: relazioni doppie {chiavi}'
h = ipotesi_di('cel-pro', '*ānniyos', "Uncertain. Possibly from unattested *āno- + *-no- + *-yos, from Proto-Indo-European *h₁eh₂no-s "
               "(“ring”), cognate with Latin ānus (“ring, anus”).",
               [('af', {'1': 'cel-pro', '2': '*-nos', '3': '*-yos'}, '*-no- + *-yos'),
                ('der', {'1': 'cel-pro', '2': 'ine-pro', '3': '*h₁eh₂no-s'}, 'Proto-Indo-European *h₁eh₂no-s (“ring”)')], rec=True)
assert h == {'Wiktionary': ('accolta', 1, 'etimo', ['h₁eh₂no-s'])}, f'*-nos + *-yos non è un composto: {h}'
h = ipotesi_di('ine-pro', '*bʰréh₂tēr', "There have been multiple attempts to etymologize this word. Ultimately, the word is likely "
               "extraordinarily ancient within the history of PIE, and none of the speculation regarding its origin is convincing. "
               "Etymology proposals\n* Pinault proposed that the term reflects a noun *bʰréh₂ (“group of males”) + *-tēr. The form "
               "*bʰréh₂ would itself derive from *bʰer- (“to carry”) + *-éh₂.\n* Szemerényi suggests that the term might consist of "
               "*bʰer- (“to bear”) + *h₂eh₁ter- (“fire”).",
               [('af', {'1': 'ine-pro', '2': '*bʰer-', '3': '*-éh₂'}, '*bʰer- (“to carry”) + *-éh₂'),
                ('af', {'1': 'ine-pro', '2': '*bʰer-', '3': '*h₂eh₁ter-'}, '*bʰer- (“to bear”) + *h₂eh₁ter- (“fire”)')], rec=True)
assert h == {'Wiktionary': ('alternativa', 1, 'ignota', []), 'Wiktionary (altra ipotesi 1)': ('alternativa', 1, 'etimo', ['bʰer-', 'h₂eh₁ter-'])}, \
    f'*bʰréh₂tēr: nessuna proposta convince, e *bʰer- + *-éh₂ spiega *bʰréh₂: {h}'
h = ipotesi_di('en', 'newbie', "Uncertain — perhaps an alteration of newie with intrusive b (compare freebie); possibly a blend of "
               "newborn + baby; or perhaps a shortening of new boy or new beginner.",
               [('blend', {'1': 'en', '2': 'newborn', '3': 'baby'}, 'newborn + baby')])
assert h == {'Wiktionary': ('accolta', 1, 'ignota', []), 'Wiktionary (altra ipotesi 1)': ('alternativa', 1, 'etimo', ['newborn', 'baby'])}, \
    f'newbie: la seconda ipotesi dubbia non è la principale: {h}'
h = ipotesi_di('pt', 'fardo', "Probably from Arabic فَرْد (fard, “one of a pair”), as applied to saddlebags. Alternative theories include "
               "Arabic فَرْض (farḍ, “crease”) and Latin fartus (“filled”).",
               [('der', {'1': 'pt', '2': 'ar', '3': 'فَرْد'}, 'Arabic فَرْد (fard, “one of a pair”)'),
                ('der', {'1': 'pt', '2': 'ar', '3': 'فَرْض'}, 'Arabic فَرْض (farḍ, “crease”)'), ('der', {'1': 'pt', '2': 'la', '3': 'fartus'}, 'Latin fartus (“filled”)')])
assert h['Wiktionary'][:2] == ('accolta', 3) and h['Wiktionary (altra ipotesi 2)'] == ('alternativa', 2, 'etimo', ['fartus']), \
    f'fardo: le altre proposte stanno accanto alla principale: {h}'
h = ipotesi_di('la', 'creper', "From Proto-Italic *krepros. Further origin uncertain; proposed derivations include: * From Proto-Indo-European *kʷrep-.",
               [('inh', {'1': 'la', '2': 'itc-pro', '3': '*krepros'}, 'Proto-Italic *krepros'), ('der', {'1': 'la', '2': 'ine-pro', '3': '*kʷrep-'}, 'Proto-Indo-European *kʷrep-')])
assert list(h) == ['Wiktionary'] and h['Wiktionary'][3] == ['krepros'], f'le proposte sull\'origine di *krepros non sono ipotesi su creper: {h}'
# un composto vero resta tale, e quello introdotto da «Alternatively» è un'altra ipotesi
h = ipotesi_di('en', 'outdoors', "From out + doors (plural of door), probably as a shortening of out of doors. Alternatively, from outdoor "
               "(adjective) + -s (adverbial genitive suffix).",
               [('af', {'1': 'en', '2': 'out', '3': 'doors'}, 'out + doors'), ('af', {'1': 'en', '2': 'outdoor', '3': '-s'}, 'outdoor (adjective) + -s')])
assert h == {'Wiktionary': ('accolta', 3, 'etimo', ['out', 'doors']), 'Wiktionary (altra ipotesi 1)': ('alternativa', 2, 'etimo', ['outdoor'])}, h
h = ipotesi_di('en', 'quagmire', "Recorded since 1579, from quag + mire. The sense “perilous situation” has been recorded since 1775. "
               "Alternatively, the word may apparently be a variation of the earlier quakemire, from quake + mire.",
               [('compound', {'1': 'en', '2': 'quag', '3': 'mire'}, 'quag + mire'), ('compound', {'1': 'en', '2': 'quake', '3': 'mire'}, 'quake + mire')])
# quake + mire è il composto di quakemire, una forma più antica della stessa parola nella stessa lingua: l'altra ipotesi
assert h == {'Wiktionary': ('accolta', 3, 'etimo', ['quag', 'mire']), 'Wiktionary (altra ipotesi 1)': ('alternativa', 2, 'etimo', ['quake', 'mire'])}, \
    f'quagmire = quag + mire, o quakemire = quake + mire: {h}'
h = ipotesi_di('en', 'stash', 'Unknown. Perhaps a blend of stick + cache or stow + cache.',
               [('blend', {'1': 'en', '2': 'stick', '3': 'cache'}, 'stick + cache'), ('blend', {'1': 'en', '2': 'stow', '3': 'cache'}, 'stow + cache')])
assert h['Wiktionary'] == ('accolta', 1, 'etimo', ['stick', 'cache']) and h['Wiktionary (altra ipotesi 1)'][3] == ['stow', 'cache'], h
from wiktionary import spiega_un_etimo_lontano as lontano
assert not lontano('From Latin pro + ratio', 11) and not lontano('From Middle English X, equivalent to A + B', 37)
# con le parti nella lingua della parola la coda «…, from A + B» analizza la parola (un calco, una sua forma più antica):
# la composizione resta; con «i.e.» o «itself» no (ploro, *bʰréh₂tēr)
assert lontano('Calque of English cell phone, from kell + kowser', 35) and not lontano('Calque of English cell phone, from kell + kowser', 35, True)
assert lontano('*prōrāre < *prō ōrāre, i.e. from prō + ōrō', 33, True)
h = ipotesi_di('kw', 'kellgowser', 'Calque of English cell phone, from kell (“cell”) + kowser (“speaker”). Compare pellgowser (“telephone”).',
               [('af', {'1': 'kw', '2': 'kell', '3': 'kowser'}, 'kell (“cell”) + kowser (“speaker”)')])
assert h == {'Wiktionary': ('accolta', 3, 'etimo', ['kell', 'kowser'])}, f'kellgowser: il calco è composto di parole cornice: {h}'
h = ipotesi_di('de', 'Feldwebel', 'From earlier Feldweibel, a compound of Feld (“field”) + Weibel (“usher”).',
               [('compound', {'1': 'de', '2': 'Feld', '3': 'Weibel'}, 'Feld (“field”) + Weibel (“usher”)')])
assert h == {'Wiktionary': ('accolta', 3, 'etimo', ['Feld', 'Weibel'])}, f'Feldwebel: la forma più antica è la stessa parola: {h}'
# la seconda ipotesi dubbia che precisa la prima (la lingua è già nominata) resta l'ipotesi principale
h = ipotesi_di('la', 'falco', 'Uncertain and disputed origin, but probably from Germanic given the early attestation and widespread use '
               'of the word in Germanic. Perhaps from Old High German falco, falcho (“falcon”).',
               [('der', {'1': 'la', '2': 'goh', '3': 'falco'}, 'Old High German falco')])
assert h == {'Wiktionary': ('accolta', 1, 'etimo', ['falco'])}, f'falco: «perhaps from Old High German» precisa «from Germanic»: {h}'
# proposte elencate senza un dubbio in testa: nessuna è accolta al posto della pagina, l'origine resta ignota
h = ipotesi_di('la', 'pruina', 'Etymology proposals:\n* From Proto-Italic *prowīnā.\n* From Proto-Indo-European *prews-.',
               [('inh', {'1': 'la', '2': 'itc-pro', '3': '*prowīnā'}, 'Proto-Italic *prowīnā'),
                ('der', {'1': 'la', '2': 'ine-pro', '3': '*prews-'}, 'Proto-Indo-European *prews-')])
assert h == {'Wiktionary': ('accolta', 2, 'ignota', []), 'Wiktionary (altra ipotesi 1)': ('alternativa', 2, 'etimo', ['prowīnā']),
             'Wiktionary (altra ipotesi 2)': ('alternativa', 2, 'etimo', ['prews-'])}, f'proposte senza preferenza: {h}'
# le etimologie scritte solo a parole, senza modelli: la prima frase, se è semplice; mai dubbi, confronti o influssi
from filtra import testo_come_der, surf_come_af
tc = lambda t: [(x['n'], x['a']) for x in testo_come_der({'etymology_text': t, 'lang_code': 'it'})]
assert tc('Deverbal of domandare.') == [('der', {'1': 'it', '2': 'it', '3': 'domandare'})]
assert tc('Past participle of trovare.') == [('der', {'1': 'it', '2': 'it', '3': 'trovare'})]
assert tc('From Latin dominus, from domus.') == [('der', {'1': 'it', '2': 'la', '3': 'dominus'})]
assert tc('From divertire +\u200e -ente.') == [('af', {'1': 'it', '2': 'divertire', '3': '-ente'})]
assert tc('Possibly from Latin X.') == [] and tc('Compare French fou.') == [] and tc('From French papa, a child word.') == []
assert surf_come_af({'etymology_templates': [{'name': 'surf', 'args': {'1': 'it', '2': 'divertire', '3': '-ente'}}]})[0]['n'] == 'af'
from filtra import modello_di_ripiego
mr = lambda n, a: [(x['n'], x['a']) for x in modello_di_ripiego({'etymology_templates': [{'name': n, 'args': a}]})]
assert mr('it-verb-obj', {'1': 'lanciare<t:to launch>', '2': 'razzo<t:rockets><pl:1>'}) == [('af', {'1': 'it', '2': 'lanciare', '3': 'razzo'})]
assert mr('from', {'1': 'it', '2': "l'aquila"}) == [('der', {'1': 'it', '2': 'it', '3': "l'aquila"})]
assert mr('contraction', {'1': 'it', '2': 'ci', '3': 'è'}) == [('af', {'1': 'it', '2': 'ci', '3': 'è'})]
assert mr('contraction', {'1': 'it', '2': "va' a fa' 'n culo"}) == [] and mr('contraction', {'1': 'it', '2': 'non è?'}) == []
assert surf_come_af({'word': 'de', 'etymology_templates': [{'name': 'surf', 'args': {'1': 'it', '2': 'la', '3': 'de'}}]}) == []
import os, tempfile
# composti con due radici: un elemento di composizione che viene da una parola (radio- < radius) è il secondo etimo;
# non un suffisso grammaticale (-mente < mens) né un legame sbagliato (-ulentus < frustum)
imp = Importatore()
radius, mens, frustum = imp.lessema('la', 'radius', pos='s.'), imp.lessema('la', 'mens', pos='s.f.'), imp.lessema('la', 'frustum', pos='s.')
radio_, mente_, ulentus_ = imp.lessema('it', 'radio-'), imp.lessema('it', '-mente'), imp.lessema('la', '-ulentus')
arco(imp, radio_, radius); arco(imp, mente_, mens); arco(imp, ulentus_, frustum)
# una radice ebraica con l'etimo in due grafie («*q-d-m//*qdm»): vale la prima, non è un link interno di Wiktionary
imp_q = Importatore()
imp_q.voce({'w': 'ק־ד־ם', 'l': 'he', 'tpl': [{'n': 'inh', 'a': {'1': 'he', '2': 'sem-pro', '3': '*q-d-m//*qdm'}, 'e': ''}]}, 'he')
assert any(r['etimo'] == imp_q.chiave_di('sem-pro', '*q-d-m') for r in imp_q.relazioni), imp_q.relazioni
# ὄψις «From ὄψ (óps, “eye”)»: tra ὄψ «voice» e ὄψ² «eye» vale l'omografo della glossa della citazione
import wiktionary as _w
_w.OMOGRAFI_PER_GLOSSA = (0, 0.9)
imp_o = Importatore()
voce1, occhio = imp_o.lessema('grc', 'ὄψ', glossa='voice'), imp_o.lessema('grc', 'ὄψ', glossa='eye', omografo=2)
opsis, qui = imp_o.lessema('grc', 'ὄψις'), imp_o.lessema('grc', 'αἶθοψ')
imp_o.lessemi[voce1]['propria'], imp_o.lessemi[occhio]['propria'] = 'voice', 'eye'
imp_o.lessemi[voce1]['glosse']['eye'] += 5      # le citazioni di ὄψ² finite su ὄψ: non contano
arco(imp_o, opsis, voce1); imp_o.glossa_arco[(opsis, voce1)] = 'eye'
arco(imp_o, qui, voce1)
imp_o.precisa_omografi_parole()
assert [r['etimo'] for r in imp_o.relazioni if r['esito'] == opsis] == [occhio], imp_o.relazioni
assert [r['etimo'] for r in imp_o.relazioni if r['esito'] == qui] == [voce1], 'senza glossa resta com\'è'
# la glossa di un elemento di {{af}} (t1=eye) si conserva per l'arco
imp_a = Importatore()
imp_a.voce({'w': 'ὄψις', 'l': 'grc', 'tpl': [{'n': 'af', 'a': {'1': 'grc', '2': 'ὄψ', '3': '-σις', 't1': 'eye'}, 'e': ''}]}, 'grc')
assert 'eye' in imp_a.glossa_arco.values(), imp_a.glossa_arco
imp_b = Importatore()
imp_b.voce({'w': 'ὄψις', 'l': 'grc', 'tpl': [{'n': 'af', 'a': {'1': 'grc', '2': 'ὄψ<t:eye>', '3': '-σις'}, 'e': ''}]}, 'grc')
assert 'eye' in imp_b.glossa_arco.values(), ('la glossa come modificatore di {{ety}}', imp_b.glossa_arco)
_w.OMOGRAFI_PER_GLOSSA = (50, 0.9)
# αἶθοψ «face, appearance»: il campo della radice di ogni omografo (ὄψ² < *h₃ekʷ- «eye, face, look») decide
_w.OMOGRAFI_PER_CAMPO = (0, 0.9)
imp_c = Importatore()
v1, v2 = imp_c.lessema('grc', 'ὄψ', glossa='voice'), imp_c.lessema('grc', 'ὄψ', glossa='eye', omografo=2)
r1, r2 = imp_c.lessema('ine-pro', '*wekʷ-'), imp_c.lessema('ine-pro', '*h₃ekʷ-')
imp_c.lessemi[v1]['propria'], imp_c.lessemi[v2]['propria'] = 'voice', 'eye'
imp_c.campi = {r1: _parole('speak, say, voice, word'), r2: _parole('eye, face, look, sight')}
aith = imp_c.lessema('grc', 'αἶθοψ')
arco(imp_c, v1, r1); arco(imp_c, v2, r2); arco(imp_c, aith, v1); imp_c.glossa_arco[(aith, v1)] = 'face, appearance'
imp_c.precisa_omografi_parole()
assert [r['etimo'] for r in imp_c.relazioni if r['esito'] == aith] == [v2], imp_c.relazioni
_w.OMOGRAFI_PER_CAMPO = (50, 0.9)
# ὄψις: «{{etymon|grc|:af|grc:ὄψ<id:eye>|…}}» dichiara l'omografo, e il filtro porta l'identificativo nel {{af}}
from filtra import porta_identificativi
_cl = [{'name': 'af', 'args': {'1': 'grc', '2': 'ὄψ', '3': '-σῐς', 't1': 'eye'}}]
porta_identificativi(_cl, [{'name': 'etymon', 'args': {'1': 'grc', 'id': 'sight', '2': ':af', '3': 'grc:ὄψ<id:eye>', '4': 'grc:-σῐς<id:abstract nouns>'}}], 'grc')
assert _cl[0]['args'].get('id1') == 'eye' and _cl[0]['args'].get('id2') == 'abstract nouns', _cl
imp_i = Importatore()
imp_i.voce({'w': 'ὄψ', 'l': 'grc', 'en': 1, 'tpl': [{'n': 'etymon', 'a': {'1': 'grc', 'id': 'voice'}, 'e': ''}]}, 'grc')
imp_i.voce({'w': 'ὄψ', 'l': 'grc', 'en': 2, 'id': 'eye', 'tpl': []}, 'grc')     # il filtro scrive l'id della pagina
imp_i.voce({'w': 'ὄψις', 'l': 'grc', 'tpl': [{'n': 'af', 'a': {'1': 'grc', '2': 'ὄψ', '3': '-σις', 'id1': 'eye'}, 'e': ''}]}, 'grc')
imp_i.precisa_omografi_parole()
_ops = [r['etimo'] for r in imp_i.relazioni if r['esito'] == imp_i.chiave_di('grc', 'ὄψις')]
assert _ops == [imp_i.chiave_di('grc', 'ὄψ') + ':2'], ('l\'omografo dell\'identificativo', _ops, list(imp_i.lessemi))
# i «Derived terms» per etimologia scelgono l'omografo della base: la pagina di boil elenca boiler sotto l'etimologia 2
# (il verbo bollire), non sotto la 1 (il foruncolo); un derivato elencato sotto due omografi non sceglie; un identificativo
# dichiarato vince sull'elenco; la regola si misura sul banco pulito (gli archi con un numero o un identificativo)
_td = tempfile.mkdtemp()
with open(f'{_td}/termini_derivati.tsv', 'w', encoding='utf-8') as _f:
    _f.write('boil\t1\tboilover\nboil\t2\tboiler\nboil\t2\tboiling\nboil\t2\tboilover\nboil\t2\tboilish\n')
_af = lambda w, b, s, **x: {'w': w, 'l': 'en', 'tpl': [{'n': 'af', 'a': {'1': 'en', '2': b, '3': s, **x}, 'e': ''}]}
_w.OMOGRAFI_PER_DERIVATI = (1, 0.9)
imp_d = Importatore()
imp_d.termini_derivati = [('en', f'{_td}/termini_derivati.tsv')]
for _v in ({'w': 'boil', 'l': 'en', 'en': 1, 'tpl': []}, {'w': 'boil', 'l': 'en', 'en': 2, 'tpl': []},
           _af('boiler', 'boil', '-er'), _af('boilover', 'boil', 'over'), _af('boiling', 'boil#Etymology 2', '-ing')):
    imp_d.voce(_v, 'en')
_b1, _b2 = imp_d.chiave_di('en', 'boil'), imp_d.chiave_di('en', 'boil') + ':2'
_et = lambda imp, w: [r['etimo'] for r in imp.relazioni if r['esito'] == imp.chiave_di('en', w)]
assert _et(imp_d, 'boiling') == [_b2] and not any('#' in k for k in imp_d.lessemi), ('boil#Etymology 2 è boil²', list(imp_d.lessemi))
assert imp_d.scelta_omografo[(imp_d.chiave_di('en', 'boiling'), _b2)] == 'numero', imp_d.scelta_omografo
imp_d.precisa_omografi_parole()
assert _et(imp_d, 'boiler') == [_b2], ('boiler è tra i derivati di boil²', imp_d.relazioni)
assert _b1 in _et(imp_d, 'boilover') and _b2 not in _et(imp_d, 'boilover'), 'elencato sotto due omografi: nessuna scelta'
assert imp_d.scelta_omografo[(imp_d.chiave_di('en', 'boiler'), _b2)] == 'derivati', 'il registro dice quale regola ha spostato l\'arco'
assert imp_d.stat['omografi_banco_pulito'] == 1 and imp_d.stat['omografi_derivati_concorde'] == 1, imp_d.stat
assert imp_d.stat['omografi_derivati_precisati'] == 1 and imp_d.stat['omografi_derivati_sotto_piu_omografi'] == 1, imp_d.stat
_w.OMOGRAFI_PER_DERIVATI = (50, 0.9)
imp_d = Importatore()
imp_d.termini_derivati = [('en', f'{_td}/termini_derivati.tsv')]
for _v in ({'w': 'boil', 'l': 'en', 'en': 1, 'tpl': []}, {'w': 'boil', 'l': 'en', 'en': 2, 'tpl': []}, _af('boiler', 'boil', '-er')):
    imp_d.voce(_v, 'en')
imp_d.precisa_omografi_parole()
assert _et(imp_d, 'boiler') == [_b1] and imp_d.stat['omografi_derivati_in_attesa'] == 1, 'senza 50 prove sul banco la regola è ferma'
# un identificativo dichiarato vince sull'elenco: boilish cita boil<id:pus>, anche se l'elenco lo mette sotto boil²
_w.OMOGRAFI_PER_DERIVATI = (0, 0)
imp_d = Importatore()
imp_d.termini_derivati = [('en', f'{_td}/termini_derivati.tsv')]
for _v in ({'w': 'boil', 'l': 'en', 'en': 1, 'id': 'pus', 'tpl': []}, {'w': 'boil', 'l': 'en', 'en': 2, 'tpl': []},
           _af('boilish', 'boil', '-ish', id1='pus'), _af('boiler', 'boil', '-er')):
    imp_d.voce(_v, 'en')
imp_d.precisa_omografi_parole()
assert _et(imp_d, 'boilish') == [_b1] and _et(imp_d, 'boiler') == [_b2], imp_d.relazioni
assert imp_d.stat['omografi_scelti_identificativo'] == 1 and imp_d.stat['omografi_derivati_discorde'] == 1, imp_d.stat
_w.OMOGRAFI_PER_DERIVATI = (50, 0.9)
# i sensi del derivato scelgono l'omografo della base (OMOGRAFI_PER_DERIVATO): devolo «to fly down» passa da volo «to
# want» a volo² «to fly»; un pareggio non sposta (revolo «to fly back; to want again»); in inglese la regola resta spenta
# (boiler resta sotto boil «pus»), ma si misura; sul banco pulito (volo² dichiarato con il numero) si conta per gruppo
_sv = lambda imp, k, *g: imp.lessemi[k].__setitem__('sensi', {'s': [[x, ''] for x in g]})
_w.OMOGRAFI_PER_DERIVATO = (0, 0)
imp_s = Importatore()
_la = lambda w, b, s='', **x: imp_s.voce({'w': w, 'l': 'la', 'tpl': [{'n': 'af', 'a': {'1': 'la', '2': s or 'de-', '3': b, **x}, 'e': ''}]}, 'la')
for _v in ({'w': 'volo', 'l': 'la', 'en': 1, 'g': ['to want'], 'tpl': []}, {'w': 'volo', 'l': 'la', 'en': 2, 'g': ['to fly'], 'tpl': []}):
    imp_s.voce(_v, 'la')
_v1, _v2 = imp_s.chiave_di('la', 'volo'), imp_s.chiave_di('la', 'volo') + ':2'
_sv(imp_s, _v1, 'to want', 'to wish, desire'); _sv(imp_s, _v2, 'to fly', 'to move swiftly')
_la('devolo', 'volo'); _la('revolo', 'volo', 're-'); _la('evolo', 'volo#Etymology 2', 'e-')
_sv(imp_s, imp_s.chiave_di('la', 'devolo'), 'to fly down', 'to hasten down')
_sv(imp_s, imp_s.chiave_di('la', 'revolo'), 'to fly back; to want again')
_sv(imp_s, imp_s.chiave_di('la', 'evolo'), 'to fly out, fly forth')
for _v in ({'w': 'boil', 'l': 'en', 'en': 1, 'g': ['a pus-filled swelling'], 'tpl': []},
           {'w': 'boil', 'l': 'en', 'en': 2, 'g': ['to heat a liquid until it bubbles'], 'tpl': []}, _af('boiler', 'boil', '-er')):
    imp_s.voce(_v, 'en')
_b1, _b2 = imp_s.chiave_di('en', 'boil'), imp_s.chiave_di('en', 'boil') + ':2'
_sv(imp_s, _b1, 'a pus-filled swelling of the skin'); _sv(imp_s, _b2, 'to heat a liquid until it bubbles')
_sv(imp_s, imp_s.chiave_di('en', 'boiler'), 'a vessel in which water is heated until it bubbles')
imp_s.precisa_omografi_parole()
_etl = lambda w: [r['etimo'] for r in imp_s.relazioni if r['esito'] == imp_s.chiave_di('la', w) and r['etimo'] in (_v1, _v2)]
assert _etl('devolo') == [_v2], ('devolo «to fly down» < volo² «to fly»', imp_s.relazioni)
assert imp_s.scelta_omografo[(imp_s.chiave_di('la', 'devolo'), _v2)] == 'sensi_altre', imp_s.scelta_omografo
assert _etl('revolo') == [_v1], 'pareggio tra «fly» e «want»: nessuna scelta'
assert [r['etimo'] for r in imp_s.relazioni if r['esito'] == imp_s.chiave_di('en', 'boiler')] == [_b1], 'in inglese la regola è spenta'
assert imp_s.stat['omografi_sensi_en_in_attesa'] == 1 and imp_s.stat['omografi_sensi_altre_precisati'] == 1, imp_s.stat
assert imp_s.stat['omografi_sensi_altre_concorde'] == 1 and imp_s.stat['omografi_sensi_altre_discorde'] == 0, \
    ('evolo, con il numero dichiarato, è nel banco e concorda', imp_s.stat)
# senza 50 prove sul banco la regola è ferma anche fuori dall'inglese
_w.OMOGRAFI_PER_DERIVATO = (50, 0.9)
for _k in list(imp_s.relazioni):
    if _k['esito'] == imp_s.chiave_di('la', 'devolo'):
        _k['etimo'] = _v1
imp_s.scelta_omografo.pop((imp_s.chiave_di('la', 'devolo'), _v2), None)
imp_s.stat.clear()
imp_s.precisa_omografi_parole()
assert _etl('devolo') == [_v1] and imp_s.stat['omografi_sensi_altre_in_attesa'] == 1, imp_s.stat
# lo stesso per una parola ereditata o presa in prestito (OMOGRAFI_PER_TRASMESSO): feo «ugly» cita foedus senza dire quale, e
# passa dal nome «treaty» all'aggettivo «filthy, ugly»; feal, senza parole in comune, resta; un
# numero dichiarato vince e fa da banco (foeda, feu); senza 50 prove la regola è ferma
def _foedus(soglia, sola=False):
    _w.OMOGRAFI_PER_TRASMESSO = soglia
    imp = Importatore()
    for n, g in ((1, 'treaty, compact, alliance'), (2, 'filthy, foul, ugly')):
        imp.voce({'w': 'foedus', 'l': 'la', 'en': n, 'g': [g], 'tpl': []}, 'la')
        _sv(imp, imp.chiave_di('la', 'foedus') + (':2' if n == 2 else ''), g)
    for w, g, modello, base in (('feo', 'ugly', 'inh', 'foedus'), ('feal', 'loyal', 'inh', 'foedus'), ('fedo', 'ugly, dirty', 'der', 'foedus'),
                                ('foeda', 'alliance', 'bor', 'foedus#Etymology 1'), ('feu', 'ugly', 'inh', 'foedus#Etymology 2')):
        imp.voce({'w': w, 'l': 'es', 'tpl': [{'n': modello, 'a': {'1': 'es', '2': 'la', '3': base}, 'e': ''}]}, 'es')
        _sv(imp, imp.chiave_di('es', w), g)
    if sola:
        imp.chiusura['la'] = {'omo_unico': {'foedus': 2}}
    imp.precisa_omografi_parole()
    return imp, {w: [r['etimo'] for r in imp.relazioni if r['esito'] == imp.chiave_di('es', w)] for w in ('feo', 'feal', 'fedo', 'foeda', 'feu')}
imp_t, _ft = _foedus((0, 0))
_f1, _f2 = imp_t.chiave_di('la', 'foedus'), imp_t.chiave_di('la', 'foedus') + ':2'
assert _ft == {'feo': [_f2], 'feal': [_f1], 'fedo': [_f2], 'foeda': [_f1], 'feu': [_f2]}, _ft
assert imp_t.scelta_omografo[(imp_t.chiave_di('es', 'feo'), _f2)] == 'trasmessi_altre', imp_t.scelta_omografo
assert imp_t.stat['omografi_trasmessi_altre_concorde'] == 2 and imp_t.stat['omografi_trasmessi_altre_precisati'] == 2, imp_t.stat
# il senso principale non dice un altro omografo: milia «thousand» è mille, non mille² «a mile, … feet of paces» (più parole in comune,
# ma nei sensi secondari), con tutte le sue parole, anche quelle simili al lemma (baschet «basketball»); e trap discende dall'omografo
# che la pagina traduce con «trap»
_w.OMOGRAFI_PER_TRASMESSO = (0, 0)
imp_m = Importatore()
for w, lingua, n, sensi in (('mille', 'la', 1, ['a thousand']), ('mille', 'la', 2, ['a mile, five feet of paces']),
                            ('basket', 'fr', 1, ['basketball']), ('basket', 'fr', 2, ['sneaker, trainer']),
                            ('trappe', 'enm', 1, ['trap (device for catching)']), ('trappe', 'enm', 2, ['a decorated horse cover', 'household goods'])):
    imp_m.voce({'w': w, 'l': lingua, 'en': n, 'g': sensi[:1], 'tpl': []}, lingua)
    _sv(imp_m, imp_m.chiave_di(lingua, w) + (':2' if n == 2 else ''), *sensi)
for w, lingua, etimo, base, sensi in (('milla', 'es', 'la', 'mille', ['thousand', 'mile', 'paces, feet']),
                                      ('millo', 'es', 'la', 'mille', ['mile', 'paces, feet']),
                                      ('baschet', 'ro', 'fr', 'basket', ['basketball (sport)', 'sneaker (shoe)']),
                                      ('trap', 'en', 'enm', 'trappe', ['a device to catch animals', 'a cover, horse goods']),
                                      ('trapping', 'en', 'enm', 'trappe', ['a horse cover', 'goods'])):
    imp_m.voce({'w': w, 'l': lingua, 'tpl': [{'n': 'inh', 'a': {'1': lingua, '2': etimo, '3': base}, 'e': ''}]}, lingua)
    _sv(imp_m, imp_m.chiave_di(lingua, w), *sensi)
imp_m.precisa_omografi_parole()
_em = {r['esito'].split(':')[2]: r['etimo'].split(':', 1)[1] for r in imp_m.relazioni}
assert _em == {'milla': 'la:mille', 'millo': 'la:mille:2', 'baschet': 'fr:basket', 'trap': 'enm:trappe', 'trapping': 'enm:trappe:2'}, _em
assert imp_m.stat['omografi_trasmessi_senso_principale_di_un_altro'] == 3, imp_m.stat
# tra due lingue passa anche la parte del discorso: culto «educated», aggettivo e poi nome, è cultus, il participio, non cultus²
# «worship»; e il senso principale conta con quello che dice tra parentesi (trol «troll (a giant supernatural being …)» e poi «a
# person who provokes»: troll, non troll² «to roll; to provoke»). Una parola che la parte del discorso non esclude passa (trolear)
imp_p = Importatore()
_svp = lambda k, p, *g: imp_p.lessemi[k].__setitem__('sensi', {'s': [[x, ''] for x in g], 'p': p})
for w, lingua, n, p, sensi in (('cultus', 'la', 1, 'adj', ['tilled, cultivated']), ('cultus', 'la', 2, 'noun', ['care', 'worship, reverence, culture']),
                               ('troll', 'en', 1, 'noun', ['a giant supernatural being living in caves']),
                               ('troll', 'en', 2, ['verb', 'noun'], ['to move by rolling', 'to provoke others, to annoy', 'one who provokes other people'])):
    imp_p.voce({'w': w, 'l': lingua, 'en': n, 'g': sensi[:1], 'tpl': []}, lingua)
    _svp(imp_p.chiave_di(lingua, w) + (':2' if n == 2 else ''), p, *sensi)
for w, lingua, etimo, base, p, sensi in (('culto', 'es', 'la', 'cultus', ['adj', 'noun'], ['educated', 'worship, reverence']),
                                         ('culte', 'fr', 'la', 'cultus', 'noun', ['worship, reverence']),
                                         ('trol', 'es', 'en', 'troll', 'noun', ['troll (a giant supernatural being in caves)', 'one who provokes and annoys people']),
                                         ('trolear', 'es', 'en', 'troll', 'verb', ['to provoke people'])):
    imp_p.voce({'w': w, 'l': lingua, 'tpl': [{'n': 'der', 'a': {'1': lingua, '2': etimo, '3': base}, 'e': ''}]}, lingua)
    _svp(imp_p.chiave_di(lingua, w), p, *sensi)
imp_p.precisa_omografi_parole()
_em = {r['esito'].split(':')[2]: r['etimo'].split(':', 1)[1] for r in imp_p.relazioni}
assert _em == {'culto': 'la:cultus', 'culte': 'la:cultus:2', 'trol': 'en:troll', 'trolear': 'en:troll:2'}, _em
assert imp_p.stat['omografi_trasmessi_altra_parte_del_discorso'] == 1 and imp_p.stat['omografi_trasmessi_senso_principale_tra_parentesi'] == 1, imp_p.stat
from wiktionary import parole_piene
assert parole_piene('a species of owl, though small') == {'owl'} and 'giant' not in parole_piene('troll (a giant)'), parole_piene('a species of owl, though small')
imp_t, _ft = _foedus((50, 0.9))
assert _ft['feo'] == [_f1] and imp_t.stat['omografi_trasmessi_altre_in_attesa'] == 2, ('ferma senza 50 prove', _ft, imp_t.stat)
# ma non dove la pagina ha un solo lemma, con un numero (contactus²): è una parola in due voci, non due omografi, e spostarne una
# parte toglie all'altra i voti per la radice; non conta nemmeno nella misura
imp_t, _ft = _foedus((0, 0), sola=True)
assert _ft['feo'] == [_f1] and _ft['fedo'] == [_f1] and not imp_t.stat['omografi_trasmessi_altre_concorde'], (_ft, imp_t.stat)
# i derivati trasparenti: le regole di una coppia (abolition < abolish, reaeration < aeration)
from apprendi_derivati import regole_della_coppia as rdc
assert ('S', 'ition', 'ish') in rdc('abolition', 'abolish') and ('P', 're') in rdc('reaeration', 'aeration'), rdc('abolition', 'abolish')
assert not rdc('cane', 'gatto'), 'senza una parte comune nessuna regola'
# le scritture abugida: una parola hindi è una parola (le vocali e il virama sono segni combinanti, non lettere), e il
# virama non si toglie come un accento; a pari merito tra due regole decide la base, non l'ordine di un insieme
from apprendi_derivati import parola as pdv, nudo as ndv, migliore
assert pdv('पानी') and pdv('भक्त') and pdv('ਪਾਣੀ') and pdv('ސަލާމް') and not pdv('Roma') and not pdv('a-b'), 'abugida'
assert ndv('भक्त') == 'भक्त' and ndv('rôle') == 'role'
_r = ('S', 'tion', 'te')
assert migliore([(0.95, 4, _r, 'zeta'), (0.95, 4, _r, 'alfa')]) == migliore([(0.95, 4, _r, 'alfa'), (0.95, 4, _r, 'zeta')]) == (_r, 'alfa')
assert migliore([(0.91, 4, _r, 'alfa'), (0.95, 2, ('S', 'on', 'e'), 'zeta')]) == (('S', 'on', 'e'), 'zeta') and migliore([]) is None
# --in-famiglia en=elenco: entra una voce inglese dell'elenco di stima_derivati.py (primo etimo nel pacchetto), non
# ogni voce con un etimo nel dizionario (292 mila voci il 28 novembre 2026)
imp_f = Importatore()
imp_f.in_famiglia, imp_f.elenco, imp_f.intere, imp_f.senza_nomi, imp_f.esterni = {'en': {'abolitionist'}}, {'en': set()}, set(), set(), set()
imp_f.lessema('en', 'abolition'); imp_f.lessema('en', 'pew')
assert imp_f.ammessa('en', {'w': 'abolitionist', 'p': 'noun', 'tpl': [{'n': 'af', 'a': {'1': 'en', '2': 'abolition', '3': '-ist'}}]})
assert not imp_f.ammessa('en', {'w': 'pewmate', 'p': 'noun', 'tpl': [{'n': 'af', 'a': {'1': 'en', '2': 'pew', '3': 'mate'}}]}), 'fuori dall\'elenco'
assert not imp_f.ammessa('en', {'w': 'Abolitionist', 'p': 'name', 'tpl': [{'n': 'af', 'a': {'1': 'en', '2': 'abolition', '3': '-ist'}}]}), 'nome proprio'
# e nell'elenco va anche chi ha due ipotesi, se la prima, letta dal testo, non porta a una voce del dizionario: decide la seconda
# (pansexualist «from pansexual or pansexualism + -ist», byknife). Prima uscivano dal dizionario
import json as _json, subprocess as _sub, sys as _sys_, tempfile as _tf
_s = _tf.mkdtemp()
_due = lambda w, prima, base, aff: _json.dumps({'w': w, 'tpl': [{'n': 'der', 'a': {'1': 'en', '2': 'en', '3': prima, 'prima': '1'}},
                                                                {'n': 'af', 'a': {'1': 'en', '2': base, '3': aff}}]}) + '\n'
with open(f'{_s}/glosse.tsv', 'w', encoding='utf-8') as _f:
    _f.writelines(f'{w}\t1\tnoun\tx\t\t\n' for w in ('knife', 'print', 'pansexualism', 'pansexualist', 'reprint', 'zibaldonist', 'byknife'))
with open(f'{_s}/lemmi.jsonl', 'w', encoding='utf-8') as _f:
    _f.write(_due('pansexualist', 'pansexual', 'pansexualism', '-ist') + _due('reprint', 'print', 'imprint', 're-') + _due('zibaldonist', 'zibaldo', 'zibaldone', '-ist'))
    _f.write(_json.dumps({'w': 'byknife', 'tpl': [{'n': 'af', 'a': {'1': 'en', '2': 'by-', '3': 'knif', 'prima': '1'}}, {'n': 'af', 'a': {'1': 'en', '2': 'by-', '3': 'knife'}}]}))
with open(f'{_s}/lessemi.tsv', 'w', encoding='utf-8') as _f:
    _f.writelines(f'enwikt:en:{w}\ten\t{w}\t1\tf\t\n' for w in ('knife', 'print', 'pansexualism'))
_sub.run([_sys_.executable, 'stima_derivati.py', 'en', f'{_s}/glosse.tsv', f'{_s}/lemmi.jsonl', f'{_s}/lessemi.tsv', '--scrivi-etimi', f'{_s}/etimi.tsv'],
         check=True, capture_output=True)
assert open(f'{_s}/etimi.tsv', encoding='utf-8').read() == 'byknife\ten:knife\npansexualist\ten:pansexualism\nreprint\ten:print\n', open(f'{_s}/etimi.tsv', encoding='utf-8').read()
# --derivati en: aeration entra dalle glosse della lingua, senza etimologia (l'avrà dall'analisi della forma)
import tempfile as _tf
_g = _tf.NamedTemporaryFile('w', suffix='.tsv', delete=False, encoding='utf-8'); _g.write('aeration\t1\tnoun\tthe process of aerating\t\t\n'); _g.close()
imp_d = Importatore(); imp_d.chiusura['en'] = {'file_glosse': _g.name}
imp_d.aggiungi_derivati('en', {'aeration'})
assert imp_d.chiave_di('en', 'aeration') in imp_d.lessemi and imp_d.stat['derivati_en'] == 1, imp_d.stat
# il protosemitico ha due notazioni: *ʾil- e *ʔil- sono la stessa voce
from wiktionary import nome_pagina as np_
assert np_('sem-pro', '*ʾil-') == '*ʔil-' and np_('sem-pro', '*ʿayn-') == '*ʕayn-' and np_('ar', 'ʿayn') == 'ʿayn'
# le radici corrispondenti dichiarate: ש־ל־ם < *š-l-m e «Cognate with Arabic root س ل م» → س ل م < *š-l-m
import tempfile, os as _os
_d = tempfile.mkdtemp(); _os.makedirs(_d + '/he')
open(_d + '/he/radici_corrispondenti.tsv', 'w', encoding='utf-8').write('ש־ל־ם\tar\tس ل م\nז־כ־ר\tar\tذ ك ر\n')
imp_r = Importatore()
shlm, slm, zkr, dkr = imp_r.lessema('he', 'ש־ל־ם'), imp_r.lessema('ar', 'س ل م'), imp_r.lessema('he', 'ז־כ־ר'), imp_r.lessema('ar', 'ذ ك ر')
arco(imp_r, shlm, imp_r.lessema('sem-pro', '*š-l-m'))
imp_r.collega_radici_corrispondenti([('he', _d + '/he/discendenti.tsv')])
assert ha(imp_r, slm) and not ha(imp_r, dkr), 'la radice araba prende l\'etimo della radice ebraica cognata, solo se quella ne ha uno protosemitico'
import sys as _sys; _sys.path.insert(0, '.')
from controlla_semitico import ha_le_consonanti as hc
assert hc('ar', 'ب ي ت', '*bayt-') and hc('ar', 'س ل م', '*š-l-m') and hc('he', 'צ־ר־ר', '*ṯ̣urr-') and not hc('ar', 'ب ي ت', '*kalb-')
imp.voce({'w': 'radioattivo', 'tpl': [{'n': 'af', 'a': {'1': 'it', '2': 'radio-', '3': 'attivo'}, 'e': ''}]})
imp.voce({'w': 'velocemente', 'tpl': [{'n': 'af', 'a': {'1': 'it', '2': 'veloce', '3': '-mente'}, 'e': ''}]})
imp.voce({'w': 'vinolentus', 'tpl': [{'n': 'af', 'a': {'1': 'la', '2': 'vinum', '3': '-ulentus'}, 'e': ''}]}, lingua_voce='la', parola='vinolentus')
imp.elementi_di_composizione()
etimi_di = lambda k: {(r['etimo'], r['tipo']) for r in imp.relazioni if r['esito'] == k}
assert (radio_, 'composizione') in etimi_di(imp.lessema('it', 'radioattivo')), etimi_di(imp.lessema('it', 'radioattivo'))
assert not any(e == mente_ for e, _ in etimi_di(imp.lessema('it', 'velocemente')))
assert not any(e == ulentus_ for e, _ in etimi_di(imp.lessema('la', 'vinolentus')))
# le etimologie del Wikizionario: solo frasi semplici, l'etimo nella scrittura della sua lingua, mai una locuzione
from etimi_wikizionario import leggi as lw
assert lw('dal latino avarus, avido', 'avaro') == [(1, 'la', 'avarus', 'generico', 3)]
assert lw('dal latino moderno psychologia', 'psicologia') == [(1, 'la', 'psychologia', 'generico', 3)], 'la varietà non è l\'etimo'
assert lw('dal latino contra passum', 'contrappasso') == [] and lw("dall'inglese hand in cap", 'handicap') == [], 'una locuzione'
assert lw('dal greco anecumène', 'anecumene') == [] and lw('dal greco παλαiός', 'paleo') == [], 'scrittura sbagliata'
assert lw('dal greco ϕωνητικός', 'fonetico') == [(1, 'grc', 'φωνητικός', 'generico', 3)]
assert lw('dal latino tardo, aciarium', 'acciaio') == [], 'l\'aggettivo della varietà non è l\'etimo'
assert lw('forse dal latino X', 'x') == [] and lw('composto da ago e puntura', 'agopuntura')[1][2] == 'puntura'
# il Wiktionnaire per il greco antico: i composti scritti con traslitterazione e glossa, il verbo, mai un etimo solo in
# parte («combiné avec»), mai un etimo greco in caratteri latini; il francese resta com'era
from etimi_wiktionnaire import leggi as lwn
assert [e for _, _, e, _, _, _ in lwn("Composé de ἀντί, antí (« opposé ») et de πόλις, pólis (« ville »).", 'Ἀντίπολις', 'grc')] == ['ἀντί', 'πόλις']
assert [e for _, _, e, _, _, _ in lwn("Composé de δῆμος, dêmos (« peuple »), σθένος, sthénos (« force ») et -ης, -ēs.", 'Δημοσθένης', 'grc')] == ['δῆμος', 'σθένος']
assert lwn("Du verbe χαίρω, khaírō (« se réjouir »).", 'χαῖρε', 'grc') == [(1, 'grc', 'χαίρω', 'derivazione', None, 3)]
assert lwn("Du verbe φύω, phúô (« naître ») combiné avec le verbe εἴλω.", 'φυλή', 'grc') == []
assert lwn("Dérivé de logos.", 'λογικός', 'grc') == [] and lwn("De l’indo-européen commun *bʰer-.", 'φέρω', 'grc') == []
assert lwn("Dérivé de chant, avec le suffixe -eur.", 'chanteur') == [(1, 'fr', 'chant', 'derivazione', '-eur', 3)]
# i due Wiktionary: concordano anche con un'altra forma di citazione o più in alto nella catena; due analisi italiane
# diverse non sono un disaccordo; un'altra lingua d'origine sì
from confronta_wikizionario import classifica as cw
assert cw([('la', 'ascendĕre')], {('la', 'ascendo'), ('ine', 'skend')}) == 'concorda'
assert cw([('la', 'papam')], {('la', 'papa')}) == 'concorda' and cw([('la', 'cycnus')], {('la', 'cygnus')}) == 'concorda'
assert cw([('it', 'poli-'), ('it', 'centro')], {('it', 'poli'), ('it', 'centrico')}) == 'concorda'
assert cw([('it', 'tavola')], {('la', 'tabula')}) == 'analisi', 'tavolo da tavola o dal latino: due analisi'
assert cw([('fr', 'destinataire')], {('la', 'destinatarius')}) == 'discorda'
assert cw([('grc', 'ὀκτάεδρος')], {('it', 'otta'), ('it', 'edro')}, formazione_italiana=True) == 'analisi', 'dotto o formazione'
assert cw([('fr', 'changer')], {('it', 'cangiare')}, formazione_italiana=True) == 'discorda'
assert cw([('la', 'casa')], {('la', 'caso')}) == 'discorda', 'parole corte: una lettera è un\'altra parola'
# greco: le regole che una coppia nota insegna (apprendi_greco.py), e una regola appresa che scatta solo su una base unica
from apprendi_greco import regole_della_coppia as rc, Modello
assert rc('σκοτιζω', ['σκοτοσ']) == [('S', 'ιζω', 'οσ')] and rc('καταβαινω', ['βαινω']) == [('P', 'κατα')]
assert rc('λαμπαδηφοροσ', ['λαμπασ', 'φερω']) == [('C', 'φοροσ', 'φερω')] and rc('φιλοσοφοσ', ['φιλοσ', 'σοφοσ']) == [('C', 'σοφοσ', 'σοφοσ')]
mg = Modello({'σκοτοσ': {'σκότος'}, 'κηρυσσω': {'κηρύσσω'}, 'ομοιοσ': {'ὅμοιος', 'ὁμοῖος'}}, {})
mg.S['ιζω'].add('οσ'); mg.S['ξισ'].add('σσω'); mg.S['οω'].add('οσ')
assert mg.scatti('σκοτιζω', 'σκοτίζω') == [(('S', 'ιζω', 'οσ'), ('σκότος',))]
assert mg.scatti('κηρυξισ', 'κήρυξις') == [(('S', 'ξισ', 'σσω'), ('κηρύσσω',))]
assert mg.scatti('ομοιοω', 'ὁμοιόω') == [], 'due basi con la stessa forma: nessuna previsione'
# verbo = preverbio + verbo: il preverbio più lungo, eliso solo davanti a vocale; la base dev'essere un verbo
from apprendi_greco import preverbio
assert preverbio('καταλυω') == 'κατα' and preverbio('καθαιρεω') == 'καθ' and preverbio('διερχομαι') == 'δι'
assert preverbio('τερπω') is None and preverbio('διαταξισ') is None and preverbio('περιαγω') == 'περι'
mv = Modello({'λυω': {'λύω'}, 'αλυω': {'ἀλύω'}, 'ταξισ': {'τάξις'}}, {})
assert mv.scatti('καταλυω', 'καταλύω') == [(('V', 'preverbio'), ('λύω',))], 'κατα- + λύω, non κατ- + ἀλύω'
assert mv.scatti('διαταξισ', 'διάταξις') == [], 'un nome non è un verbo composto'
# una regola piccola deve fare il 90%, una con almeno 100 casi l'85%; e tutte insieme, sulla prova, l'85% su almeno 30
from apprendi_greco import regola_buona, prova_superata
assert not regola_buona(10, 8, 6) and regola_buona(10, 9, 6) and regola_buona(809, 712, 671), 'precisione secondo i casi'
assert not regola_buona(4, 4, 4) and not regola_buona(20, 20, 9), 'pochi casi o poche esatte'
assert prova_superata(282, 248) and not prova_superata(328, 275) and not prova_superata(20, 20)
# ricostruzioni alternative: *gʰeh₁bʰ- è una variante di *gʰebʰ- (Wiktionary lo dice), e habeō e give stanno in una
# famiglia; il passaggio resta anche se la variante è una radice. *ker- e *ḱer- non si toccano
from filtra import ricostruzioni_alternative as ra
assert ra({'word': 'gʰeh₁bʰ-', 'senses': [{'alt_of': [{'word': '*gʰebʰ-'}]}]}) == [('gʰeh₁bʰ-', 'gʰebʰ-', 'alt_of')]
assert ra({'word': 'gʰebʰ-', 'forms': [{'form': '*gʰeh₁bʰ-', 'tags': ['alternative']}, {'form': '*x- (Beekes)', 'tags': ['alternative']}]}) \
    == [('gʰeh₁bʰ-', 'gʰebʰ-', 'alternative')]
cartella_v = tempfile.mkdtemp()
open(cartella_v + '/varianti.tsv', 'w').write('gʰeh₁bʰ-\tgʰebʰ-\ngʰebʰ-\tgʰeh₁bʰ-\nḱer-\tker-\n')
imp = Importatore()
imp.carica_chiusura('ine-pro', os.devnull, varianti=cartella_v + '/varianti.tsv')
habeo, give = imp.lessema('la', 'habeō'), imp.lessema('en', 'give')
r1, r2, r3 = imp.lessema('ine-pro', '*gʰeh₁bʰ-'), imp.lessema('ine-pro', '*gʰebʰ-'), imp.lessema('ine-pro', '*ker-')
arco(imp, habeo, r1); arco(imp, give, r2); arco(imp, imp.lessema('en', 'gift'), r2)
imp.unisci_varianti(); imp.togli_archi_impossibili(); imp.togli_cicli()
v = [(r['esito'], r['etimo'], r['tipo']) for r in imp.relazioni if r['tipo'] == 'variante']
assert v == [(r1, r2, 'variante')], v          # si citano a vicenda: principale *gʰebʰ-, con più parole sotto
assert imp.ipotesi[r1 + '#wikt-variante']['confidenza'] == 3
# una pagina con una radice tra gli omografi (वा: «o» e «soffiare»): l'etimo citato è la radice
cartella_sa = tempfile.mkdtemp()
open(cartella_sa + '/glosse.tsv', 'w').write('वा\t1\tconj\tor\t\nवा\t2\troot\tto blow\t\nदा\t1\troot\tto give\t\n')
imp = Importatore()
imp.carica_chiusura('sa', os.devnull, None, cartella_sa + '/glosse.tsv')
assert imp.risolvi('sa', 'वा', None)[2] == 2 and imp.risolvi('sa', 'दा', None)[2] == 1
# il numero d'etimologia dichiarato vale solo se la pagina in questa lingua ce l'ha: «दा#Etymology 2» (l'ancora è della
# pagina intera, anche di un'altra lingua) non fa una voce दा² che non c'è, e non entra nel banco delle regole sugli omografi
open(cartella_sa + '/glosse.tsv', 'a').write('धा\t2\tverb\tto put\t\n')
imp = Importatore()
imp.carica_chiusura('sa', os.devnull, None, cartella_sa + '/glosse.tsv')
assert imp.risolvi('sa', 'वा#Etymology 1', None)[1:3] == ('वा', 1) and imp.ultima_scelta == 'numero'
assert imp.risolvi('sa', 'दा#Etymology 2', None)[1:3] == ('दा', 1) and imp.ultima_scelta == 'difetto', imp.ultima_scelta
assert imp.risolvi('sa', 'वा#Etymology 3', None)[1:3] == ('वा', 2) and imp.ultima_scelta == 'radice', 'un numero che non c\'è: come senza'
assert imp.risolvi('sa', 'धा#Etymology 2', None)[1:3] == ('धा', 2) and imp.ultima_scelta == 'numero', 'il solo lemma è l\'etimologia 2'
assert imp.risolvi('sa', 'धा#Etymology 1', None)[2] == 1 and imp.ultima_scelta == 'difetto'
assert imp.stat['omografi_numero_non_della_pagina'] == 3, imp.stat
imp.voce({'w': 'दातृ', 'l': 'sa', 'tpl': [{'n': 'af', 'a': {'1': 'sa', '2': 'दा#Etymology 2', '3': '-तृ'}, 'e': ''}]}, 'sa')
assert [r['etimo'] for r in imp.relazioni if r['esito'] == imp.chiave_di('sa', 'दातृ')] == [imp.chiave_di('sa', 'दा')] \
    and not any('#' in k for k in imp.lessemi), ('l\'ancora non resta nel lemma', list(imp.lessemi))
# nella lingua di partenza una forma flessa citata va al suo lemma, come forma citata (quattrocchi < occhio, «occhi»)
import os, tempfile
cartella = tempfile.mkdtemp()
open(cartella + '/forme.tsv', 'w').write('occhi\tocchio\tplural\ntrovato\ttrovare\tpast,participle\n')
open(cartella + '/glosse.tsv', 'w').write('occhio\t1\tnoun\teye\t\n')
imp = Importatore()
imp.carica_chiusura('it', os.devnull, cartella + '/forme.tsv', cartella + '/glosse.tsv', base=True)
assert imp.risolvi('it', 'occhi', None)[1::2] == ('occhio', 'occhi'), imp.risolvi('it', 'occhi', None)
# il numero d'etimologia di una forma flessa è della sua pagina, non del lemma (occhi#Etymology 2 non è occhio²)
assert imp.risolvi('it', 'occhi#Etymology 2', None)[1:] == ('occhio', 1, 'occhi') and imp.ultima_scelta == 'difetto'
imp.voce({'w': 'quattrocchi', 'tpl': [{'n': 'af', 'a': {'1': 'it', '2': 'quattro', '3': 'occhi'}, 'e': ''}]})
archi = {(r['etimo'], r['forma']) for r in imp.relazioni if r['esito'] == imp.lessema('it', 'quattrocchi')}
from wiktionary import chiave
assert (imp.lessema('it', 'occhio'), 'occhi') in archi and chiave('it', 'occhi') not in imp.lessemi, archi
# l'inglese: il suo alfabeto, le sue forme verbali, niente sigle; entrano solo le voci con un'etimologia (--con-etimologia)
assert lemma_valido('en', 'hound') and lemma_valido('ang', 'þing') and lemma_valido('en', 'café') and lemma_valido('en', 'I')
assert not lemma_valido('en', '4x4') and not lemma_valido('en', 'A'), 'cifre e lettere isolate non sono parole'
assert ff(s('simple past tense and past participle of hound')) and ff(s('third-person singular simple present indicative form of hound'))
assert not ff(s('a dog used for hunting')), 'un senso lessicale resta'
# le forme italiane con pronomi attaccati non sono lemmi: dirvela, dandola; il lemma è l'infinito
assert ff(s('compound of the infinitive dire with ve (the conjunctive variant of vi) and la'))
assert lf(s('compound of the infinitive dire with ve (the conjunctive variant of vi) and la'))[0] == 'dire'
assert lf(s('compound of dando, the gerund of dare, with la'))[0] == 'dare'
assert lf(s('compound of fa\', the second-person singular imperative form of fare, with le'))[0] == 'fare'
assert not ff(s('A compound of mercury and another metal.')), 'una definizione che contiene «compound of» resta'
from filtra import non_parola
assert non_parola({'word': 'NASA', 'pos': 'name'}) and non_parola({'word': '&', 'pos': 'symbol'}) and non_parola({'word': 'lol', 'pos': 'abbrev'})
assert not non_parola({'word': 'laser', 'pos': 'noun'}) and not non_parola({'word': 'I', 'pos': 'pron'})
# le lingue si incontrano nello stesso nodo: la menzione con i segni e la voce senza sono la stessa pagina
from wiktionary import nome_pagina as npg
assert npg('ru', 'во́дка') == 'водка' and npg('ru', 'ёж') == 'ёж' and npg('ru', 'йод') == 'йод', 'ё e й sono lettere'
assert npg('ang', 'ċēol') == 'ceol' and npg('ang', 'sæterdæġ') == 'sæterdæg' and npg('enm', 'fōtmāl') == 'fotmal'
assert npg('non', 'háls') == 'háls' and npg('fr', 'dé') == 'dé' and npg('gem-pro', '*berô') == '*berô'
assert lemma_valido('ru', 'водка') and lemma_valido('de', 'Straße') and lemma_valido('fr', 'cœur') and not lemma_valido('ru', 'vodka')
# la parte del discorso dalle glosse: Haus, in tedesco, è un nome comune
from wiktionary import completa_glosse
import os, tempfile
td = tempfile.mkdtemp()
imp = Importatore()
haus = imp.lessema('de', 'Haus')
with open(f'{td}/de_glosse.tsv', 'w') as f:
    f.write('Haus\t1\tnoun\thouse\t\t\n')
completa_glosse(imp, f'{td}/de_glosse.tsv', 'de')
assert imp.lessemi[haus]['pos'] == 's.' and imp.scegli_glossa(imp.lessemi[haus]) == 'house', imp.lessemi[haus]
# un nome tedesco che il dump non ha (Besitzer in Ladenbesitzer) è un nome comune; un nome di due parole resta senza
bes, rd = imp.lessema('de', 'Besitzer'), imp.lessema('de', 'Rudolf Diesel')
imp.nomi_tedeschi()
assert imp.lessemi[bes]['pos'] == 's.' and imp.lessemi[rd]['pos'] is None
# la traslitterazione della voce stessa, per la ricerca: дом → dom
imp.voce({'w': 'дом', 'p': 'noun', 'en': None, 't': '', 'g': ['house'], 'h': [], 'c': None, 'rec': False, 'tpl': [], 'r': 'dom'}, lingua_voce='ru')
assert imp.lessemi[imp.lessema('ru', 'дом')]['translit'] == 'dom'
# la pronuncia: IPA con la varietà, sillabazione, audio; dal lemma con etimologia e dalla settima colonna delle glosse
import json
from filtra import pronuncia
pv = {'sounds': [{'ipa': '/ˈka.roː/', 'tags': ['Classical-Latin']}, {'ipa': '[ˈkaː.ro]', 'tags': ['Ecclesiastical-Latin']},
                 {'audio': 'LL-Q397 (lat)-caro.wav', 'ogg_url': 'https://upload.wikimedia.org/x/LL-Q397_caro.ogg'}, {'rhymes': '-aro'}],
      'hyphenations': [{'parts': ['ca', 'ro']}]}
assert pronuncia(pv) == {'i': [['/ˈka.roː/', 'Classical-Latin'], ['[ˈkaː.ro]', 'Ecclesiastical-Latin']], 's': 'ca‧ro', 'a': 'LL-Q397 (lat)-caro.wav'}, pronuncia(pv)
assert pronuncia({'sounds': [{'rhymes': '-aro'}]}) is None
# i dati della scheda: la riga delle forme e le accezioni con le etichette d'uso, senza i sensi che sono forme
from filtra import dati_scheda as sensi
sv = {'word': 'caro', 'head_templates': [{'expansion': 'carō f (genitive carnis); third declension'}],
      'senses': [{'glosses': ['flesh, meat']}, {'glosses': ['the body'], 'tags': ['figuratively', 'feminine']},
                 {'glosses': ['pulp of fruit'], 'topics': ['botany']}, {'glosses': ['dative of x'], 'form_of': [{'word': 'x'}]}]}
assert sensi(sv) == {'t': 'carō f (genitive carnis); third declension', 's': [['flesh, meat', ''], ['the body', 'figuratively'], ['pulp of fruit', 'botany']]}, sensi(sv)
assert sensi({'word': 'x', 'senses': []}) is None
assert pronuncia({'sounds': [{'ipa': '[ˈkaː.ro]', 'raw_tags': ['Ecclesiastical']}]})['i'] == [['[ˈkaː.ro]', 'Ecclesiastical']]
imp.voce({'w': 'caro', 'p': 'noun', 'en': None, 't': '', 'g': ['flesh'], 'h': [], 'c': None, 'rec': False, 'tpl': [], 'pr': pronuncia(pv)}, lingua_voce='la')
assert imp.lessemi[imp.lessema('la', 'caro')]['pronuncia']['s'] == 'ca‧ro'
with open(f'{td}/de_glosse2.tsv', 'w') as f:
    f.write('Haus\t1\tnoun\thouse\t\t\t' + json.dumps({'i': [['/haʊ̯s/', '']]}, ensure_ascii=False) + '\n')
imp2 = Importatore()
h2 = imp2.lessema('de', 'Haus')
completa_glosse(imp2, f'{td}/de_glosse2.tsv', 'de')
assert imp2.lessemi[h2]['pronuncia'] == {'i': [['/haʊ̯s/', '']]}, imp2.lessemi[h2]
import json, tempfile
d = tempfile.mkdtemp()
with open(f'{d}/en_lemmi.jsonl', 'w') as f:
    f.write(json.dumps({'w': 'hound', 'p': 'noun', 'en': None, 't': 'From Middle English hound.', 'g': ['A dog'], 'h': [], 'c': None,
                        'rec': False, 'tpl': [{'n': 'inh', 'a': {'1': 'en', '2': 'enm', '3': 'hound'}, 'e': 'hound'}]}) + '\n')
with open(f'{d}/en_glosse.tsv', 'w') as f:
    f.write('hound\t1\tnoun\tA dog\t\t\nwoof\t1\tintj\tthe bark of a dog\t\t\n')
for modo, attesi in (('con_etimologia', {'hound'}), ('intere', {'hound', 'woof'})):
    imp = Importatore()
    setattr(imp, modo, {'en'})
    imp.carica_chiusura('en', f'{d}/en_lemmi.jsonl', None, f'{d}/en_glosse.tsv')
    imp.chiudi(1); imp.aggiungi_lemmi_interi()
    lemmi = {l['lemma'] for l in imp.lessemi.values() if l['lingua'] == 'en'}
    assert lemmi == attesi, (modo, lemmi)
# con un elenco (il lessico comune) entrano solo i lemmi dell'elenco, senza nomi propri né locuzioni; le voci raggiunte sì
with open(f'{d}/en_lemmi.jsonl', 'a') as f:
    for w, p in (('Hounslow', 'name'), ('hound dog', 'noun'), ('houndfish', 'noun'), ('dog', 'noun')):
        f.write(json.dumps({'w': w, 'p': p, 'en': None, 't': '', 'g': [], 'h': [], 'c': None, 'rec': False,
                            'tpl': [{'n': 'inh', 'a': {'1': 'en', '2': 'enm', '3': w}, 'e': w}]}) + '\n')
imp = Importatore()
imp.con_etimologia, imp.elenco = {'en'}, {'en': {'hound', 'hounslow', 'hound dog'}}
imp.carica_chiusura('en', f'{d}/en_lemmi.jsonl', None, f'{d}/en_glosse.tsv')
imp.lessema('en', 'dog')
imp.chiudi(2)
lemmi = {l['lemma'] for l in imp.lessemi.values() if l['lingua'] == 'en'}
assert lemmi == {'hound', 'dog'}, lemmi
# con --esterni entrano anche le voci fuori elenco con l'etimo in un'altra lingua (kennel < anglonormanno), non i composti
with open(f'{d}/en_lemmi.jsonl', 'a') as f:
    f.write(json.dumps({'w': 'kennel', 'p': 'noun', 'en': None, 't': '', 'g': [], 'h': [], 'c': None, 'rec': False,
                        'tpl': [{'n': 'bor', 'a': {'1': 'en', '2': 'xno', '3': 'kenil'}, 'e': 'kenil'}]}) + '\n')
    f.write(json.dumps({'w': 'houndlike', 'p': 'adj', 'en': None, 't': '', 'g': [], 'h': [], 'c': None, 'rec': False,
                        'tpl': [{'n': 'suffix', 'a': {'1': 'en', '2': 'hound', '3': 'like'}, 'e': ''}]}) + '\n')
imp = Importatore()
imp.con_etimologia, imp.elenco, imp.esterni = {'en'}, {'en': {'hound'}}, {'en'}
imp.carica_chiusura('en', f'{d}/en_lemmi.jsonl', None, f'{d}/en_glosse.tsv')
imp.chiudi(2)
lemmi = {l['lemma'] for l in imp.lessemi.values() if l['lingua'] == 'en'}
assert lemmi == {'hound', 'dog', 'houndfish', 'kennel'}, lemmi
# la glossa: quella della voce stessa prima delle menzioni (t=bee); senza voce propria, quella già pubblicata
imp = Importatore()
for _ in range(3):
    api = imp.lessema('la', 'apis', glossa='bee')
imp.voce({'w': 'apis', 'p': 'noun', 'en': None, 't': '', 'g': ['bee (insect of the clade Anthophila)'], 'h': [], 'c': None, 'rec': False, 'tpl': []}, lingua_voce='la')
assert imp.scegli_glossa(imp.lessemi[api]) == 'bee (insect of the clade Anthophila)', imp.lessemi[api]
imp.glosse_precedenti = {api: 'bee'}
assert imp.scegli_glossa(imp.lessemi[api]) == 'bee', 'la glossa già pubblicata viene prima di quella della voce'
dr = imp.lessema('ine-pro', '*h₂eǵ-', glossa='to drive', ident='drive')
imp.lessemi[dr]['ident'] = 'drive'
imp.glosse_precedenti = {dr: 'drive'}
assert imp.scegli_glossa(imp.lessemi[dr]) == 'drive', 'l\'identificativo pubblicato di una radice omografa resta'
imp.glosse_precedenti = {}
es = imp.lessema('ine-pro', '*h₁es-', glossa='to be')
imp.lessema('ine-pro', '*h₁es-', glossa='to be'); imp.lessema('ine-pro', '*h₁es-', glossa='to be, exist')
assert imp.scegli_glossa(imp.lessemi[es]) == 'to be', 'senza glossa precedente vince la più citata'
imp.glosse_precedenti = {es: 'to be, exist'}
assert imp.scegli_glossa(imp.lessemi[es]) == 'to be, exist', 'la glossa pubblicata resta, se è ancora tra le candidate'
imp.glosse_precedenti = {es: 'to exist'}
assert imp.scegli_glossa(imp.lessemi[es]) == 'to be', 'una glossa pubblicata che non è più tra le candidate non resta'
# la prima glossa della pagina, una forma (gf), cede al primo senso lessicale, ma se è pubblicata resta
imp.voce({'w': 'audzināt', 'p': 'verb', 'en': None, 't': '', 'g': ['to raise, bring up'], 'h': [], 'c': None, 'rec': False,
          'tpl': [], 'gf': 'second-person plural present indicative of audzināt'}, lingua_voce='lv')
au = next(k for k, l in imp.lessemi.items() if l['lemma'] == 'audzināt')
assert imp.scegli_glossa(imp.lessemi[au]) == 'to raise, bring up', imp.lessemi[au]
imp.glosse_precedenti = {au: 'second-person plural present indicative of audzināt'}
assert imp.scegli_glossa(imp.lessemi[au]) == 'second-person plural present indicative of audzināt', 'la glossa pubblicata resta'
imp.glosse_precedenti = {}
# anche per una voce che una catena cita senza glossa e che prende la glossa dal file (completa_glosse)
fi = imp.lessema('it', 'fiori')
_g = os.path.join(d, 'glosse_fiori.tsv')
open(_g, 'w', encoding='utf-8').write('fiori\t1\tnoun\tclubs (suit of playing cards)\t\t\t\t\tplural of fiore\n')
completa_glosse(imp, _g, 'it')
assert imp.scegli_glossa(imp.lessemi[fi]) == 'clubs (suit of playing cards)', imp.lessemi[fi]
imp.glosse_precedenti = {fi: 'plural of fiore'}
assert imp.scegli_glossa(imp.lessemi[fi]) == 'plural of fiore', 'la glossa pubblicata resta anche dal file delle glosse'
imp.glosse_precedenti = {}
# un suffisso scritto senza trattino non è una base: forty < four + -y, non forty < «y»
imp = Importatore()
imp.chiusura['en'] = {'voci': [], 'lemmi': {'-y', 'forty', 'four'}, 'omografi': {}, 'forme': {}, 'participi': {}, 'flesse': {}, 'file_glosse': None}
forty, y, four = imp.lessema('en', 'forty'), imp.lessema('en', 'y'), imp.lessema('en', 'four')
arco(imp, forty, four)
imp.relazioni.append({**imp.relazioni[-1], 'chiave': forty + '#wikt#1', 'etimo': y, 'ordine': 2})
imp.togli_archi_impossibili()
assert [r['etimo'] for r in imp.relazioni if r['esito'] == forty] == [four], imp.relazioni
# i discendenti dichiarati: una parola senza etimologia prende l'arco dell'albero (agua < aqua), non un nodo incerto né
# ciò che gli sta sotto, non una parola con omografi, non una parola indoeuropea; e solo se la misura regge
import wiktionary
imp = Importatore()
aqua, acqua, agua, eau, ewe = (imp.lessema('la', 'aqua'), imp.lessema('it', 'acqua'), imp.lessema('es', 'agua'),
                               imp.lessema('fr', 'eau'), imp.lessema('fro', 'ewe'))
agua_pt = imp.lessema('pt', 'água')
aquarium, canna, canna2, wod = (imp.lessema('en', 'aquarium'), imp.lessema('it', 'canna'), imp.lessema('it', 'canna', omografo=2),
                                imp.lessema('ine-pro', '*wódr̥'))
arco(imp, acqua, aqua)
with open(f'{d}/discendenti.tsv', 'w') as f:
    f.write('aqua\t1\t\t1\tit\tacqua\t\n' 'aqua\t1\t\t1\tes\tagua\t\n' 'aqua\t1\t\t1\tfro\tewe\tunc\n'
            'aqua\t1\t\t2\tfr\teau\t\n' 'aqua\t1\t\t1\ten\taquarium\tbor\n' 'aqua\t1\t\t1\tit\tcanna\t\n'
            'aqua\t1\t\t1\tine-pro\t*wódr̥\t\n'
            # il nome di un ramo senza parola tiene il posto: ciò che gli sta sotto discende da aqua, non dal nodo prima
            'aqua\t1\t\t1\tit\tacqua\t\n' 'aqua\t1\t\t1\troa-ibe\t\t\n' 'aqua\t1\t\t2\tpt\tágua\t\n')
# una radice con omografe: l'arco va alla radice che la pagina dichiara con il suo identificativo, o a nessuna
vestire, pascolare = imp.lessema('ine-pro', '*wes-', ident='dress'), imp.lessema('ine-pro', '*wes-', ident='graze')
generica, veste, bosko = imp.lessema('ine-pro', '*wes-'), imp.lessema('grc', 'ἐσθής'), imp.lessema('grc', 'βόσκω')
imp.id_proprio[generica] = 'dress'
with open(f'{d}/discendenti_pie.tsv', 'w') as f:
    f.write('wes-\t1\t1\t1\tgrc\tἐσθής\t\n' 'wes-\t2\t1\t1\tgrc\tβόσκω\t\n')
wiktionary.DISCENDENTI_DICHIARATI = (5, 0.85)
imp.collega_discendenti([('la', f'{d}/discendenti.tsv')])
assert imp.stat['discendenti_regola_non_applicata'] == 3 and not imp.stat['discendenti_collegati'], imp.stat
wiktionary.DISCENDENTI_DICHIARATI = (1, 0.85)
imp.collega_discendenti([('la', f'{d}/discendenti.tsv'), ('ine-pro', f'{d}/discendenti_pie.tsv')])
nuovi = {(r['esito'], r['etimo'], r['tipo'], r['conf']) for r in imp.relazioni if r['ipotesi'].endswith('#wikt-discendente')}
assert nuovi == {(agua, aqua, 'eredita', 2), (aquarium, aqua, 'prestito', 2), (agua_pt, aqua, 'eredita', 2), (veste, vestire, 'eredita', 2)}, nuovi
assert imp.ipotesi[agua + '#wikt-discendente']['etichetta'] == 'Wiktionary (discendente dichiarato)'
wiktionary.DISCENDENTI_DICHIARATI = (500, 0.85)
# le parole nuove dei rami antichi: entra il discendente che ha la sua pagina in una lingua di chiusura (gotico watō),
# non quello senza pagina, non una locuzione, non una pagina con omografi, non sotto una lingua fuori dall'elenco
imp = Importatore()
vuoto = {'voci': [], 'omografi': {}, 'forme': {}, 'participi': {}, 'flesse': {}, 'file_glosse': None}
imp.chiusura['got'] = {**vuoto, 'lemmi': {'𐍅𐌰𐍄𐍉', '𐌰𐌷𐍈𐌰'}, 'omografi': {'𐌰𐌷𐍈𐌰': [(1, set()), (2, set())]}}
imp.chiusura['es'] = {**vuoto, 'lemmi': {'agua'}}
# una pagina che è solo la grafia alternativa di un'altra parola non entra; e una parola entrata che resta senza
# etimologia e senza derivati esce
with open(f'{d}/got_glosse.tsv', 'w') as f:
    f.write('𐍅𐌰𐍄𐍉\t1\tnoun\twater\n' '𐍅𐌰𐍄𐍉𐌽\t1\tnoun\talternative form of 𐍅𐌰𐍄𐍉\n')
imp.chiusura['got']['lemmi'].add('𐍅𐌰𐍄𐍉𐌽')
imp.chiusura['got']['file_glosse'] = f'{d}/got_glosse.tsv'
acqua_pie, aqua = imp.lessema('ine-pro', '*wódr̥'), imp.lessema('la', 'aqua')
with open(f'{d}/discendenti_semina.tsv', 'w') as f:
    f.write('wódr̥\t1\t1\t1\tgot\t𐍅𐌰𐍄𐍉\t\n' 'wódr̥\t1\t1\t1\tgot\t𐍅𐌰𐍄𐌰\t\n' 'wódr̥\t1\t1\t1\tgot\t𐌰𐌷𐍈𐌰\t\n'
            'wódr̥\t1\t1\t1\tgot\t𐍅𐌰𐍄𐍉 𐍅𐌰𐍄𐍉\t\n' 'wódr̥\t1\t1\t1\txx\tboh\t\n' 'wódr̥\t1\t1\t1\tgot\t𐍅𐌰𐍄𐍉𐌽\t\n')
with open(f'{d}/discendenti_semina_la.tsv', 'w') as f:
    f.write('aqua\t1\t\t1\tes\tagua\t\n')
percorsi = [('ine-pro', f'{d}/discendenti_semina.tsv'), ('la', f'{d}/discendenti_semina_la.tsv')]
assert imp.semina_discendenti(percorsi, {'ine-pro', 'grc'}) == 1, imp.stat
assert {l['lemma'] for l in imp.lessemi.values() if l['lingua'] == 'got'} == {'𐍅𐌰𐍄𐍉'}, imp.lessemi.keys()
assert not any(l['lingua'] == 'es' for l in imp.lessemi.values()), 'il latino non è tra i rami da cui si semina'
assert imp.semina_discendenti(percorsi, {'ine-pro', 'grc'}) == 0, 'la seconda volta non c\'è più niente da seminare'
assert imp.stat['discendenti_sole_varianti'] == 2, imp.stat
imp.togli_seminati_orfani()
assert not any(l['lingua'] == 'got' for l in imp.lessemi.values()) and imp.stat['discendenti_seminati_orfani'] == 1
# le lingue antiche del confronto entrano anche dal basso (--risali): un lemma ittita entra se un etimo della sua pagina
# (o la radice che dichiara) è già nel dizionario; non per un confronto, non un nome proprio, non un etimo nuovo
imp = Importatore()
imp.lessema('ine-pro', '*wódr̥'); imp.lessema('ine-pro', '*(s)ker-', ident='cut')
v = lambda tpl, p='noun', w='𒉿𒀀𒋻': {'w': w, 'p': p, 'tpl': tpl}
assert imp.etimo_presente(v([{'n': 'inh', 'a': {'1': 'hit', '2': 'ine-pro', '3': '*wódr̥'}}]))
assert imp.etimo_presente(v([{'n': 'root', 'a': {'1': 'hit', '2': 'ine-pro', '3': '*(s)ker-'}}]))
assert not imp.etimo_presente(v([{'n': 'cog', 'a': {'1': 'grc', '2': 'ὕδωρ'}}]))
assert not imp.etimo_presente(v([{'n': 'inh', 'a': {'1': 'hit', '2': 'ine-pro', '3': '*wódr̥'}}], p='name'))
assert not imp.etimo_presente(v([{'n': 'inh', 'a': {'1': 'hit', '2': 'ine-pro', '3': '*h₂ébʰō'}}]))
# una lingua con le sole voci che hanno un'etimologia (le romanze): mai un nome proprio, una locuzione o una contrazione;
# nelle lingue intere (latino) anche i nomi propri
imp = Importatore()
imp.con_etimologia, imp.intere = {'es'}, {'la'}
assert imp.ammessa('es', {'w': 'estornino', 'p': 'noun'})
assert not imp.ammessa('es', {'w': 'del', 'p': 'contraction'}) and not imp.ammessa('es', {'w': 'Madrid', 'p': 'name'})
assert not imp.ammessa('es', {'w': 'a menudo', 'p': 'adv'})
assert imp.ammessa('la', {'w': 'Romanus', 'p': 'name'})
# un prefisso senza base aspetta l'etimo dopo il «+» (agăța = a- + *accaptiāre); senza «+» la catena si ferma come prima;
# un primo etimo che non è una forma valida (preb(i)ter) lascia il posto al successivo (preot < presbyter)
imp = Importatore()
imp.voce({'w': 'agăța', 'p': 'verb', 't': 'From a- + Vulgar Latin *accaptiāre.', 'g': ['x'], 'tpl': [
    {'n': 'af', 'a': {'1': 'ro', '2': 'a-'}, 'e': 'a-'}, {'n': 'inh', 'a': {'1': 'ro', '2': 'la-vul', '3': '*accaptiāre'}, 'e': 'Vulgar Latin *accaptiāre'}]}, lingua_voce='ro')
imp.voce({'w': 'zzzu', 'p': 'verb', 't': 'From a- (prefix). Compare Latin xyz.', 'g': ['x'], 'tpl': [
    {'n': 'af', 'a': {'1': 'ro', '2': 'a-'}, 'e': 'a-'}, {'n': 'der', 'a': {'1': 'ro', '2': 'la', '3': 'xyz'}, 'e': 'Latin xyz'}]}, lingua_voce='ro')
imp.voce({'w': 'preot', 'p': 'noun', 't': 'Vulgar Latin preb(i)ter, popular variant of Latin presbyter.', 'g': ['x'], 'tpl': [
    {'n': 'inh+', 'a': {'1': 'ro', '2': 'la-vul', '3': '', '4': 'preb(i)ter'}, 'e': 'Vulgar Latin preb(i)ter'},
    {'n': 'inh', 'a': {'1': 'ro', '2': 'la', '3': 'presbyter'}, 'e': 'Latin presbyter'}]}, lingua_voce='ro')
archi = {(r['esito'].split(':', 2)[2], r['etimo'].split(':', 2)[2], r['affisso']) for r in imp.relazioni}
assert archi == {('agăța', '*accaptiare', 'a-'), ('preot', 'presbyter', None)}, archi
# una parola indoeuropea con la sua pagina, anche senza etimologia, non prende un etimo dalla catena di un'altra pagina: nella
# pagina di Nero «… from *h₂nḗr. … It is possible that the term was borrowed from Sabine nerō» non fa di *h₂nḗr un prestito
# dal sabino; e il sabino discende dal protoitalico
from wiktionary import antenato_lingua, nome_pagina
assert antenato_lingua('sbv') == 'itc-pro'
# dentro le lingue germaniche l'antenato immediato: l'inglese discende dall'antico inglese, lo svedese dal norreno, l'afrikaans
# dall'olandese; non il contrario, e lo yiddish non è un antenato del tedesco
from wiktionary import discende_da
assert discende_da('en', 'ang') and discende_da('sv', 'non') and discende_da('af', 'nl') and discende_da('en', 'gem-pro')
assert not discende_da('ang', 'en') and not discende_da('non', 'sv') and not discende_da('de', 'yi') and not discende_da('da', 'nb')
# il ripiego sulla radice dichiarata: nella stessa lingua la cima ha la forma della radice (*trémti < *trem-, *puH-yós
# < *pewH-, *ḱád-e-ti < *ḱh₂d-, *teh₂tis < *(s)teh₂-), non *úp < *men- né *dwóh₁ < *pel-
from wiktionary import ha_la_forma_della_radice as _hf
assert _hf('trémti', 'trem-') and _hf('puH-yós', 'pewH-') and _hf('ḱád-e-ti', 'ḱh₂d-') and _hf('teh₂tis', '(s)teh₂-')
assert _hf('h₁wogʷʰ-eye-ti', 'h₁wegʷʰ-') and _hf('wi-wǵʰ-é-ti', 'weǵʰ-') and _hf('káput', 'kap-')
assert not _hf('úp', 'men-') and not _hf('dwóh₁', 'pel-') and not _hf('dóru', 'weyd-')
# una forma ricostruita in alfabeto latino non ha traslitterazione (*bʰōw- «literally»), e nessuna voce ne ha una di HTML;
# le altre scritture la tengono
imp = Importatore()
assert imp.lessemi[imp.lessema('ine-pro', '*bʰōw-', translit='literally')]['translit'] is None
assert imp.lessemi[imp.lessema('sla-pro', '*mьrzěti', translit='ě/i-conjugation')]['translit'] is None
assert imp.lessemi[imp.lessema('egy', 'pr-ꜥꜣ', translit='<i class="Latn mention">pr-ꜥꜣ</i>')]['translit'] is None
assert imp.lessemi[imp.lessema('got', '*𐌲𐌰𐌱𐌹𐌻𐌰', translit='*gabila')]['translit'] == '*gabila'
# per una forma ricostruita una glossa che è un affisso è il suo discendente (*-kos «-y»), non il suo senso
imp = Importatore()
_k = imp.lessema('ine-pro', '*-kos', glossa='-y')
assert imp.scegli_glossa(imp.lessemi[_k]) is None
imp.lessema('ine-pro', '*-kos', glossa='adjectival suffix')
assert imp.scegli_glossa(imp.lessemi[_k]) == 'adjectival suffix'
# l'accento delle citazioni non sta nel titolo della pagina: bulgaro, antico slavo orientale, ruteno antico, sloveno; il
# ceco, il polacco e il serbocroato tengono l'acuto delle loro lettere
assert nome_pagina('bg', 'слу́жа') == 'служа' and nome_pagina('zle-ort', 'ора́ти') == 'орати' and nome_pagina('sl', 'jézik') == 'jezik'
assert nome_pagina('cs', 'dál') == 'dál' and nome_pagina('pl', 'ósmy') == 'ósmy' and nome_pagina('sh', 'ćuprija') == 'ćuprija'
assert nome_pagina('sh', 'rȍđen') == 'rođen' and nome_pagina('sh', 'ра̀чӯн') == 'рачун' and nome_pagina('sh', 'krèpati') == 'krepati'
assert nome_pagina('mk', 'аспира́нт') == 'аспирант' and nome_pagina('mk', 'ќе') == 'ќе' and nome_pagina('mk', 'ѓубре') == 'ѓубре'
assert nome_pagina('bg', 'а̀виомотор') == 'авиомотор' and nome_pagina('bg', 'ѝ') == 'ѝ' and nome_pagina('bg', 'следя́') == 'следя' and nome_pagina('bg', 'ю́ноша') == 'юноша' and nome_pagina('sl', 'nosīti') == 'nositi'
# un lemma di sole cifre o segni non è una parola
from wiktionary import senza_lettere
assert senza_lettere('24') and senza_lettere('+') and senza_lettere('++') and senza_lettere('🎻') and senza_lettere('1-2-3')
assert not senza_lettere('ἄλφα') and not senza_lettere('18-enne') and not senza_lettere('h₂ner') and not senza_lettere('')
# e la tabella delle lingue porta quell'antenato anche per le germaniche non curate (svedese < svedese antico)
import tempfile
imp = Importatore()
imp.lessema('sv', 'djur'); imp.lessema('gmq-osw', 'diur'); imp.lessema('non', 'dýr')
_d = tempfile.mkdtemp(); imp.scrivi(_d)
_l = {r.split('\t')[0]: r.rstrip('\n').split('\t') for r in open(_d + '/lingue.tsv', encoding='utf-8')}
assert _l['sv'][5:8] == ['indoeuropea', 'germanica', 'gmq-osw'] and _l['gmq-osw'][7] == 'non', (_l['sv'], _l['gmq-osw'])
# le slave e le romanze con le loro fasi; anche le lingue del seme prendono l'antenato immediato che il dizionario ha
# (inglese < medio inglese, non antico inglese), e una lingua non è una varietà della sua famiglia (roa-opt non è di roa)
assert discende_da('ru', 'orv') and discende_da('bg', 'cu') and discende_da('pl', 'zlw-opl') and discende_da('sla-pro', 'ine-bsl-pro')
assert not discende_da('orv', 'ru') and not discende_da('cu', 'bg') and not discende_da('ru', 'pl')
assert discende_da('es', 'osp') and discende_da('fr', 'fro') and discende_da('pt', 'roa-opt') and not discende_da('fro', 'fr')
# le lingue semitiche: l'ebraico risale all'ebraico biblico e al protosemitico, il siriaco all'aramaico
assert discende_da('he', 'hbo') and discende_da('he', 'sem-pro') and discende_da('syc', 'arc') and discende_da('akk', 'sem-pro')
assert not discende_da('hbo', 'he') and not discende_da('arc', 'syc') and not discende_da('he', 'arc')
from wiktionary import primo_antenato
assert primo_antenato('he', {'hbo', 'sem-pro'}) == 'hbo' and primo_antenato('hbo', {'sem-pro'}) == 'sem-pro'
# --senza-nomi: una lingua intera senza nomi propri né locuzioni (l'ebraico)
imp_sn = Importatore(); imp_sn.intere = {'he', 'arc'}; imp_sn.senza_nomi = {'he'}
assert not imp_sn.ammessa('he', {'w': 'דוד', 'p': 'name'}) and not imp_sn.ammessa('he', {'w': 'בית ספר', 'p': 'noun'})
assert imp_sn.ammessa('he', {'w': 'בית', 'p': 'noun'}) and imp_sn.ammessa('arc', {'w': 'אלהא', 'p': 'name'})
imp = Importatore()
for _c, _w in [('en', 'tree'), ('enm', 'tre'), ('roa-opt', 'arvor'), ('uk', 'дерево'), ('zle-ort', 'дерево')]:
    imp.lessema(_c, _w)
_d = tempfile.mkdtemp(); imp.scrivi(_d)
_l = {r.split('\t')[0]: r.rstrip('\n').split('\t') for r in open(_d + '/lingue.tsv', encoding='utf-8')}
assert _l['en'][7] == 'enm' and _l['enm'][7] == 'ang', (_l['en'], _l['enm'])
assert _l['roa-opt'][7] == 'la' and _l['roa-opt'][8] == '\\N', _l['roa-opt']
assert _l['uk'][7] == 'zle-ort', _l['uk']          # l'ucraino medio non c'è: si salta
assert _l['la-vul'][7] == '\\N', _l['la-vul']      # il latino volgare resta una varietà, non una lingua figlia
imp = Importatore()
imp.chiusura['ine-pro'] = {'voci': [], 'omografi': {}, 'forme': {}, 'participi': {}, 'flesse': {}, 'file_glosse': None,
                           'lemmi': {nome_pagina('ine-pro', 'h₂nḗr')}}
imp.voce({'w': 'Nero', 'p': 'name', 'g': ['Nero'], 'tpl': [
    {'n': 'inh', 'a': {'1': 'la', '2': 'itc-pro', '3': '*nēr'}, 'e': 'Proto-Italic *nēr'},
    {'n': 'der', 'a': {'1': 'la', '2': 'ine-pro', '3': '*h₂nḗr'}, 'e': 'Proto-Indo-European *h₂nḗr'},
    {'n': 'bor', 'a': {'1': 'la', '2': 'sbv', '3': 'nerō'}, 'e': 'Sabine nerō'}],
    't': 'From Proto-Italic *nēr, from Proto-Indo-European *h₂nḗr. It is possible that the term was borrowed from Sabine nerō.'}, lingua_voce='la')
imp.risolvi_intermedi()
assert not [h for h in imp.ipotesi.values() if h['esito'] == imp.chiave_di('ine-pro', '*h₂nḗr')]
assert [h for h in imp.ipotesi.values() if h['esito'] == imp.chiave_di('itc-pro', '*nēr')], 'il passaggio *nēr < *h₂nḗr resta'
# una radice con l'identificativo tra parentesi, come nei nomi delle categorie («*h₃ed- (bite)»), è la radice omografa con
# quell'identificativo, non una voce a sé; una forma ricostruita che non è una radice resta com'è
imp = Importatore()
assert imp.lessema('ine-pro', '*h₃ed- (bite)') == imp.lessema('ine-pro', '*h₃ed-', ident='bite') == 'enwikt:ine-pro:*h₃ed-@bite'
assert imp.lessemi['enwikt:ine-pro:*h₃ed-@bite']['lemma'] == 'h₃ed-'
assert imp.lessema('la-vul', '*veranum (tempus)') == 'enwikt:la-vul:*veranum (tempus)'
# il Wiktionnaire scrive l'etimo latino all'infinito («Du latin calculare»): va alla voce del dizionario, alla prima persona
from etimi_wiktionnaire import verbo_latino
_v = {('la', 'calculo'), ('la', 'loquor'), ('la', 'rosa')}
assert (verbo_latino('calculāre', _v), verbo_latino('loqui', _v), verbo_latino('rosa', _v), verbo_latino('xyzare', _v)) == ('calculo', 'loquor', 'rosa', 'xyzare')
# le radici semitiche: la parola araba dichiara la sua radice ({{etymon|ar|:root|…}}, {{ar-root}}, {{ar-rootbox}}) e, se la pagina
# non dà un altro etimo, ne deriva; una radice di un'altra lingua (ar-root in una voce italiana) non conta
from filtra import radice_semitica as rs
assert rs([{'name': 'etymon', 'args': {'1': 'ar', 'id': 'book', '2': ':root', '3': 'ك ت ب<id:root>'}}], 'ar')['args']['3'] == 'ك ت ب'
assert rs([{'name': 'ar-rootbox', 'args': {'1': 'ق ل ب'}}], 'ar')['name'] == 'radice'
assert rs([{'name': 'ar-root', 'args': {'1': 'خ ل ف'}}], 'it') is None
imp = Importatore()
imp.voce({'w': 'كتاب', 'p': 'noun', 't': '', 'g': ['book'], 'tpl': [{'n': 'radice', 'a': {'1': 'ar', '2': 'ar', '3': 'ك ت ب'}, 'e': ''}]}, lingua_voce='ar')
assert [(r['tipo'], imp.lessemi[r['etimo']]['lemma']) for r in imp.relazioni] == [('derivazione', 'ك ت ب')], imp.relazioni
# un segno di una scrittura non è una parola: il segno sillabico 𐀆 e il numerale 𐄉 escono, la congiunzione 𐀤 resta
imp = Importatore()
for lemma, glossa in (('𐀆', 'The Linear B syllabic letter ⟨de⟩.'), ('𐄉', 'three, 3'), ('𐀤', 'and')):
    imp.lessema('gmy', lemma, glossa=glossa)
imp.togli_non_validi()
assert {l['lemma'] for l in imp.lessemi.values()} == {'𐀤'}, imp.lessemi.keys()
PY
# le parole ricostruite in due voci (*kʷetwóres dalle pagine sanscrite, *kʷetwóres@four da quelle greche): decide la pagina,
# anche quando non ha un etimo leggibile e in lemmi.jsonl non c'è. Dal filtro (gli identificativi in glosse.tsv) all'unione
PROVA=$(mktemp -d)
cat > "$PROVA/ine-pro.jsonl" <<'JSON'
{"word": "kʷetwóres", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/kʷetwóres", "pos": "num", "etymology_text": "Unknown.", "etymology_templates": [{"name": "etymon", "args": {"1": "ine-pro", "id": "four", "tree": "1"}, "expansion": ""}], "senses": [{"glosses": ["four"]}]}
{"word": "swéḱs", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/swéḱs", "pos": "num", "senses": [{"glosses": ["six"], "senseid": ["ine-pro:six"]}]}
{"word": "h₂ŕ̥tḱos", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/h₂ŕ̥tḱos", "pos": "noun", "senses": [{"glosses": ["bear"]}]}
{"word": "bʰeh₂-", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/bʰeh₂-", "pos": "root", "etymology_templates": [{"name": "etymon", "args": {"1": "ine-pro", "id": "speak"}, "expansion": ""}], "senses": [{"glosses": ["to speak"]}]}
{"word": "ḱwṓ", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/ḱwṓ", "pos": "noun", "senses": [{"glosses": ["dog"]}]}
{"word": "pewǵ-", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/pewǵ-", "pos": "root", "senses": [{"glosses": ["to prick, to punch"]}]}
{"word": "treb-", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/treb-", "pos": "root", "senses": [{"glosses": ["wooden beam"]}]}
{"word": "welg-", "lang_code": "ine-pro", "original_title": "Reconstruction:Proto-Indo-European/welg-", "pos": "root", "senses": [{"glosses": ["moist, wet"]}]}
JSON
cat > "$PROVA/sla-pro.jsonl" <<'JSON'
{"word": "bukъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/bukъ", "etymology_number": 1, "pos": "noun", "etymology_text": "From *bučati.", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "onomatopoeia"}, "expansion": ""}, {"name": "der", "args": {"1": "sla-pro", "2": "sla-pro", "3": "*bučati"}, "expansion": "*bučati"}], "senses": [{"glosses": ["echo, noise of splashing water"]}]}
{"word": "bukъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/bukъ", "etymology_number": 2, "pos": "noun", "etymology_text": "Borrowed from Proto-Germanic *bōks.", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "beech"}, "expansion": ""}, {"name": "bor", "args": {"1": "sla-pro", "2": "gem-pro", "3": "*bōks"}, "expansion": "Proto-Germanic *bōks"}], "senses": [{"glosses": ["beech"]}]}
{"word": "lěpъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/lěpъ", "etymology_number": 1, "pos": "noun", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "glue"}, "expansion": ""}], "senses": [{"glosses": ["glue"]}]}
{"word": "lěpъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/lěpъ", "etymology_number": 2, "pos": "adj", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "beautiful"}, "expansion": ""}], "senses": [{"glosses": ["beautiful"]}]}
{"word": "bogъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/bogъ", "etymology_number": 1, "pos": "noun", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "portion"}, "expansion": ""}], "senses": [{"glosses": ["portion, wealth"]}]}
{"word": "bogъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/bogъ", "etymology_number": 2, "pos": "noun", "etymology_templates": [{"name": "etymid", "args": {"1": "sla-pro", "2": "god"}, "expansion": ""}], "senses": [{"glosses": ["god"]}]}
{"word": "divъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/divъ", "etymology_number": 1, "pos": "noun", "senses": [{"glosses": ["wonder, astonishment"]}]}
{"word": "divъ", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/divъ", "etymology_number": 2, "pos": "adj", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "unusual"}, "expansion": ""}], "senses": [{"glosses": ["astonishing, unusual"]}]}
{"word": "dorga", "lang_code": "sla-pro", "original_title": "Reconstruction:Proto-Slavic/dorga", "pos": "noun", "etymology_templates": [{"name": "etymon", "args": {"1": "sla-pro", "id": "track"}, "expansion": ""}], "senses": [{"glosses": ["track, trail"]}]}
JSON
cat > "$PROVA/gem-pro.jsonl" <<'JSON'
{"word": "wihtiz", "lang_code": "gem-pro", "original_title": "Reconstruction:Proto-Germanic/wihtiz", "etymology_number": 1, "pos": "noun", "etymology_text": "From Proto-Indo-European *wékʷtis.", "etymology_templates": [{"name": "etymon", "args": {"1": "gem-pro", "id": "essence"}, "expansion": ""}, {"name": "inh", "args": {"1": "gem-pro", "2": "ine-pro", "3": "*wékʷtis"}, "expansion": "Proto-Indo-European *wékʷtis"}], "senses": [{"glosses": ["essence, being"], "senseid": ["gem-pro:thing"]}]}
{"word": "wihtiz", "lang_code": "gem-pro", "original_title": "Reconstruction:Proto-Germanic/wihtiz", "etymology_number": 2, "pos": "noun", "senses": [{"glosses": ["weight"], "senseid": ["gem-pro:weight"]}]}
{"word": "wistiz", "lang_code": "gem-pro", "original_title": "Reconstruction:Proto-Germanic/wistiz", "etymology_number": 1, "pos": "noun", "senses": [{"glosses": ["food, provisions"]}]}
{"word": "wistiz", "lang_code": "gem-pro", "original_title": "Reconstruction:Proto-Germanic/wistiz", "etymology_number": 2, "pos": "noun", "etymology_templates": [{"name": "etymon", "args": {"1": "gem-pro", "id": "being"}, "expansion": ""}], "senses": [{"glosses": ["being, stay"]}]}
{"word": "fukkōną", "lang_code": "gem-pro", "original_title": "Reconstruction:Proto-Germanic/fukkōną", "etymology_number": 1, "pos": "verb", "etymology_templates": [{"name": "etymon", "args": {"1": "gem-pro", "id": "blow"}, "expansion": ""}], "senses": [{"glosses": ["to blow, gust"]}]}
{"word": "fukkōną", "lang_code": "gem-pro", "original_title": "Reconstruction:Proto-Germanic/fukkōną", "etymology_number": 2, "pos": "verb", "etymology_templates": [{"name": "etymon", "args": {"1": "gem-pro", "id": "strike"}, "expansion": ""}], "senses": [{"glosses": ["to strike, assail"]}]}
JSON
for L in ine-pro sla-pro gem-pro; do
  LINGUA=$L python3 filtra.py "$PROVA/$L.lemmi" "$PROVA/$L.glosse" < "$PROVA/$L.jsonl" 2> /dev/null
done
python3 - "$PROVA" <<'PY'
import gzip, subprocess, sys
from wiktionary import Importatore, etimi_simili, parole
d = sys.argv[1]
righe = lambda f: [r.rstrip('\n').split('\t') for r in open(f'{d}/{f}', encoding='utf-8')]
g = {(r[0], r[1]): r[9:] for f in ('ine-pro.glosse', 'sla-pro.glosse') for r in righe(f)}
assert g[('kʷetwóres', '1')] == ['four', ''] and g[('swéḱs', '1')] == ['', 'six'] and g[('h₂ŕ̥tḱos', '1')] == ['', ''], g
assert g[('bukъ', '2')] == ['beech', ''] and g[('bogъ', '2')] == ['', 'god'], g
assert not any(x in open(f'{d}/ine-pro.lemmi', encoding='utf-8').read() for x in ('kʷetwóres', 'swéḱs')), 'senza etimo non va tra i lemmi'

def prova(citazioni, precedenti={}, definite={}):
    """Le voci e gli archi dopo le letture e l'unione: citazioni è un elenco di (lingua, parola, [(etimo, identificativo, e se c'è la
    glossa della citazione), …], e se c'è la glossa della parola)."""
    imp = Importatore()
    imp.glosse_precedenti, imp.glosse_definite = dict(precedenti), dict(definite)
    for l in ('ine-pro', 'sla-pro', 'gem-pro'):
        imp.carica_chiusura(l, f'{d}/{l}.lemmi', glosse=f'{d}/{l}.glosse')
    for lingua, parola, catena, *g in citazioni:
        testo = 'From ' + ', from '.join(e.split(':', 1)[1] for e, *_ in catena) + '.'
        imp.voce({'w': parola, 'p': 'noun', 't': testo, 'g': g or ['x'], 'tpl': [
            {'n': 'inh', 'a': {'1': lingua, '2': e.split(':', 1)[0], '3': e.split(':', 1)[1], **({'id': i} if i else {}), **({'t': t[0]} if t else {})},
             'e': e.split(':', 1)[1]} for e, i, *t in catena]}, lingua_voce=lingua, parola=parola)
    imp.chiudi(3)
    imp.unisci_identificativi()
    imp.risolvi_intermedi()
    imp.accogli_principali()
    return imp
voci = lambda imp, lemma: sorted(k.split(':', 2)[2] for k, l in imp.lessemi.items() if l['lemma'] == lemma)
sotto = lambda imp, k: sorted(imp.lessemi[r['esito']]['lemma'] for r in imp.relazioni if r['etimo'] == f'enwikt:{k}')
glossa = lambda imp, k: imp.scegli_glossa(imp.lessemi[f'enwikt:{k}'])
Q, S = 'ine-pro:*kʷetwóres', 'ine-pro:*swéḱs'

# il numerale: la pagina si dà l'identificativo, e il sanscrito e il greco stanno sotto una voce sola, con la glossa della pagina
imp = prova([('sa', 'चतुर्', [(Q, None)]), ('grc', 'τέσσαρες', [(Q, 'four')]), ('grc', 'ἕξ', [(S, 'six')]), ('sa', 'षष्', [(S, None)]),
             ('grc', 'ἄρκτος', [('ine-pro:*h₂ŕ̥tḱos', 'animal')]), ('la', 'ursus', [('ine-pro:*h₂ŕ̥tḱos', None)]),
             ('pl', 'droga', [('sla-pro:*dorga', 'road')]), ('ru', 'дорога', [('sla-pro:*dorga', None)])])
assert voci(imp, 'kʷetwóres') == ['*kʷetwóres'] and sotto(imp, Q) == ['τέσσαρες', 'चतुर्'], (voci(imp, 'kʷetwóres'), sotto(imp, Q))
assert voci(imp, 'swéḱs') == ['*swéḱs'] and glossa(imp, S) == 'six' and glossa(imp, Q) == 'four' and imp.lessemi[f'enwikt:{Q}']['pos'], imp.lessemi
# una pagina con una sola etimologia, senza identificativo o con un altro: è la stessa parola
assert voci(imp, 'h₂ŕ̥tḱos') == ['*h₂ŕ̥tḱos'] and voci(imp, 'dorga') == ['*dorga'] and sotto(imp, 'sla-pro:*dorga') == ['droga', 'дорога']
assert (imp.stat['identificativi_uniti'], imp.stat['identificativi_dichiarato_dalla_pagina'],
        imp.stat['identificativi_pagina_con_una_sola_etimologia']) == (4, 2, 2), imp.stat
assert not imp.con_ident, 'una parola unita non è più tra quelle con omografi'
# con più identificativi la citazione senza non si sa di quale sia, e la parola resta com'è, se la pagina ha più etimologie (*bukъ);
# se ne ha una sola, è sua la voce il cui identificativo lei dichiara (track) o che ne ha il senso (trail, *leuhtaz@brightness «light,
# bright»), non un'altra (road, *vьsь@all con la pagina di *vьsь «village»)
imp = prova([('ru', 'дорога', [('sla-pro:*dorga', None)]), ('pl', 'droga', [('sla-pro:*dorga', 'track')]), ('cs', 'dráha', [('sla-pro:*dorga', 'trail')]),
             ('sl', 'draga', [('sla-pro:*dorga', 'road')]), ('ru', 'бук', [('sla-pro:*bukъ', None)]), ('pl', 'buk', [('sla-pro:*bukъ', 'beech')]),
             ('cs', 'buk', [('sla-pro:*bukъ', 'echo')])])
assert voci(imp, 'dorga') == ['*dorga', '*dorga@road'] and sotto(imp, 'sla-pro:*dorga') == ['droga', 'dráha', 'дорога'], voci(imp, 'dorga')
assert voci(imp, 'bukъ') == ['*bukъ', '*bukъ@beech', '*bukъ@echo'] and imp.stat['identificativi_dell_unica_etimologia'] == 2, imp.stat
# o se la voce senza identificativo è la prima etimologia, letta con la sua glossa, e l'identificativo è suo: *wihtiz@thing è *wihtiz
# «essence, being», e *wihtiz@weight è l'altra (nel terzo giro del 24 dicembre 2026 57 parole restavano senza *wékʷtis). Non *fukkōną@blow:
# la pagina non dà un etimo alla prima etimologia, e la voce senza identificativo può essere dell'altra («to strike»)
imp = prova([('ang', 'wiht', [('gem-pro:*wihtiz', 'thing')]), ('got', 'waihts', [('gem-pro:*wihtiz', None)]), ('ang', 'gewiht', [('gem-pro:*wihtiz', 'weight')]),
             ('no', 'fukka', [('gem-pro:*fukkōną', 'blow')]), ('sv', 'fokka', [('gem-pro:*fukkōną', None)]), ('dum', 'focken', [('gem-pro:*fukkōną', 'strike')])])
assert voci(imp, 'wihtiz') == ['*wihtiz', '*wihtiz@weight'] and sotto(imp, 'gem-pro:*wihtiz') == ['waihts', 'wiht'], voci(imp, 'wihtiz')
assert sotto(imp, 'ine-pro:*wékʷtis') == ['wihtiz'] and imp.stat['identificativi_della_prima_etimologia'] == 1, imp.stat
assert voci(imp, 'fukkōną') == ['*fukkōną', '*fukkōną@blow', '*fukkōną@strike'], voci(imp, 'fukkōną')
# di più forme ricostruite nello stesso modello vale quella che ha una pagina, ma due parole unite da «and» o da «+» non sono due
# forme della stessa, e a una radice la pagina non basta: deve essere quella che la voce dichiara («*pug-, *pewǵ-», *fukkōną, 110
# parole) o avere il senso della citazione, nella glossa o nel campo (*þurpą «dwelling»: *treb- «beam»; *walkaną «to turn» non è *welg-)
forma = lambda t, g=None: imp.una_ricostruita('ine-pro', t, g)
assert forma('*ḱwḗn, *ḱwṓ') == '*ḱwṓ' and forma('*ḱwḗn, *ḱwns') == '*ḱwḗn' and forma('*ḱwḗn ~ *ḱwṓ') == '*ḱwṓ' and forma('*ḱwḗn') == '*ḱwḗn'
assert forma('*ḱwḗn and *ḱwṓ') == '*ḱwḗn' and forma('*ḱwḗn + *ḱwṓ') == '*ḱwḗn' and forma('*ḱwḗn  *ḱwṓ') == '*ḱwṓ', forma('*ḱwḗn  *ḱwṓ')
imp.campi_letti = {'enwikt:ine-pro:*treb-': parole('dwelling, build, beam')}
assert forma('*trb-, *treb-', 'dwelling, settlement') == '*treb-' and forma('*welk-, *welg-', 'to turn') == '*welk-' == forma('*welk-, *welg-')
assert forma('*welk-, *welg-', 'wet') == '*welg-' and forma('*pug-, *pewǵ-', 'to blow') == '*pug-', forma('*welk-, *welg-', 'wet')
for radice, etimo in ((['*pug-', '*pewǵ-'], '*pewǵ-'), ([], '*pug-')):
    imp = prova([])
    imp.voce({'w': 'fukkaną', 'p': 'verb', 't': 'From *pug-, *pewǵ-.', 'g': ['to blow'], 'tpl': [
        *([{'n': 'root', 'a': {'1': 'gem-pro', '2': 'ine-pro', '3': radice[0], '4': radice[1]}, 'e': ''}] if radice else []),
        {'n': 'inh', 'a': {'1': 'gem-pro', '2': 'ine-pro', '3': '*pug-, *pewǵ-'}, 'e': '*pug-, *pewǵ-'}]}, lingua_voce='gem-pro', parola='*fukkaną')
    assert sotto(imp, f'ine-pro:{etimo}') == ['fukkaną'], (radice, imp.relazioni)
# le radici omografe restano distinte, e così una radice con un identificativo solo
imp = prova([('grc', 'κείρω', [('ine-pro:*(s)ker-', 'cut')]), ('la', 'curvus', [('ine-pro:*(s)ker-', 'turn')]), ('la', 'caro', [('ine-pro:*(s)ker-', None)]),
             ('grc', 'φημί', [('ine-pro:*bʰeh₂-', 'speak')]), ('la', 'for', [('ine-pro:*bʰeh₂-', None)])])
assert voci(imp, '(s)ker-') == ['*(s)ker-', '*(s)ker-@cut', '*(s)ker-@turn'] and voci(imp, 'bʰeh₂-') == ['*bʰeh₂-', '*bʰeh₂-@speak'], imp.lessemi.keys()
# un identificativo che la pagina dà a un'altra etimologia è un omografo, con la sua sezione: *bukъ «echo», *bukъ@beech dal
# germanico (prima, unica variante di una pagina letta, *buk* «faggio» finiva sotto l'eco)
imp = prova([('pl', 'buk', [('sla-pro:*bukъ', 'beech')]), ('ru', 'бук', [('sla-pro:*bukъ', None)]), ('ru', 'бог', [('sla-pro:*bogъ', 'god')]),
             ('sh', 'bog', [('sla-pro:*bogъ', None)]), ('ru', 'лепый', [('sla-pro:*lěpъ', 'beautiful')]), ('cs', 'lepý', [('sla-pro:*lěpъ#Etymology 2', None)])])
assert voci(imp, 'bukъ') == ['*bukъ', '*bukъ@beech'] and sotto(imp, 'sla-pro:*bukъ@beech') == ['buk'], voci(imp, 'bukъ')
assert sotto(imp, 'gem-pro:*bōks') == ['bukъ'] and [r['esito'] for r in imp.relazioni if r['etimo'] == 'enwikt:gem-pro:*bōks'] == ['enwikt:sla-pro:*bukъ@beech']
assert (glossa(imp, 'sla-pro:*bukъ'), glossa(imp, 'sla-pro:*bukъ@beech')) == ('echo, noise of splashing water', 'beech')
assert voci(imp, 'bogъ') == ['*bogъ', '*bogъ@god'] and imp.stat['identificativi_di_un_altra_etimologia'] == 3, imp.stat
# e se la voce di quell'etimologia c'è, è lei (*lěpъ:2)
assert voci(imp, 'lěpъ') == ['*lěpъ:2'] and sotto(imp, 'sla-pro:*lěpъ:2') == ['lepý', 'лепый'], voci(imp, 'lěpъ')
# chi cita la parola senza dire quale dice il senso: se è quello dell'altra etimologia, numerata o con l'identificativo, l'arco va a
# lei (лѣпъ da *lěpъ «beautiful»), se è della prima resta (lep «glue»; диво «astonishment», non *divъ@unusual «astonishing»); di due
# sensi conta quello della parola che cita (*wistiz «food; stay»: vist «a stay» e wist «food»). E la prima ha la sua glossa
import wiktionary
prima, wiktionary.OMOGRAFE_PER_GLOSSA = wiktionary.OMOGRAFE_PER_GLOSSA, (0, 0.0)
L, V, W = 'sla-pro:*lěpъ', 'sla-pro:*divъ', 'gem-pro:*wistiz'
imp = prova([('ru', 'лепый', [(L, 'beautiful')]), ('cs', 'lepý', [(L + '#Etymology 2', None)]), ('cu', 'лѣпъ', [(L, None, 'beautiful')]),
             ('pl', 'lep', [(L, None, 'glue')]), ('uk', 'дивний', [(V, 'unusual', 'astonishing')]), ('ru', 'диво', [(V, None, 'astonishment')]),
             ('ang', 'weson', [(W, 'being', 'being, stay')]), ('non', 'vist', [(W, None, 'food; stay')], 'a stay'), ('ang', 'wist', [(W, None, 'food; stay')], 'food')])
imp.precisa_omografe()
assert sotto(imp, L) == ['lep'] and sotto(imp, L + ':2') == ['lepý', 'лепый', 'лѣпъ'], (sotto(imp, L), sotto(imp, L + ':2'))
assert sotto(imp, V) == ['диво'] and sotto(imp, V + '@unusual') == ['дивний'], (sotto(imp, V), sotto(imp, V + '@unusual'))
assert sotto(imp, W) == ['wist'] and sotto(imp, W + '@being') == ['vist', 'weson'], (sotto(imp, W), sotto(imp, W + '@being'))
wiktionary.OMOGRAFE_PER_GLOSSA = prima
imp.scrivi(f'{d}/tsv0')
glosse_scritte = {r.split('\t')[0]: r.rstrip('\n').split('\t')[7] for r in open(f'{d}/tsv0/lessemi.tsv', encoding='utf-8')}
assert glosse_scritte[f'enwikt:{L}'] == 'glue' and glosse_scritte[f'enwikt:{L}:2'] == 'beautiful', glosse_scritte
# il trattino che non va a capo e il segno meno sono lo stesso trattino; una parola indoeuropea senza una pagina non viene da un'altra
# famiglia, per una pagina che la confronta (*mēǵeyos)
imp = prova([('grc', 'φημί', [('ine-pro:*bʰeh₂-', None)]), ('la', 'for', [('ine-pro:*bʰeh₂\u2011', None)]), ('la', 'fama', [('ine-pro:*bʰeh₂\u2212', None)]),
             ('sa', 'मेष', [('ine-pro:*mēǵeyos', None), ('cau-cir-pro:*maqa', None)])])
assert sotto(imp, 'ine-pro:*bʰeh₂-') == ['fama', 'for', 'φημί'] and voci(imp, 'bʰeh₂-') == ['*bʰeh₂-'], imp.lessemi.keys()
assert sotto(imp, 'ine-pro:*mēǵeyos') == ['मेष'] and not sotto(imp, 'cau-cir-pro:*maqa') and imp.stat['intermedi_pie_da_un_altra_famiglia'] == 1, imp.stat
# citata solo con l'identificativo, la parola non fa entrare l'altra etimologia della pagina; e la voce resta una
imp = prova([('pl', 'buk', [('sla-pro:*bukъ', 'beech')]), ('grc', 'τέσσαρες', [(Q, 'four')])])
assert voci(imp, 'bukъ') == ['*bukъ@beech'] and voci(imp, 'kʷetwóres') == ['*kʷetwóres@four'] and not imp.stat['identificativi_uniti'], imp.lessemi.keys()
# senza una pagina: la stessa parola, a meno che gli etimi delle due voci non siano in conflitto
D, H = 'iir-pro:*dáća', 'iir-pro:*Hištás'
cit = [('sa', 'दश', [(D, None), ('ine-pro:*déḱm̥', None)]), ('ae', '𐬛𐬀𐬯𐬀', [(D, 'ten')]),
       ('sa', 'इष्ट', [(H, None), ('ine-pro:*h₁iǵ-tó-s', None)]), ('ae', '𐬌𐬱𐬙𐬀', [(H, 'desired'), ('ine-pro:*h₂is-tós', None)])]
imp = prova(cit)
assert voci(imp, 'dáća') == ['*dáća'] and voci(imp, 'Hištás') == ['*Hištás', '*Hištás@desired'], imp.lessemi.keys()
assert (imp.stat['identificativi_senza_pagina'], imp.stat['identificativi_senza_pagina_etimi_diversi']) == (1, 1), imp.stat
assert sorted(r['esito'].split(':')[1] for r in imp.relazioni if r['etimo'] == f'enwikt:{D}') == ['ae', 'sa'] and sotto(imp, 'ine-pro:*déḱm̥') == ['dáća']
E = lambda a, b: etimi_simili(f'enwikt:ine-pro:{a}', f'enwikt:ine-pro:{b}')
assert E('*bʰer-', '*bʰéreti') and E('*ḱwṓ', '*ḱwon-') and not E('*h₁iǵ-tó-s', '*h₂is-tós') and not E('*pel-', '*men-')
# la glossa: resta quella da cui è nato il testo di una definizione, o una pubblicata, se ha una linea di senso con la pagina
K = f'enwikt:{Q}'
due = [('sa', 'चतुर्', [(Q, None)]), ('grc', 'τέσσαρες', [(Q, 'four')])]
assert glossa(prova(due, {K: 'fourfold'}), Q) == 'fourfold' and glossa(prova(due, {K + '@four': 'four'}), Q) == 'four'
assert glossa(prova(due, {K: 'sheepskin', K + '@four': 'four'}), Q) == 'four', 'una glossa senza linea di senso con la pagina non resta'
assert glossa(prova(due, {}, {K: ('quaternion', True)}), Q) == 'quaternion' and glossa(prova(due, {}, {K: ('quaternion', False)}), Q) == 'four'
assert glossa(prova(due, {K: 'fourfold'}, {K + '@four': ('tetrad', False)}), Q) == 'tetrad', 'prima ciò da cui è nata una definizione'
# una riga del registro senza testo, che traduce soltanto una glossa, non porta una glossa che la pagina non ha (*Hsáns «real, true»
# aveva «best», dalla citazione di un derivato; *moysós «ram» «sheepskin»): né in una voce unita né in un'altra
assert glossa(prova(due, {}, {K: ('fourfold', False)}), Q) == 'four' and glossa(prova(due, {}, {K: ('fourfold', True)}), Q) == 'fourfold'
for nata, attesa in ((('best', False), 'essence, being'), (('being', False), 'being'), (('best', True), 'best')):
    imp = prova([('got', 'waihts', [('gem-pro:*wihtiz', None, nata[0])])], {}, {'enwikt:gem-pro:*wihtiz': nata})
    assert glossa(imp, 'gem-pro:*wihtiz') == attesa, (nata, attesa)
# l'albero dei discendenti di una parola unita conta di nuovo: 𐌐𐌄𐌕𐌉𐌓 non ha un'etimologia, e la pagina di *kʷetwóres lo dichiara
import wiktionary
imp = prova(due)
osco = imp.lessema('osc', '𐌐𐌄𐌕𐌉𐌓')
with open(f'{d}/disc.tsv', 'w', encoding='utf-8') as f:
    f.write('kʷetwóres\t1\t1\t1\tosc\t𐌐𐌄𐌕𐌉𐌓\t\n')
prima, wiktionary.DISCENDENTI_DICHIARATI = wiktionary.DISCENDENTI_DICHIARATI, (0, 0.0)
imp.collega_discendenti([('ine-pro', f'{d}/disc.tsv')])
wiktionary.DISCENDENTI_DICHIARATI = prima
assert [r['etimo'] for r in imp.relazioni if r['esito'] == osco] == [K], imp.stat
# le altre forme che la pagina di un suffisso elenca (*-ę e *-y, le desinenze di un caso) non sono i suoi figli, i discendenti sì
imp = Importatore()
y, e_, oy = imp.lessema('sla-pro', '*-y'), imp.lessema('sla-pro', '*-ę'), imp.lessema('ru', '-ы')
with open(f'{d}/disc_aff.tsv', 'w', encoding='utf-8') as f:
    f.write('-y\t1\t1\t1\tsla-pro\t*-ę\t\n-y\t1\t1\t1\tru\t-ы\t\n')
wiktionary.DISCENDENTI_DICHIARATI = (0, 0.0)
imp.collega_discendenti([('sla-pro', f'{d}/disc_aff.tsv')])
wiktionary.DISCENDENTI_DICHIARATI = prima
assert [(r['etimo'], r['esito']) for r in imp.relazioni] == [(y, oy)] and imp.stat['discendenti_affissi_della_stessa_lingua'] == 1, imp.relazioni
# i registri passano alla voce rimasta, una riga per voce: la definizione nata dalla glossa che la voce ha ora, il campo pieno;
# e la misura confronta le decisioni con le coppie lette a mano
imp = prova(due + [('pl', 'buk', [('sla-pro:*bukъ', 'beech')]), ('ru', 'бук', [('sla-pro:*bukъ', None)])])
imp.scrivi(f'{d}/tsv')
assert open(f'{d}/tsv/identificativi.tsv', encoding='utf-8').read() == (
    f'{K}@four\t{K}\tdichiarato_dalla_pagina\n' 'enwikt:sla-pro:*bukъ@beech\t\tdi_un_altra_etimologia\n')
registri = {'definizioni': [[K, 'fourfold', 'quadruplo', '', 'x'], [K + '@four', 'four', 'quattro', '', 'x'], ['enwikt:sla-pro:*bukъ@beech', 'beech', 'faggio', '', 'x']],
            'glosse_tradotte': [[K + '@four', 'four', 'quattro']], 'aree_radici': [],
            'campi_radici': [[K, 'x', '', '', 'x'], [K + '@four', 'four', 'four, number', 'quattro', 'x']]}
import os
os.mkdir(f'{d}/dati')
def leggi(nome):
    with gzip.open(f'{d}/dati/{nome}.tsv.gz', 'rt', encoding='utf-8') as f:
        return [r.rstrip('\n').split('\t') for r in f]
for nome, righe_r in registri.items():
    with gzip.open(f'{d}/dati/{nome}.tsv.gz', 'wt', encoding='utf-8') as f:
        f.writelines('\t'.join(r) + '\n' for r in righe_r)
for _ in range(2):          # ripeterlo non cambia niente
    subprocess.run([sys.executable, 'rimappa_registri.py', f'{d}/tsv/identificativi.tsv', f'{d}/tsv/lessemi.tsv', f'{d}/dati'], check=True, capture_output=True)
    assert leggi('definizioni') == [[K, 'four', 'quattro', '', 'x'], registri['definizioni'][2]], leggi('definizioni')
    assert leggi('glosse_tradotte') == [[K, 'four', 'quattro']] and leggi('campi_radici') == [[K, 'four', 'four, number', 'quattro', 'x']]
# una definizione che vale per ogni glossa non cede il posto a una sola traduzione della glossa di ora (*snusós, *snusós@daughter-in-law)
from rimappa_registri import scegli
generica, breve = [K, '', 'quattro', 'Il numerale «quattro».', 'x'], [K + '@four', 'four', 'quattro', '', 'y']
assert scegli([generica, breve], 'four') == (generica, True) and scegli([breve, generica[:3] + ['', 'x']], 'four') == (breve, True)
assert scegli([[K, 'fourfold', 'quadruplo', 'Quadruplo.', 'x'], breve], 'four') == (breve, True), 'una definizione nata da un\'altra glossa no'
with open(f'{d}/letti.tsv', 'w', encoding='utf-8') as f:
    f.write(f'{K}@four\tomografo\t\t\n')
esito = subprocess.run([sys.executable, 'controlla_identificativi.py', f'{d}/tsv/identificativi.tsv', f'{d}/letti.tsv'], check=True, capture_output=True, text=True).stdout
assert '1 uniti, 1 distinti' in esito and 'contro il giudizio 1, coppie da leggere 1' in esito, esito
# una parola con più identificativi resta in due voci per scelta: non è una decisione contro il giudizio
with open(f'{d}/tsv/identificativi.tsv', 'w', encoding='utf-8') as f:
    f.write('enwikt:gem-pro:*wistiz@being\t\\N\tuno_di_piu\n')
with open(f'{d}/letti.tsv', 'w', encoding='utf-8') as f:
    f.write('enwikt:gem-pro:*wistiz@being\tstessa\t\t\n')
esito = subprocess.run([sys.executable, 'controlla_identificativi.py', f'{d}/tsv/identificativi.tsv', f'{d}/letti.tsv'], check=True, capture_output=True, text=True).stdout
assert 'contro il giudizio 0, coppie da leggere 0' in esito and 'più di uno: 1' in esito, esito
PY
rm -rf "$PROVA"
# di quale omografo è una forma citata, e di quale verbo è un participio: lo dicono le tavole dei verbi, la testata, la pagina stessa,
# il senso o il testo di chi cita. Prima exculptus andava al primo exculpō («to free from blame»), lendis a lēns «lentil», ἀνιόν ad
# ἀνέρχομαι, minst «least» a weinig, e chi citava блаженъ o point «past participle of …» al verbo invece che alla stessa parola
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from wiktionary import Importatore, altro_tema
tmp = tempfile.mkdtemp()
def pagina(lingua, parola, pos, sensi, testo='', modelli=(), n=None, forme=(), di=None, variante=None):
    """Una riga di Kaikki: modelli è un elenco di (nome, argomenti dal secondo, espansione), forme di (forma, segni), di e variante
    (lemma, segni) il verbo o il nome di cui la pagina è una forma, e il lemma di cui è una grafia."""
    senso = {'glosses': [sensi]}
    if di:
        senso.update(form_of=[{'word': di[0]}], tags=['form-of', *di[1].split()])
    if variante:
        senso.update(alt_of=[{'word': variante}], tags=['alt-of', 'alternative'])
    v = {'word': parola, 'lang_code': lingua, 'pos': pos, 'senses': [senso], 'forms': [{'form': f, 'tags': s.split()} for f, s in forme]}
    if n:
        v['etymology_number'] = n
    if testo:
        v['etymology_text'] = testo
        v['etymology_templates'] = [{'name': m, 'args': {'1': lingua, **{str(i): x for i, x in enumerate(a, 2)}}, 'expansion': e} for m, a, e in modelli]
    return v
PP = 'participle passive perfect'
PAGINE = [
    pagina('la', 'exculpo', 'verb', 'to free from blame', 'From ex- + culpa.', [('af', ('ex-', 'culpa'), 'ex- + culpa')], n=1,
           forme=[('exculpātus', PP), ('exculpātum', 'accusative supine')]),
    pagina('la', 'exculpo', 'verb', 'to chisel out, to carve', 'From ex- + sculpō.', [('af', ('ex-', 'sculpō'), 'ex- + sculpō')], n=2,
           forme=[('exculptus', PP), ('exculptum', 'accusative supine')]),
    pagina('la', 'exculptus', 'verb', 'chiseled out', di=('exculpō', PP)),
    pagina('la', 'volo', 'verb', 'to want', 'From *welh₁-.', [('der', ('ine-pro', '*welh₁-'), '*welh₁-')], n=1, forme=[('volēns', 'active participle present')]),
    pagina('la', 'volo', 'verb', 'to fly', 'From *gʷelH-.', [('der', ('ine-pro', '*gʷelH-'), '*gʷelH-')], n=2, forme=[('volāns', 'active participle present')]),
    pagina('la', 'volans', 'adj', 'flying', 'Present active participle of volō.'),
    pagina('la', 'assimulo', 'verb', 'to feign', 'From ad- + simulō.', [('af', ('ad-', 'simulō'), 'ad- + simulō')]),
    pagina('la', 'assimulatus', 'adj', 'feigned', 'Perfect passive participle of assimulō.'),
    pagina('la', 'adsimulatus', 'adj', 'alternative form of assimulātus', 'Perfect passive participle of adsimulō.', variante='assimulātus'),
    pagina('la', 'mille', 'num', 'thousand', 'From Proto-Italic *smīɣeslī.', [('inh', ('itc-pro', '*smīɣeslī'), 'Proto-Italic *smīɣeslī')], n=1),
    pagina('la', 'mille', 'noun', 'a mile, particularly a Roman mile of 8 stades', 'From mīlle passūs.', [('af', ('passūs',), 'passūs')], n=2),
    pagina('la', 'milia', 'num', 'nominative plural of mīlle', di=('mīlle', 'nominative plural')),
    pagina('la', 'lens', 'noun', 'lentil', 'From *lent-.', [('der', ('ine-pro', '*lent-'), '*lent-')], n=1, forme=[('lēns', 'canonical'), ('lentis', 'genitive singular')]),
    pagina('la', 'lens', 'noun', 'nit', 'From *ḱnid-.', [('der', ('ine-pro', '*ḱnid-'), '*ḱnid-')], n=2, forme=[('lēns', 'canonical'), ('lendis', 'genitive singular')]),
    pagina('la', 'lendis', 'noun', 'genitive singular of lēns', di=('lēns', 'genitive singular')),
    pagina('la', 'comprimo', 'verb', 'to press together', 'From com- + premō.', [('af', ('com-', 'premō'), 'com- + premō')]),
    pagina('la', 'compressus', 'verb', 'compressed', di=('comprimō', PP), n=1),
    pagina('la', 'compressus', 'adj', 'compressed', 'Perfect passive participle of comprimō.', n=1),
    pagina('la', 'compressus', 'noun', 'a pressing, an embrace', 'From comprimō + -tus.', [('af', ('comprimō', '-tus'), 'comprimō + -tus')], n=2),
    pagina('la', 'inseco', 'verb', 'to cut up', 'From in- + secō.', [('af', ('in-', 'secō'), 'in- + secō')]),
    pagina('la', 'insectus', 'verb', 'cut up', di=('īnsecō', PP), n=1),
    pagina('la', 'insectus', 'adj', 'uncut, whole', 'From in- + sectus.', [('af', ('in-', 'sectus'), 'in- + sectus')], n=2),
    pagina('la', 'lego', 'verb', 'to read', 'From *leǵ-.', [('der', ('ine-pro', '*leǵ-'), '*leǵ-')]),
    pagina('la', 'lectus', 'verb', 'read', di=('legō', PP), n=1),
    pagina('la', 'lectus', 'noun', 'bed', 'From *legʰ-.', [('der', ('ine-pro', '*legʰ-'), '*legʰ-')], n=2),
    pagina('cu', 'блажити', 'verb', 'to bless', 'From *bolžiti.', [('inh', ('sla-pro', '*bolžiti'), '*bolžiti')]),
    pagina('cu', 'блаженъ', 'verb', 'passive participle of блажити', di=('блажити', 'participle passive')),
    pagina('cu', 'блаженъ', 'adj', 'blissful, happy, blessed', 'From благъ + -ьнъ.', [('af', ('благъ', '-ьнъ'), 'благъ + -ьнъ')]),
    pagina('fr', 'poindre', 'verb', 'to sting', 'From Latin pungere.', [('inh', ('la', 'pungere'), 'Latin pungere')]),
    pagina('fr', 'point', 'verb', 'past participle of poindre', di=('poindre', 'participle past')),
    pagina('fr', 'point', 'noun', 'point', 'From Latin punctum.', [('inh', ('la', 'pūnctum'), 'Latin pūnctum')]),
    pagina('grc', 'ἀνέρχομαι', 'verb', 'to go up', 'From ἀνᾰ- + ἔρχομαι.', [('af', ('ἀνᾰ-', 'ἔρχομαι'), 'ἀνᾰ- + ἔρχομαι')]),
    pagina('grc', 'ἀνιόν', 'verb', 'neuter nominative present participle of ἀνέρχομαι', di=('ἀνέρχομαι', 'neuter participle present')),
    pagina('nl', 'weinig', 'adj', 'little, few', 'From Old Dutch *wēnag.', [('inh', ('odt', '*wēnag'), 'Old Dutch *wēnag')]),
    pagina('nl', 'minst', 'adj', 'superlative degree of weinig', di=('weinig', 'superlative')),
    pagina('nl', 'snel', 'adj', 'fast', 'From Old Dutch snel.', [('inh', ('odt', 'snel'), 'Old Dutch snel')]),
    pagina('nl', 'snelst', 'adj', 'superlative degree of snel', di=('snel', 'superlative')),
    pagina('nl', 'uitbouwen', 'noun', 'plural of uitbouw', di=('uitbouw', 'plural')),
    pagina('en', 'tender', 'adj', 'sensitive', 'From Latin tener.', [('der', ('la', 'tener'), 'Latin tener')], n=1),
    pagina('en', 'tender', 'verb', 'to offer', 'From Latin tendere.', [('der', ('la', 'tendere'), 'Latin tendere')], n=2),
    pagina('en', 'tenderest', 'adj', 'superlative form of tender', di=('tender', 'superlative'))]
imp = Importatore()
for lingua in ('la', 'cu', 'fr', 'grc', 'nl', 'en'):
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/{lingua}.lemmi', f'{tmp}/{lingua}.glosse'], check=True, stderr=subprocess.DEVNULL,
                   input=''.join(json.dumps(v, ensure_ascii=False) + '\n' for v in PAGINE if v['lang_code'] == lingua).encode(),
                   env={**os.environ, 'LINGUA': lingua, 'FORME': f'{tmp}/{lingua}.forme'})
    imp.carica_chiusura(lingua, f'{tmp}/{lingua}.lemmi', f'{tmp}/{lingua}.forme', f'{tmp}/{lingua}.glosse')
for lingua, parola, pos, senso, testo, nome, args, e in [
        ('en', 'exsculpt', 'verb', 'to cut out', 'From Latin exculptus.', 'der', ('la', 'exculptus'), 'Latin exculptus'),
        ('en', 'volant', 'adj', 'flying', 'From Latin volāns.', 'der', ('la', 'volāns'), 'Latin volāns'),
        ('pt', 'assemelhado', 'adj', 'similar', 'From Latin adsimulātus.', 'der', ('la', 'adsimulātus'), 'Latin adsimulātus'),
        ('it', 'miglia', 'noun', 'miles', 'From Latin mīlia (“miles”).', 'inh', ('la', 'mīlia', '', 'miles'), 'Latin mīlia (“miles”)'),
        ('it', 'lendine', 'noun', 'nit', 'From Latin lendis.', 'inh', ('la', 'lendis'), 'Latin lendis'),
        ('it', 'compressare', 'verb', 'to press', 'From Latin compressus, the past participle of comprimō.', 'der', ('la', 'compressus'), 'Latin compressus'),
        ('en', 'insect', 'noun', 'insect', 'From Latin īnsectus, perfect passive participle of īnsecō.', 'der', ('la', 'īnsectus'), 'Latin īnsectus'),
        ('it', 'insetto', 'noun', 'insect', 'From Latin insectus (“notched”).', 'der', ('la', 'insectus', '', 'notched'), 'Latin insectus (“notched”)'),
        ('es', 'leído', 'adj', 'read', 'From Latin lēctus, past participle of legō.', 'inh', ('la', 'lēctus'), 'Latin lēctus'),
        ('it', 'letto', 'noun', 'bed', 'From Latin lectus (“bed”).', 'inh', ('la', 'lectus', '', 'bed'), 'Latin lectus (“bed”)'),
        ('ru', 'блаженный', 'adj', 'blissful', 'Borrowed from Old Church Slavonic блаженъ, passive participle of блажити.', 'bor', ('cu', 'блаженъ'), 'Old Church Slavonic блаженъ'),
        ('fr', 'pointer', 'verb', 'to point to', 'From point + -er, from the past participle of poindre.', 'af', ('point', '-er'), 'point + -er'),
        ('en', 'anion', 'noun', 'ion', 'From Ancient Greek ἀνιόν (anión), neuter present participle of ἄνειμι (áneimi, “go up”).', 'lbor', ('grc', 'ἀνιόν'), 'Ancient Greek ἀνιόν (anión)'),
        ('da', 'minst', 'adj', 'least', 'From Dutch minst.', 'bor', ('nl', 'minst'), 'Dutch minst'),
        ('da', 'snelst', 'adj', 'fastest', 'From Dutch snelst.', 'bor', ('nl', 'snelst'), 'Dutch snelst'),
        ('da', 'tenderest', 'adj', 'most sensitive', 'From English tenderest.', 'bor', ('en', 'tenderest'), 'English tenderest')]:
    imp.voce({'w': parola, 'l': lingua, 'p': pos, 't': testo, 'g': [senso], 'se': {'s': [[senso, '']], 'p': pos},
              'tpl': [{'n': nome, 'a': {'1': lingua, **{str(i): x for i, x in enumerate(args, 2)}}, 'e': e}]}, lingua_voce=lingua, parola=parola)
imp.voce({'w': 'uitbouw', 'l': 'nl', 'p': 'noun', 't': 'Deverbal from uitbouwen or from uit + bouw.', 'g': ['annex'], 'tpl': [
    {'n': 'der', 'a': {'1': 'nl', '2': 'nl', '3': 'uitbouwen', 'prima': '1'}, 'e': 'uitbouwen'},
    {'n': 'af', 'a': {'1': 'nl', '2': 'uit', '3': 'bouw', 'altra': '1'}, 'e': 'uit + bouw'}]}, lingua_voce='nl', parola='uitbouw')
imp.collega_participi(); imp.chiudi(3); imp.collega_participi(); imp.lega_participi_muti()
for passo in ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'togli_cicli'):
    getattr(imp, passo)()
def etimi(k):
    return [(r['etimo'][7:], r['tipo'], r['forma']) for r in imp.relazioni if r['esito'] == 'enwikt:' + k and r['ipotesi'] == f'enwikt:{k}#wikt']
scelta = lambda k, e: imp.scelta_omografo.get(('enwikt:' + k, 'enwikt:' + e))
# le tavole dei verbi (exculptus) e la testata (lendis); una forma flessa è del suo lemma, qualunque sia il senso con cui la citano
assert etimi('la:exculptus') == [('la:exculpo:2', 'derivazione', None)] and etimi('la:lendis') == [('la:lens:2', 'generico', None)], (etimi('la:exculptus'), etimi('la:lendis'))
assert etimi('la:volans') == [('la:volo:2', 'generico', None)], etimi('la:volans')          # «Present active participle of volō», nel testo
assert etimi('la:milia') == [('la:mille', 'generico', None)] and scelta('la:milia', 'la:mille') == 'flessione', (etimi('la:milia'), imp.scelta_omografo)
# il verbo nominato non ha una pagina con un'etimologia: vale il participio di cui la pagina è la variante
assert etimi('la:adsimulatus') == [('la:assimulatus', 'variante', None)], etimi('la:adsimulatus')
# la sezione che si dichiara il participio lo resta, senza che i sensi la spostino sul nome («a pressing»)
assert etimi('it:compressare') == [('la:compressus', 'generico', None)] and scelta('it:compressare', 'la:compressus') == 'participio', imp.scelta_omografo
# il participio che la pagina non ha come lemma: la citazione va al verbo, e la sua voce viene dal verbo se la citano con un senso
# suo (insetto «notched»), non con quello del lemma (letto «bed»)
assert etimi('en:insect') == [('la:inseco', 'generico', 'īnsectus')] and etimi('la:insectus') == [('la:inseco', 'derivazione', None)], (etimi('en:insect'), etimi('la:insectus'))
assert etimi('es:leído') == [('la:lego', 'eredita', 'lēctus')] and etimi('it:letto') == [('la:lectus', 'eredita', None)] and not etimi('la:lectus'), etimi('la:lectus')
# il participio che è la stessa parola del lemma: lo dicono i sensi, tra due parole della stessa parte del discorso o nella base di un derivato
assert etimi('ru:блаженный') == [('cu:блаженъ', 'prestito', None)] and etimi('cu:блаженъ')[0][0] == 'cu:благъ', etimi('ru:блаженный')
assert etimi('fr:pointer') == [('fr:point', 'derivazione', None)] and imp.stat['participi_stessa_parola_del_lemma'] == 2, (etimi('fr:pointer'), imp.stat)
# chi cita ἀνιόν dice che è di ἄνειμι, da εἶμι, non di ἀνέρχομαι; e un superlativo di un altro tema non viene dal suo positivo
assert etimi('en:anion')[0][0] == 'grc:ἀνιόν' and not etimi('grc:ἀνιόν'), etimi('grc:ἀνιόν')
assert not etimi('nl:minst') and etimi('nl:snelst') == [('nl:snel', 'derivazione', None)], (etimi('nl:minst'), etimi('nl:snelst'))
assert altro_tema('besser', 'gut') and altro_tema('najlepszy', 'dobry') and altro_tema('ellri', 'gamall')
assert not any(altro_tema(*x) for x in (('najświętszy', 'święty'), ('fortissimus', 'fortis'), ('yngre', 'ung'), ('वरिष्ठ', 'उरु')))
# una forma da cui la pagina del suo lemma dice che lui deriva non si lega anche al contrario: uitbouwen, plurale di uitbouw
assert etimi('nl:uitbouw') == [('nl:uitbouwen', 'generico', None)] and not etimi('nl:uitbouwen'), (etimi('nl:uitbouw'), etimi('nl:uitbouwen'))
assert imp.stat['forme_di_un_loro_derivato'] >= 1 and not imp.stat['archi_tolti_per_cicli'], imp.stat
# il positivo di un superlativo è l'aggettivo, anche se la pagina ha un verbo omografo (tender «to offer»)
assert etimi('en:tenderest') == [('en:tender', 'derivazione', None)], etimi('en:tenderest')
# di più forme attestate nello stesso modello vale la prima, anche se è un'altra ad avere una pagina («bøna, bøn»: bøn è «preghiera»);
# tra due che differiscono per la maiuscola, il nome comune
assert imp.una_forma('la', 'lendina, lens') == 'lendina' and imp.una_forma('la', 'Lens, lens') == 'lens', imp.una_forma('la', 'Lens, lens')
print('forme e participi:', imp.stat['omografi_dalla_flessione'] + imp.stat['omografi_dalla_flessione_cambiati'], 'omografi dalla flessione,',
      imp.stat['participi_alla_variante'], 'alla variante,', imp.stat['gradi_di_un_altro_tema'], 'superlativo di un altro tema')
PY
# la prima ipotesi scritta con un collegamento, che Kaikki non tiene tra i modelli ma tra i collegamenti dell'etimologia
# (esempio/collegamenti.jsonl, righe minime di Kaikki): κίδναμαι è una variante di σκεδάννυμι, e *ḱís la seconda ipotesi;
# prima restava solo la seconda, accolta. Mai «Related to» (bagliore, sqaroj) né un'altra etimologia della stessa pagina
# (celibate, l'aggettivo, «from the noun»)
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from wiktionary import Importatore
tmp, esiti = tempfile.mkdtemp(), {}
for riga in open('esempio/collegamenti.jsonl', encoding='utf-8'):
    lingua, parola = json.loads(riga)['lang_code'], json.loads(riga)['word']
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], input=riga.encode(),
                   stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
    imp = Importatore()
    for x in open(f'{tmp}/out.jsonl', encoding='utf-8'):
        imp.voce(json.loads(x), lingua_voce=lingua, parola=parola)
    imp.accogli_principali()
    imp.promuovi_alternative()
    esiti[parola] = {(h['stato'], h['confidenza']): [(imp.lessemi[r['etimo']]['lemma'], r['tipo']) for r in imp.relazioni
                                                    if r['ipotesi'] == h['chiave']] for h in imp.ipotesi.values()}
A, B = ('accolta', 2), ('alternativa', 2)
assert esiti['κίδναμαι'] == {A: [('σκεδάννυμι', 'variante')], B: [('ḱís', 'eredita')]}, esiti['κίδναμαι']
assert esiti['colmare'] == {A: [('colmo', 'generico')], B: [('cumulo', 'generico')]}, esiti['colmare']
assert esiti['malvar'][A] == [('mal', 'generico')] and esiti['malvar'][B] == [('balwōną', 'generico')], esiti['malvar']
assert [x for (s, _), a in esiti['shtërras'].items() for x in a if s == 'accolta'] == [('shtëroj', 'variante')], esiti['shtërras']
# in un'altra frase la seconda ipotesi non toglie certezza alla prima (cornupetus); un «or» nella stessa frase sì, anche se il modello
# viene dopo («From stationary or static by analogy with rotor; alternatively from a hypothetical Latin stātor»)
for parola, certezza, prima, seconda in [('cornupetus', 3, 'cornupeta', 'cornu'), ('stator', 2, 'stationary', 'stator')]:
    assert esiti[parola][('accolta', certezza)][0][0] == prima and esiti[parola][B][0][0] == seconda, esiti[parola]
assert esiti['snide'][('accolta', 3)] == [('snithe', 'generico')], esiti['snide']
assert esiti['bagliore'] == {A: [('baidan', 'prestito')]} and 'sqaq' not in str(esiti['sqaroj']) and 'celibate' not in str(esiti['celibate']), esiti
print('collegamenti: la prima ipotesi di', len(esiti) - 3, 'voci si legge anche senza un modello')
PY
# l'altra ipotesi resta un'alternativa anche quando il testo dice solo «or» e il modello («From Ost or Old High German ostan»): prima
# spariva in 157 voci su 469. Quella che il testo preferisce resta accolta (þursdæg); due forme della stessa parola con un etimo solo
# (noj, «inog or ineg, from Proto-Slavic *jьnogъ»), un composto («X or Y + Z») e il nome di una lingua (nøle) non sono due ipotesi
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from wiktionary import Importatore, etimo_esterno
der = lambda lingua, c, w, e, n='der', **a: {'name': n, 'args': {'1': lingua, '2': c, '3': w, **a}, 'expansion': e}
VOCI = [
    ('de', 'German', 'Osten', 'From Ost or Old High German ostan, from Proto-Germanic *austrą.',
     [['Ost', 'Ost#German'], ['ostan', 'ostan#Old High German']],
     [der('de', 'goh', 'ostan', 'Old High German ostan'), der('de', 'gem-pro', '*austrą', 'Proto-Germanic *austrą')]),
    ('ang', 'Old English', 'þursdæg', 'Possibly from a contraction of þunresdæġ (“Thursday”), but more likely from Old Norse þōrsdagr.',
     [['þunresdæġ', 'þunresdæg#Old English'], ['þōrsdagr', 'þorsdagr#Old Norse']],
     [der('ang', 'non', 'þōrsdagr', 'Old Norse þōrsdagr', 'bor')]),
    ('sh', 'Serbo-Croatian', 'noj', 'From an earlier inog or ineg ("Griffin"), from Proto-Slavic *jьnogъ.',
     [['inog', 'inog#Serbo-Croatian'], ['ineg', 'ineg#Serbo-Croatian']], [der('sh', 'sla-pro', '*jьnogъ', 'Proto-Slavic *jьnogъ', 'inh')]),
    ('ca', 'Catalan', 'gandalla', 'From an obsolete *gandar or *gandir, from Gothic 𐍅𐌰𐌽𐌳𐌾𐌰𐌽.',
     [['*gandar', 'Reconstruction:Catalan/gandar']], [der('ca', 'got', '𐍅𐌰𐌽𐌳𐌾𐌰𐌽', 'Gothic 𐍅𐌰𐌽𐌳𐌾𐌰𐌽')]),
    ('nl', 'Dutch', 'pompelmoes', 'Uncertain. Possibly from pompoen (“pumpkin”) or pompel (“big”) + limoes, after Portuguese limões.',
     [['pompoen', 'pompoen#Dutch'], ['pompel', 'pompel#Dutch'], ['limoes', 'limoes#Dutch']], [der('nl', 'pt', 'limões', 'Portuguese limões')]),
    ('da', 'Danish', 'nøle', 'From Frisian or Low German nölen.', [['Frisian', 'Frisian'], ['nölen', 'nölen#Low German']],
     [der('da', 'nds', 'nölen', 'Low German nölen')]),
    ('nb', 'Norwegian Bokmål', 'melkeku', 'From melk or melke + ku.',
     [['melk', 'melk#Norwegian Bokmål'], ['melke', 'melke#Norwegian Bokmål'], ['ku', 'ku#Norwegian Bokmål']],
     [{'name': 'compound', 'args': {'1': 'nb', '2': 'melke', '3': 'ku', 't1': 'to milk'}, 'expansion': 'melke + ku'}]),
    ('it', 'Italian', 'radiometrico', 'From radiometria or radiometro + -ico.', [['radiometria', 'radiometria#Italian']],
     [{'name': 'suffix', 'args': {'1': 'it', '2': 'radiometro', '3': 'ico'}, 'expansion': 'radiometro + -ico'}]),
    ('nl', 'Dutch', 'voorzet', 'From voorzetten or voor (“before, in front of”) + zet (“move”).', [['voorzetten', 'voorzetten#Dutch'], ['voor', 'voor#Dutch']],
     [{'name': 'af', 'args': {'1': 'nl', '2': 'voor', '3': 'zet'}, 'expansion': 'voor (“before, in front of”) + zet (“move”)'}]),
    ('nl', 'Dutch', 'gevoel', 'From gevoelen or ge- + voelen.', [['gevoelen', 'gevoelen#Dutch'], ['ge-', 'ge-#Dutch']],
     [{'name': 'af', 'args': {'1': 'nl', '2': 'ge-', '3': 'voelen'}, 'expansion': 'ge- + voelen'}]),
    ('en', 'English', 'binnacle', 'Corruption of earlier bittacle, from French habitacle. Or from obsolete Spanish bitácula.',
     [['bittacle', 'bittacle#English'], ['habitacle', 'habitacle#French'], ['bitácula', 'bitácula#Spanish']],
     [der('en', 'fr', 'habitacle', 'French habitacle'), der('en', 'es', 'bitácula', 'Spanish bitácula')]),
    ('es', 'Spanish', 'soterrar', 'From tierra, or possibly a Late Latin subterrō, subterrāre, from Latin sub + terra.',
     [['tierra', 'tierra#Spanish'], ['subterrō', 'subterro#Latin'], ['subterrāre', 'subterro#Latin']],
     [der('es', 'LL.', '', 'Late Latin subterrō, subterrāre', 'inh', **{'4': 'subterrō, subterrāre'}), der('es', 'la', 'sub', 'Latin sub')]),
    ('ca', 'Catalan', 'nus', 'Possibly a deverbal of nusar, from Vulgar Latin *nōdāre, from Latin nōdus. Alternatively, from the plural of nu, '
     'from older Old Catalan nuu, from Vulgar Latin *nūdus, alteration of Latin nōdus.', [['nusar', 'nusar#Catalan'], ['nuu', 'nuu#Old Catalan']],
     [der('ca', 'VL.', '*nōdāre', 'Vulgar Latin *nōdāre'), der('ca', 'la', 'nōdus', 'Latin nōdus'), der('ca', 'roa-oca', 'nuu', 'Old Catalan nuu', 'inh'),
      der('ca', 'VL.', '*nūdus', 'Vulgar Latin *nūdus', 'inh'), der('ca', 'la', 'nōdus', 'Latin nōdus')]),
    ('ro', 'Romanian', 'blestem', 'Either from the verb blestema or from a Vulgar Latin root *blastemium, from blasphemium, from Ecclesiastical '
     'Latin, Late Latin blasphemia. Compare Italian bestemmia.', [['blestema', 'blestema#Romanian']],
     [der('ro', 'VL.', '-', 'Vulgar Latin', 'inh'), der('ro', 'EL.', '-', 'Ecclesiastical Latin', 'inh'),
      der('ro', 'LL.', 'blasphemia', 'Late Latin blasphemia', 'inh')]),
    ('ro', 'Romanian', 'însenina', 'From senin, or possibly from a Vulgar Latin root *inserenāre or from în + Latin serenāre.',
     [['senin', 'senin#Romanian'], ['în', 'în#Romanian']], [der('ro', 'VL.', '-', 'Vulgar Latin', 'inh'), der('ro', 'la', 'serenāre', 'Latin serenāre')]),
    ('sv', 'Swedish', 'bergis', 'From berg or clipping of bergsäker + -is.', [['berg', 'berg#Swedish'], ['bergsäker', 'bergsäker#Swedish']],
     [{'name': 'clipping', 'args': {'1': 'sv', '2': 'bergsäker'}, 'expansion': 'clipping of bergsäker'}]),
    ('it', 'Italian', 'ammanto', 'Either from manto or back-formation from ammantare.', [['manto', 'manto#Italian'], ['ammantare', 'ammantare#Italian']],
     [{'name': 'back-formation', 'args': {'1': 'it', '2': 'ammantare'}, 'expansion': 'back-formation from ammantare'}]),
    ('nl', 'Dutch', 'grinniken', 'From grinnen or grijnen + -iken.', [['grinnen', 'grinnen#Dutch'], ['grijnen', 'grijnen#Dutch']],
     [{'name': 'suffix', 'args': {'1': 'nl', '2': 'grijnen', '3': 'iken'}, 'expansion': 'grijnen + -iken'}]),
    ('nl', 'Dutch', 'neger', 'From earlier negro or from French nègre (“black person”), from Latin niger (“black”).', [['negro', 'negro#Dutch']],
     [der('nl', 'fr', 'nègre', 'French nègre (“black person”)'), der('nl', 'la', 'niger', 'Latin niger (“black”)')]),
    ('ro', 'Romanian', 'comânji', 'Probably from mânji, or possibly from Latin commingere, or influenced by it.', [['mânji', 'mânji#Romanian']],
     [der('ro', 'la', 'commingere', 'Latin commingere', 'inh')]),
    ('gem-pro', 'Proto-Germanic', 'skurtaz', 'Deverbal from *skertaną (“to cut (off), shorten”) or the iterative *skurttōną (compare *skurtōną, possibly '
     'continuing it), perhaps from Proto-Indo-European *(s)kerdʰ- (“to cut up”), assuming the Germanic *-t- was originally *-tt-.',
     [['*skertaną', 'Reconstruction:Proto-Germanic/skertaną'], ['*skurttōną', 'Reconstruction:Proto-Germanic/skurttōną']],
     [der('gem-pro', 'ine-pro', '*(s)kerdʰ-', 'Proto-Indo-European *(s)kerdʰ- (“to cut up”)')]),
    ('lv', 'Latvian', 'latvis', 'Presumably from earlier *latuvis or *latavis, apparently from a proper name *Latuva or *Latava, applying to some region or '
     'river, perhaps from Proto-Indo-European *lat- (“to flow”).', [['*latuvis', 'Reconstruction:Latvian/latuvis'], ['*latavis', 'Reconstruction:Latvian/latavis']],
     [der('lv', 'ine-pro', '*lat-', 'Proto-Indo-European *lat- (“to flow”)')]),
    ('nb', 'Norwegian Bokmål', 'fiskeri', 'From fiske or fisk + -eri.', [['fiske', 'fiske#Norwegian Bokmål'], ['fisk', 'fisk#Norwegian Bokmål']],
     [{'name': 'suffix', 'args': {'1': 'nb', '2': 'fisk', '3': 'eri'}, 'expansion': 'fisk + -eri'}]),
    ('la', 'Latin', 'narro', 'From earlier nārō, for Proto-Italic *gnārāō (“to make known, tell”), denominal from gnārus; or less likely for Proto-Italic '
     '*gnārurāō. Ultimately from Proto-Indo-European *ǵneh₃- (“to know”).', [['nārō', 'naro#Latin'], ['gnārus', 'gnarus#Latin']],
     [der('la', 'itc-pro', '*gnārāō', 'Proto-Italic *gnārāō (“to make known, tell”)'), der('la', 'itc-pro', '*gnārurāō', 'Proto-Italic *gnārurāō')]),
    ('la', 'Latin', 'caupulus', 'Perhaps from earlier *calpulus, from or related to Ancient Greek κάλπις (kálpis, “pitcher, vessel”). An earlier suggestion '
     'linked it to caudex.', [['*calpulus', 'Reconstruction:Latin/calpulus'], ['caudex', 'caudex#Latin']],
     [der('la', 'grc', 'κάλπις', 'Ancient Greek κάλπις (kálpis, “pitcher, vessel”)')]),
    ('es', 'Spanish', 'rizar', 'From rizo or from erizar. Perhaps partly an adaptation of Italian arricciare; compare also Portuguese riçar.',
     [['rizo', 'rizo#Spanish'], ['erizar', 'erizar#Spanish']], [der('es', 'it', 'arricciare', 'Italian arricciare')]),
    ('ro', 'Romanian', 'îngrășa', 'From gras or a Vulgar Latin root *ingrassiāre, from grassus, from Latin crassus (“thick, fat”).', [['gras', 'gras#Romanian']],
     [der('ro', 'VL.', '-', 'Vulgar Latin', 'inh'), der('ro', 'la', 'crassus', 'Latin crassus (“thick, fat”)', 'inh')]),
    ('fr', 'French', 'entraver', 'Possibly from en- + tref, or borrowed from Old Occitan entravar, from trau, from Latin trabem.',
     [['en-', 'en-#French'], ['tref', 'tref#French']],
     [der('fr', 'pro', 'entravar', 'Old Occitan entravar', 'bor'), der('fr', 'la', 'trabem', 'Latin trabem')]),
    ('oc', 'Occitan', 'engolir', 'From gola, or from an Old Occitan engolir, from a Vulgar Latin *ingullīre, from Latin gula.', [['gola', 'gola#Occitan']],
     [der('oc', 'pro', 'engolir', 'Old Occitan engolir', 'inh'), der('oc', 'VL.', '*ingullīre', 'Vulgar Latin *ingullīre', 'inh'),
      der('oc', 'la', 'gula', 'Latin gula')]),
    ('gem-pro', 'Proto-Germanic', 'saulijaną', 'From *saulijǭ (“filth, manure”) or directly from its antecedent Proto-Indo-European *sowl-, a metathetic '
     'alteration of *solw- (“dusky, dirty, grey”).', [['*saulijǭ', 'Reconstruction:Proto-Germanic/saulijǭ']],
     [der('gem-pro', 'ine-pro', '*sowl-', 'Proto-Indo-European *sowl-')]),
    ('gl', 'Galician', 'escotar', 'Perhaps a variant of coto (“stump”), or from Old French escot (“payment”).', [['coto', 'coto#Galician']],
     [der('gl', 'fro', 'escot', 'Old French escot (“payment”)')]),
    ('ar', 'Arabic', 'دالية', 'From دَلْو (dalw, “bucket”) or related دَلَا (dalā, “to suspend, to let down in the water”) in the sense of a waterwheel; '
     'in all other senses presumed semantic loan from Aramaic דָלִיתָא (dālīṯā, “vine; varicose vein”).', [['دَلْو', 'دلو#Arabic'], ['دَلَا', 'دلا#Arabic']],
     [{'name': 'ar-root', 'args': {'1': 'د ل و'}, 'expansion': 'د ل و'}, der('ar', 'arc', 'דָלִיתָא', 'Aramaic דָלִיתָא (dālīṯā, “vine; varicose vein”)', 'sl')])]
# le parole che hanno una pagina: tra due ipotesi alla pari conta (grinniken, neger), se il testo ne preferisce una no (comânji)
PAGINE = {'grinniken': ('nl', 'grijnen'), 'neger': ('fr', 'nègre'), 'comânji': ('la', 'commingere')}
# la prima parola che ha un'etimologia resta accolta (Ost, dal medio alto tedesco)
ETIMI = {'Osten': ('Ost', 'gmh', 'ōst')}
tmp, esiti, esterni, glosse = tempfile.mkdtemp(), {}, {}, {}
for lingua, nome, parola, testo, links, tpl in VOCI:
    riga = json.dumps({'word': parola, 'lang_code': lingua, 'lang': nome, 'pos': 'noun', 'etymology_text': testo, 'etymology_links': links,
                       'etymology_templates': tpl, 'senses': [{'glosses': ['x']}],
                       **({'original_title': f'Reconstruction:{nome}/{parola}'} if lingua == 'gem-pro' else {})}, ensure_ascii=False)
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], input=riga.encode(), stderr=subprocess.DEVNULL,
                   env={**os.environ, 'LINGUA': lingua}, check=True)
    imp = Importatore()
    if parola in PAGINE:
        with open(f'{tmp}/pagine.tsv', 'w', encoding='utf-8') as f:
            f.write(PAGINE[parola][1] + '\t1\tverb\tx' + '\t' * 7 + '\n')
        imp.carica_chiusura(PAGINE[parola][0], os.devnull, glosse=f'{tmp}/pagine.tsv')
    for x in map(json.loads, open(f'{tmp}/out.jsonl', encoding='utf-8')):
        esterni[parola] = etimo_esterno(lingua, x)
        imp.voce(x, lingua_voce=lingua, parola='*' + parola if x.get('rec') else parola)
    voti = {imp.lessemi[a]['lemma']: [imp.lessemi[e[0]]['lemma'] for e in conta] for a, conta in imp.intermedi.items()}
    glosse[parola] = {imp.lessemi[e]['lemma']: g for (_, e), g in imp.glossa_arco.items()}
    if parola in ETIMI:
        w, l, etimo = ETIMI[parola]
        imp.voce({'w': w, 'p': 'noun', 't': f'From {etimo}.', 'g': ['x'], 'tpl': [{'n': 'inh', 'a': {'1': lingua, '2': l, '3': etimo}, 'e': etimo}]},
                 lingua_voce=lingua, parola=w)
    for passo in ('risolvi_intermedi', 'accogli_principali', 'scegli_alla_pari', 'promuovi_alternative'):
        getattr(imp, passo)()
    k0 = imp.chiave_di(lingua, '*' + parola if lingua == 'gem-pro' else parola)
    esiti[parola] = ({(h['stato'], h['confidenza']): [imp.lessemi[r['etimo']]['lemma'] for r in imp.relazioni if r['ipotesi'] == h['chiave']]
                      for h in imp.ipotesi.values() if h['esito'] == k0}, voti)
A, B = ('accolta', 2), ('alternativa', 2)
assert esiti['Osten'] == ({A: ['Ost'], B: ['ostan']}, {'ostan': ['austrą']}), esiti['Osten']
assert esiti['þursdæg'][0] == {A: ['þōrsdagr'], B: ['þunresdæg']}, esiti['þursdæg']
for parola, etimo in [('noj', 'jьnogъ'), ('gandalla', '𐍅𐌰𐌽𐌳𐌾𐌰𐌽'), ('pompelmoes', 'limões'), ('nøle', 'nölen'), ('skurtaz', '(s)kerdʰ-'),
                      ('latvis', 'lat-'), ('caupulus', 'κάλπις')]:
    assert [x for x in esiti[parola][0].values()] == [[etimo]], (parola, esiti[parola])
# la prima parola letta dal testo non toglie il primo posto alla radice semitica che la pagina dichiara (دالية)
assert esiti['دالية'][0] == {A: ['د ل و'], B: ['דליתא']}, esiti['دالية']
# né se tra la prima parola e l'«or» c'è un modello che la catena non leggerebbe («nārō, for Proto-Italic *gnārāō …; or less likely …»): narro
# restava su nārō, senza radice; e il testo «from or related to κάλπις» (caupulus) dà κάλπις, come «X or the iterative Y, perhaps from Z»
assert esiti['narro'][0] == {('accolta', 3): ['gnārāō'], B: ['gnārurāō']}, esiti['narro']
# «From melk or melke + ku» è «(melk o melke) + ku»: il secondo elemento vale per tutte e due (nel secondo giro del 24 dicembre 2026 40
# composti lo perdevano); non quando la prima parola contiene già la voce, o la seconda comincia con un prefisso
assert esiti['melkeku'][0] == {A: ['melk', 'ku'], B: ['melke', 'ku']} and esiti['voorzet'][0] == {A: ['voorzetten'], B: ['voor', 'zet']}, esiti
assert esiti['radiometrico'][0] == {A: ['radiometria'], B: ['radiometro']} and esiti['gevoel'][0][A] == ['gevoelen'], esiti
# la prima ipotesi non toglie una voce inglese al dizionario: conta l'etimo esterno, come quando non si leggeva (binnacle)
assert esiti['binnacle'] == ({('accolta', 3): ['bittacle'], B: ['bitácula']}, {'bittacle': ['habitacle']}), esiti['binnacle']
assert esterni['binnacle'] and esterni['Osten'], esterni
# due forme dello stesso etimo («subterrō, subterrāre»): anche nell'altra ipotesi vale la prima, come nella catena
assert esiti['soterrar'][0] == {A: ['tierra'], B: ['subterro']}, esiti['soterrar']
# lo stesso modello nelle due ipotesi («Latin nōdus»): l'altra comincia da quello che viene dopo «Alternatively», e la prima tiene la sua catena
assert esiti['nus'][0] == {A: ['nusar'], B: ['nuu']} and esiti['nus'][1]['nodare'] == ['nodus'], esiti['nus']
# il primo modello dopo l'«or» nomina solo la lingua («a Vulgar Latin root *blastemium»): l'ipotesi è quella del primo con una parola (nel terzo
# giro una quarantina di voci romene e arumene la perdeva); e un accorciamento o una retroformazione sono ipotesi come le altre
assert esiti['blestem'][0] == {A: ['blestema'], B: ['blasphemia']} and esiti['însenina'][0] == {A: ['senin'], B: ['serenare']}, esiti
assert esiti['bergis'][0] == {A: ['berg'], B: ['bergsäker']} and esiti['ammanto'][0] == {A: ['manto'], B: ['ammantare']}, esiti
# due ipotesi alla pari, e solo la parola della seconda ha una pagina: resta accolta lei (*sokolъ restava su *sokotati, senza niente sotto)
assert esiti['grinniken'][0] == {A: ['grijnen'], B: ['grinnen']} and esiti['neger'][0] == {A: ['nègre'], B: ['negro']}, esiti
assert esiti['comânji'][0] == {A: ['mânji'], B: ['commingere']}, esiti['comânji']
# e se nessuna delle due ha una pagina, quella che a catene lette porta a un'etimologia, o a una forma ricostruita di un'altra lingua
assert esiti['engolir'][0] == {A: ['engolir'], B: ['gola']} and esiti['entraver'][0] == {A: ['entravar'], B: ['en-', 'tref']} or \
    esiti['entraver'][0] == {A: ['entravar'], B: ['tref']}, (esiti['engolir'], esiti['entraver'])
assert esiti['saulijaną'][0] == {A: ['sowl-'], B: ['saulijǭ']} and esiti['fiskeri'][0] == {A: ['fiske'], B: ['fisk']}, (esiti['saulijaną'], esiti['fiskeri'])
# l'«or» nella stessa frase toglie certezza alla prima anche se il modello dell'altra viene più avanti
assert esiti['rizar'][0] == {A: ['rizo'], B: ['arricciare']} and esiti['îngrășa'][0] == {A: ['gras'], B: ['crassus']}, (esiti['rizar'], esiti['îngrășa'])
# la glossa della prima parola resta, e sceglie tra gli omografi (coto «stump», non coto «hunting ground»)
assert glosse['escotar']['coto'] == 'stump' and glosse['saulijaną']['saulijǭ'] == 'filth, manure', glosse
print('prima ipotesi collegata: l\'altra resta in', sum(B in e for e, _ in esiti.values()), 'voci, e quattro letture da non fare')
PY
python3 - <<'PY'
# nessun modulo definisce due volte lo stesso nome: il 24 dicembre 2026 una seconda CONFRONTO, più stretta, ha preso il posto
# della prima, e un confronto diventava un'ipotesi alternativa (Ziege «alongside otherwise exclusive Geiß … the borrowing Middle
# Low German sēge», shout «from or akin to Old Norse skúta»)
import ast, glob
from collections import Counter
from wiktionary import Importatore
for f in sorted(glob.glob('*.py')):
    nomi = Counter()
    for n in ast.parse(open(f, encoding='utf-8').read()).body:
        nomi.update([n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else
                    [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else [])
    assert max(nomi.values(), default=1) == 1, (f, [x for x, q in nomi.items() if q > 1])
for lingua, parola, testo, modelli, etimo in (
        ('de', 'Ziege', 'From Middle High German zige, from Old High German ziga. Ziege was originally found in Franconian dialects '
         'alongside otherwise exclusive Geiß. In Middle High German times, it conquered vast areas of Low German, where the borrowing '
         'Middle Low German sēge was predominant.',
         (('inh', 'gmh', 'zige', 'Middle High German'), ('inh', 'goh', 'ziga', 'Old High German'), ('der', 'gml', 'sēge', 'Middle Low German')),
         'gmh:zige'),
        ('en', 'shout', 'From Middle English shouten. Further origin uncertain. Possibly related to Middle English shooten or from or akin '
         'to Old Norse skúta.', (('inh', 'enm', 'shouten', 'Middle English'), ('der', 'non', 'skúta', 'Old Norse')), 'enm:shouten')):
    imp = Importatore()
    imp.voce({'w': parola, 'l': lingua, 'p': 'noun', 'g': [''], 't': testo, 'tpl': [
        {'n': n, 'a': {'1': lingua, '2': l, '3': w}, 'e': f'{nome} {w}'} for n, l, w, nome in modelli]}, lingua)
    archi = {(r['ipotesi'].split('#')[1], r['etimo'].split(':', 1)[1]) for r in imp.relazioni if r['esito'] == imp.chiave_di(lingua, parola)}
    assert archi == {('wikt', etimo)}, (parola, archi)
PY
# il participio di una pagina che è anche un lemma: victus è «vitto» (da vīvō) e il participio di vincō. Chi lo cita dicendo
# «participle of vincō» parla del participio, una forma del verbo; se una sezione della pagina si dichiara quel participio
# (completus, l'aggettivo), è quella. E la glossa di un omografo: foedus, «trattato», aveva «filthy», dell'aggettivo
PROVA=$(mktemp -d)
cat > "$PROVA/la.jsonl" <<'JSON'
{"word": "vinco", "lang_code": "la", "pos": "verb", "forms": [{"form": "vincō", "tags": ["canonical"]}], "etymology_text": "From Proto-Indo-European *weyk-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*weyk-"}, "expansion": "Proto-Indo-European *weyk-"}], "senses": [{"glosses": ["to win"]}]}
{"word": "legere", "lang_code": "la", "pos": "verb", "senses": [{"glosses": ["present active infinitive of legō"], "form_of": [{"word": "legō"}], "tags": ["active", "form-of", "infinitive", "present"]}]}
{"word": "vivo", "lang_code": "la", "pos": "verb", "etymology_text": "From Proto-Indo-European *gʷeyh₃-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*gʷeyh₃-"}, "expansion": "Proto-Indo-European *gʷeyh₃-"}], "senses": [{"glosses": ["to live"]}]}
{"word": "victus", "lang_code": "la", "pos": "noun", "etymology_number": 1, "etymology_text": "From vīvō + -tus.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "vīvō", "3": "-tus"}, "expansion": "vīvō + -tus"}], "senses": [{"glosses": ["living, way of life, lifestyle"]}]}
{"word": "victus", "lang_code": "la", "pos": "verb", "etymology_number": 2, "etymology_text": "Perfect passive participle of vincō (“conquer”).", "senses": [{"glosses": ["conquered"], "form_of": [{"word": "vincō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "invictus", "lang_code": "la", "pos": "adj", "etymology_text": "From in- + victus, the perfect passive participle of vincō (“conquer”).", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "in-", "3": "victus", "id1": "not"}, "expansion": "in- + victus"}], "senses": [{"glosses": ["unconquered"]}]}
{"word": "lego", "lang_code": "la", "pos": "verb", "etymology_text": "From Proto-Indo-European *leǵ-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*leǵ-"}, "expansion": "Proto-Indo-European *leǵ-"}], "senses": [{"glosses": ["to read"]}]}
{"word": "lectus", "lang_code": "la", "pos": "verb", "etymology_number": 1, "senses": [{"glosses": ["chosen"], "form_of": [{"word": "legō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "lectus", "lang_code": "la", "pos": "noun", "etymology_number": 2, "etymology_text": "From Proto-Indo-European *legʰ-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*legʰ-"}, "expansion": "Proto-Indo-European *legʰ-"}], "senses": [{"glosses": ["bed"]}]}
{"word": "inficio", "lang_code": "la", "pos": "verb", "etymology_text": "From in- + faciō.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "in-", "3": "faciō"}, "expansion": "in- + faciō"}], "senses": [{"glosses": ["to dye"]}]}
{"word": "infectus", "lang_code": "la", "pos": "adj", "etymology_number": 1, "etymology_text": "From in- (“not”) + factus, perfect passive participle of faciō.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "in-", "3": "factus", "t1": "not"}, "expansion": "in- (“not”) + factus"}], "senses": [{"glosses": ["not done"]}]}
{"word": "infectus", "lang_code": "la", "pos": "verb", "etymology_number": 2, "senses": [{"glosses": ["dipped"], "form_of": [{"word": "īnficiō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "infectus", "lang_code": "la", "pos": "noun", "etymology_number": 3, "etymology_text": "From īnficiō + -tus.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "īnficiō", "3": "-tus"}, "expansion": "īnficiō + -tus"}], "senses": [{"glosses": ["a dyeing"]}]}
{"word": "aspectus", "lang_code": "la", "pos": "noun", "etymology_number": 2, "etymology_text": "From aspiciō + -tus.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "aspiciō", "3": "-tus"}, "expansion": "aspiciō + -tus"}], "senses": [{"glosses": ["the act of seeing"]}]}
{"word": "aspectus", "lang_code": "la", "pos": "verb", "etymology_number": 1, "senses": [{"glosses": ["seen"], "form_of": [{"word": "aspiciō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "patior", "lang_code": "la", "pos": "verb", "etymology_text": "From Proto-Indo-European *peh₁-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*peh₁-"}, "expansion": "Proto-Indo-European *peh₁-"}], "senses": [{"glosses": ["to suffer"]}]}
{"word": "passus", "lang_code": "la", "pos": "noun", "etymology_number": 1, "etymology_text": "From pandō + -tus.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "pandō", "3": "-tus"}, "expansion": "pandō + -tus"}], "senses": [{"glosses": ["step"]}]}
{"word": "passus", "lang_code": "la", "pos": "verb", "etymology_number": 2, "senses": [{"glosses": ["suffered"], "form_of": [{"word": "patior"}], "tags": ["form-of", "participle", "active", "perfect"]}]}
{"word": "passus", "lang_code": "la", "pos": "adj", "etymology_number": 2, "etymology_text": "Perfect active participle of patior.", "senses": [{"glosses": ["having suffered, suffering"]}]}
{"word": "compleo", "lang_code": "la", "pos": "verb", "etymology_text": "From com- + pleō.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "com-", "3": "pleō"}, "expansion": "com- + pleō"}], "senses": [{"glosses": ["to fill up"]}]}
{"word": "completus", "lang_code": "la", "pos": "verb", "senses": [{"glosses": ["filled"], "form_of": [{"word": "compleō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "completus", "lang_code": "la", "pos": "adj", "etymology_text": "Perfect passive participle of compleō.", "senses": [{"glosses": ["complete"]}]}
{"word": "lateo", "lang_code": "la", "pos": "verb", "etymology_text": "From Proto-Indo-European *leh₂-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*leh₂-"}, "expansion": "Proto-Indo-European *leh₂-"}], "senses": [{"glosses": ["to lie hidden"]}]}
{"word": "latens", "lang_code": "la", "pos": "verb", "senses": [{"glosses": ["hiding"], "form_of": [{"word": "lateō"}], "tags": ["form-of", "participle", "active", "present"]}]}
{"word": "latens", "lang_code": "la", "pos": "adj", "senses": [{"glosses": ["hidden, concealed"]}]}
{"word": "domo", "lang_code": "la", "pos": "verb", "etymology_text": "From Proto-Indo-European *demh₂-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*demh₂-"}, "expansion": "Proto-Indo-European *demh₂-"}], "senses": [{"glosses": ["to tame"]}]}
{"word": "domitus", "lang_code": "la", "pos": "verb", "senses": [{"glosses": ["tamed"], "form_of": [{"word": "domō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "domitus", "lang_code": "la", "pos": "adj", "senses": [{"glosses": ["tame"]}]}
{"word": "destillo", "lang_code": "la", "pos": "verb", "etymology_text": "From dē- + stīllō.", "etymology_templates": [{"name": "af", "args": {"1": "la", "2": "dē-", "3": "stīllō"}, "expansion": "dē- + stīllō"}], "senses": [{"glosses": ["to drip down"]}]}
{"word": "destillatus", "lang_code": "la", "pos": "verb", "etymology_text": "Perfect passive participle of dēstillō.", "senses": [{"glosses": ["distilled"], "form_of": [{"word": "dēstillō"}], "tags": ["form-of", "participle", "passive", "perfect"]}]}
{"word": "destillatum", "lang_code": "la", "pos": "verb", "senses": [{"glosses": ["inflection of dēstillātus:"], "form_of": [{"word": "dēstillātus"}], "tags": ["form-of", "neuter", "nominative", "participle", "singular"]}]}
{"word": "foedus", "lang_code": "la", "pos": "noun", "etymology_number": 1, "etymology_text": "From Proto-Indo-European *bʰeydʰ-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*bʰeydʰ-"}, "expansion": "Proto-Indo-European *bʰeydʰ-"}], "senses": [{"glosses": ["treaty, compact, alliance"]}, {"glosses": ["agreement, bond"]}]}
{"word": "foedus", "lang_code": "la", "pos": "adj", "etymology_number": 2, "etymology_text": "From Proto-Indo-European *bʰeyh₂-.", "etymology_templates": [{"name": "der", "args": {"1": "la", "2": "ine-pro", "3": "*bʰeyh₂-"}, "expansion": "Proto-Indo-European *bʰeyh₂-"}], "senses": [{"glosses": ["filthy, foul, disgusting"]}]}
JSON
FORME="$PROVA/la.forme" LINGUA=la python3 filtra.py "$PROVA/la.lemmi" "$PROVA/la.glosse" < "$PROVA/la.jsonl" 2> /dev/null
python3 - "$PROVA" <<'PY'
import sys
from wiktionary import Importatore, completa_glosse
d = sys.argv[1]
der = lambda lingua, c, w, e=None, **a: {'n': 'der', 'a': {'1': lingua, '2': c, '3': w, **a}, 'e': e or w}
VOCI = [
    ('it', 'vinto', 'From a Vulgar Latin root *vinctus, itself an alteration of Latin victus, or contracted from a form *vincitus as a '
     'variant participle of vincō.', [der('it', 'la', 'victus', 'Latin victus')]),
    ('it', 'vitto', 'Borrowed from Latin vīctus (“nourishment”), from vīvō.', [der('it', 'la', 'vīctus', 'Latin vīctus (“nourishment”)', t='nourishment')]),
    ('it', 'letto', 'From Latin lectus.', [der('it', 'la', 'lectus', 'Latin lectus')]),
    ('es', 'leído', 'From Latin lēctus, past participle of legere (“to read”).', [der('es', 'la', 'lēctus', 'Latin lēctus')]),
    ('en', 'infect', 'From Middle French infect, from Latin infectus, perfect passive participle of inficiō (“dye, taint”).',
     [der('en', 'frm', 'infect', 'Middle French infect'), der('en', 'la', 'infectus', 'Latin infectus')]),
    ('en', 'infected', 'From Latin īnfectus, equivalent to in- (“not”) + factus, perfect passive participle of faciō.', [der('en', 'la', 'īnfectus', 'Latin īnfectus')]),
    ('en', 'aspect', 'From Latin aspectus, perfect passive participle of aspiciō.', [der('en', 'la', 'aspectus', 'Latin aspectus')]),
    ('es', 'paso', 'From Latin passus (“suffered”), participle of patior.', [der('es', 'la', 'passus', 'Latin passus (“suffered”)')]),
    ('es', 'pasa', 'From Latin passus; unlike passus, participle of patior.', [der('es', 'la', 'passus', 'Latin passus')]),
    ('es', 'completo', 'From Latin completus, perfect passive participle of compleō.', [der('es', 'la', 'completus', 'Latin completus')]),
    ('en', 'latent', 'From Latin latēns, present participle of lateō (“lie hidden”).', [der('en', 'la', 'latēns', 'Latin latēns')]),
    ('es', 'duendo', 'From Latin domitus, perfect passive participle of domō.', [der('es', 'la', 'domitus', 'Latin domitus')]),
    ('it', 'domito', 'From Latin domitus, from Proto-Italic *domatos.', [der('it', 'la', 'domitus', 'Latin domitus'),
                                                                         der('it', 'itc-pro', '*domatos', 'Proto-Italic *domatos')]),
    ('it', 'fedo', 'From Latin foedus (“filthy”).', [der('it', 'la', 'foedus', 'Latin foedus (“filthy”)', t='filthy')])]
imp = Importatore()
imp.intere = {'la'}
imp.glosse_precedenti = {'enwikt:la:foedus': 'filthy', 'enwikt:la:victus': 'nourishment'}
imp.carica_chiusura('la', f'{d}/la.lemmi', f'{d}/la.forme', f'{d}/la.glosse')
assert imp.chiusura['la']['participi_di_lemmi']['victus'] == ['vincō'], imp.chiusura['la']['participi_di_lemmi']
for lingua, parola, testo, tpl in VOCI:
    imp.voce({'w': parola, 'p': 'adj', 't': testo, 'g': ['x'], 'tpl': tpl}, lingua_voce=lingua, parola=parola)
imp.collega_participi(); imp.chiudi(3)
# una pagina letta con la chiusura, dopo il primo collega_participi()
imp.voce({'w': 'destillat', 'p': 'noun', 't': 'From Latin dēstillātum.', 'g': ['distillate'],
          'tpl': [der('da', 'la', 'dēstillātum', 'Latin dēstillātum')]}, lingua_voce='da', parola='destillat')
imp.collega_participi(); imp.lega_participi_muti()
completa_glosse(imp, f'{d}/la.glosse', 'la')
for passo in ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali'):
    getattr(imp, passo)()
def etimi(k):
    return [(r['etimo'][7:], r['forma']) for r in imp.relazioni if r['esito'] == 'enwikt:' + k and r['ipotesi'] == f'enwikt:{k}#wikt']
assert etimi('it:vinto') == [('la:vinco', 'victus')] and etimi('la:invictus') == [('la:vinco', 'victus')], (etimi('it:vinto'), etimi('la:invictus'))
assert etimi('it:vitto') == [('la:victus', None)] and etimi('la:victus') == [('la:vivo', None)], (etimi('it:vitto'), etimi('la:victus'))
assert etimi('it:letto') == [('la:lectus', None)] and etimi('es:leído') == [('la:lego', 'lēctus')], (etimi('it:letto'), etimi('es:leído'))
# il nome della stessa famiglia non è il participio: en:infect viene da īnficiō, non da infectus³ «a dyeing»; «equivalent to in- +
# factus, participle of faciō» non parla del participio di īnficiō; aspectus, il nome da aspiciō, resta com'era
assert etimi('frm:infect') == [('la:inficio', 'infectus')] and etimi('en:infected') == [('la:infectus', None)], (etimi('frm:infect'), etimi('en:infected'))
assert etimi('en:aspect') == [('la:aspectus', None)], etimi('en:aspect')
# la sezione che si dichiara il participio (passus²), non con un confronto; e l'aggettivo che lo dice a parole ha il suo verbo
assert etimi('es:paso') == [('la:passus:2', None)] and etimi('es:pasa') == [('la:passus', None)], (etimi('es:paso'), etimi('es:pasa'))
assert etimi('es:completo') == [('la:completus', None)] and etimi('la:completus') == [('la:compleo', None)], (etimi('es:completo'), etimi('la:completus'))
# la pagina che non dice da dove viene il lemma (latens, «hidden»): è il participio diventato aggettivo. La citazione resta sul
# lemma, che viene dal verbo; se un'altra catena gli dà già un etimo (domitus < *domatos), vale quella
assert etimi('en:latent') == [('la:latens', None)] and etimi('la:latens') == [('la:lateo', None)], (etimi('en:latent'), etimi('la:latens'))
assert etimi('es:duendo') == [('la:domitus', None)] and etimi('la:domitus') == [('itc-pro:*domatos', None)], (etimi('es:duendo'), etimi('la:domitus'))
assert imp.stat['participi_muti_dal_verbo'] == 1, imp.stat['participi_muti_dal_verbo']
# due forme di fila: il neutro del participio, il participio, il verbo (allevatum, saepti: la catena si fermava al participio)
assert etimi('da:destillat') == [('la:destillatum', None)] and etimi('la:destillatum')[0][0] == 'la:destillatus' and \
    etimi('la:destillatus')[0][0] == 'la:destillo', (etimi('da:destillat'), etimi('la:destillatum'), etimi('la:destillatus'))
# la glossa: quella pubblicata resta, anche se la pagina non la dà (victus «nourishment»), ma non se è il senso di un omografo
glossa = lambda k: imp.scegli_glossa(imp.lessemi['enwikt:' + k])
assert glossa('la:foedus') == 'treaty, compact, alliance' and glossa('la:foedus:2') == 'filthy, foul, disgusting', (glossa('la:foedus'), glossa('la:foedus:2'))
assert glossa('la:victus') == 'nourishment' and imp.stat['glosse_di_un_omografo_non_tenute'] == 1, glossa('la:victus')
print('participi delle pagine che sono anche lemmi:', imp.stat['participi_di_lemmi_al_verbo'], 'al verbo,', imp.stat['participi_alla_loro_etimologia'], 'alla loro sezione')
PY
rm -rf "$PROVA"
# il banco dell'incertezza sui dati veri (esempio/incertezza_veri.jsonl, righe minime di Kaikki di 53 parole che gli etimologi
# hanno giudicato dopo il passo dell'incertezza, di 51 del terzo giro dei giudizi e di 51 del quinto, le letture del testo): le sezioni di ogni parola passano da filtra.py e insieme da voce(), come le
# sezioni di una pagina. Gli esiti attesi seguono i giudizi: dove il passo era «meglio» (laedo, camion, portio, newbie) resta
# com'è; dove era «peggio» la voce non perde l'etimologia (suicide, Allopathie, September, boterham), la proposta preferita resta
# accolta (nuntius, amainar, lv:suka), nessun etimo è doppio (Φοῖνιξ, snide), l'alternativa non scalza la principale (favela,
# κορόιδο), «equivalent to» non è un'altra ipotesi (dishonesty, immunization), le basi tra parentesi si leggono (τροχ(ός))
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from collections import OrderedDict
from wiktionary import Importatore
def acc(r):
    h = next((h for h in r.get('ipotesi', []) if h['stato'] == 'accolta'), None)
    return h or {'origine': None, 'conf': 0, 'archi': []}
def alt(r):
    return [h for h in r.get('ipotesi', []) if h['stato'] != 'accolta']
def lemmi(h):
    return [a[0].split(':', 1)[1].split('@')[0] for a in h['archi']]
def tutti(r):
    return [x for h in r.get('ipotesi', []) for x in lemmi(h)]
def ha(r, *parole):
    return all(p in lemmi(acc(r)) for p in parole)
def con_archi(r):
    return bool(acc(r)['archi'])
def senza_doppi(r):
    return all(len(lemmi(h)) == len(set(lemmi(h))) for h in r.get('ipotesi', []))
ATTESI = {
    'la:Minerva': ('peggio', 'resta *ménwr̥ (*men-): incerta è solo la formazione', lambda r: ha(r, 'ménwr̥')),
    'la:ligo:2': ('peggio', '< *leyǵ- accolta, senza l’arco vuoto «-»', lambda r: ha(r, 'leyǵ-') and '-' not in tutti(r)),
    'fr:camion': ('meglio', 'origine ignota, niente χθών + ἑλκέω', lambda r: acc(r)['origine'] == 'ignota' and 'χθών' not in tutti(r)),
    'en:newbie': ('uguale', 'come il passo: newie, certezza 1', lambda r: lemmi(acc(r)) == ['newie'] and acc(r)['conf'] == 1),
    'la:laedo': ('meglio', 'origine ignota, niente *deh₂y- + *dʰeh₁-', lambda r: acc(r)['origine'] == 'ignota' and 'deh₂y-' not in lemmi(acc(r))),
    'la:portio': ('meglio', 'pro + ratio con certezza 2', lambda r: ha(r, 'pro', 'ratio') and acc(r)['conf'] <= 2),
    'nl:boterham': ('peggio', 'boter accolto (è in tutte le teorie)', lambda r: ha(r, 'boter')),
    'nb:Gambia': ('peggio', 'origine non ignota (portoghese < mandinka)', con_archi),
    'la:September': ('peggio', 'septem + mensis sicuro: un arco accolto', con_archi),
    'la:December': ('peggio', 'decem + mensis sicuro: un arco accolto', con_archi),
    'sq:degë': ('peggio', 'accolta con certezza ≤ 2 (tutte le teorie arrivano a *dwi-)', lambda r: con_archi(r) and acc(r)['conf'] <= 2),
    'ru:шушукаться': ('peggio', 'onomatopea con -кать + -ся', lambda r: ha(r, '-кать', '-ся')),
    'ca:amainar': ('peggio', '*admānsiōnāre accolta, il gotico alternativa', lambda r: ha(r, 'admansionare') and any('𐌰𐍆𐌼𐌰𐌲𐌹𐌽𐍉𐌽' in lemmi(h) for h in alt(r))),
    'lv:suka': ('peggio', '*suH- («more probable») accolta con certezza ≤ 2', lambda r: ha(r, 'suH-') and acc(r)['conf'] <= 2),
    'la:nuntius': ('peggio', '*newH- («tentatively favored») accolta', lambda r: ha(r, 'newH-')),
    'fr:montage': ('peggio', 'nella famiglia di mons', lambda r: ha(r, 'mons') or ha(r, 'monter')),
    'la:inceptus:2': ('peggio', '< incipio', lambda r: ha(r, 'incipio')),
    'en:suicide': ('peggio', 'sui (o suicidium) resta etimo', lambda r: ha(r, 'sui') or ha(r, 'suicidium')),
    'pl:krotność': ('peggio', '-krotny + -ość', lambda r: ha(r, '-krotny', '-ość')),
    'pl:Kazimierz': ('peggio', '< *Kaziměrъ', lambda r: ha(r, 'Kaziměrъ')),
    'en:kwukyel': ('peggio', '< coreano 구결', lambda r: ha(r, '구결')),
    'de:Allopathie': ('peggio', 'ἄλλος + πάθος', lambda r: ha(r, 'ἄλλος', 'πάθος')),
    'en:cuspidate': ('peggio', '< cuspidātus', lambda r: ha(r, 'cuspidatus')),
    'en:cuspidate:2': ('peggio', '< cuspidātus', lambda r: ha(r, 'cuspidatus')),
    'ro:amesteca': ('peggio', 'nella famiglia di *mixticāre', lambda r: ha(r, 'mixticare')),
    'es:Guantánamo': ('peggio', 'gli elementi taíni dichiarati', lambda r: ha(r, 'guara')),
    'pl:pazerny': ('peggio', '< pażyra', lambda r: ha(r, 'pażyra')),
    'pt:catanduva': ('peggio', "ka'a + atã + tyba", lambda r: ha(r, "ka'a", 'atã', 'tyba')),
    'it:Erardo': ('peggio', '*harjaz + *harduz con certezza ≤ 2', lambda r: ha(r, 'harjaz', 'harduz') and acc(r)['conf'] <= 2),
    'en:Bashkiria': ('peggio', 'dal russo, non dall’analisi Bashkir + -ia', lambda r: any(a[0].startswith('ru:') for a in acc(r)['archi'])),
    'grc:Φοῖνιξ': ('peggio', 'nessun etimo doppio', lambda r: senza_doppi(r) and con_archi(r)),
    'sq:lis': ('peggio', 'nessun etimo doppio', lambda r: senza_doppi(r) and con_archi(r)),
    'en:snide': ('peggio', 'nessun etimo doppio', lambda r: senza_doppi(r) and con_archi(r)),
    'en:dork': ('peggio', 'nessun etimo doppio, certezza 2', lambda r: senza_doppi(r) and acc(r)['conf'] == 2),
    'en:mope': ('peggio', 'nessun etimo doppio, certezza 2', lambda r: senza_doppi(r) and acc(r)['conf'] == 2),
    'la:accubito': ('peggio', 'niente *ḱewb- e nessuna alternativa vuota; cubito e cubitum ci sono',
                    lambda r: 'ḱewb-' not in tutti(r) and all(h['archi'] for h in alt(r)) and {'cubito', 'cubitum'} <= set(tutti(r))),
    'pt:favela': ('peggio', 'faba accolta, favo + -ela alternativa', lambda r: ha(r, 'faba')),
    'la:cremo': ('peggio', '*kerh₃- con certezza ≤ 2, non *ker', lambda r: ha(r, 'kerh₃-') and acc(r)['conf'] <= 2 and 'ker' not in tutti(r)),
    'el:δειγματοληψία': ('peggio', 'δείγμα + -ο- + -ληψία, non il calco', lambda r: ha(r, 'δείγμα')),
    'en:Micronesia': ('peggio', 'μικρόνησος (o μικρός + νῆσος)', lambda r: ha(r, 'μικρόνησος') or ha(r, 'μικρός', 'νῆσος')),
    'el:κορόιδο': ('peggio', 'κουρεύω + γίδι accolta, corrideo alternativa', lambda r: ha(r, 'κουρεύω', 'γίδι') and 'corrideo' in tutti(r)),
    # (dal terzo giro anche la lingua: «pt:Camões<pos:stem of Camões>» letto come tema restava portoghese solo per caso)
    'en:Camonian': ('peggio', 'pt:Camões tra le alternative, mai «CamõesCamões»',
                    lambda r: any(a[0] == 'pt:Camões' for h in r.get('ipotesi', []) for a in h['archi']) and 'CamõesCamões' not in tutti(r)),
    'en:dishonesty': ('peggio', 'nessuna alternativa da «equivalent to»', lambda r: not alt(r) and con_archi(r)),
    'en:immunization': ('peggio', 'nessuna alternativa da «equivalent to»', lambda r: not alt(r) and con_archi(r)),
    'el:τροχονόμος': ('peggio', 'la base τροχ(ός) letta', lambda r: ha(r, 'τροχός')),
    'en:agmatoploidy': ('peggio', 'non senza etimologia (-ploidy resta)', lambda r: '-ploidy' in lemmi(acc(r)) or ha(r, 'ἄγμα')),
    'gl:mangallón': ('peggio', 'la base manga letta', lambda r: ha(r, 'manga')),
    'fr:bulgogi': ('peggio', '< coreano 불고기', lambda r: ha(r, '불고기')),
    'la:oboedio': ('peggio', 'non senza etimologia', con_archi),
    # «Unknown. There are several proposals»: nessuna preferita, nessuna maggioranza; «Less likely related to *cu … is also
    # unlikely», nel capoverso dopo l'elenco, parla di altre proposte e non scarta la seconda
    'sla-pro:suka': ('', 'ignota, con *ḱowk-eh₂ e *sewH- alternative', lambda r: acc(r)['origine'] == 'ignota' and not acc(r)['archi']
                     and {'ḱowk-eh₂', 'sewH-'} <= set(tutti(r))),
}
# ancora aperta: nb:Gambia (le proposte riguardano l'origine ultima, ma il portoghese Gambra sta solo in una di loro)
APERTE = {'nb:Gambia': lambda r: {'Gambra', 'Kambra'} <= set(tutti(r))}
del ATTESI['nb:Gambia']
ATTESI['it:paraculo'] = ('', 'parare + culo (it-verb-obj) accolta, la univerbazione alternativa',
                         lambda r: ha(r, 'parare', 'culo') and any(lemmi(h) == ['pararsi', 'il', 'culo'] for h in alt(r)))
# il terzo giro dei giudizi (pacchetto 0bbc9a7): le voci corrette, con l'esito che vogliono gli etimologi
def conf_acc(r):
    return acc(r)['conf']
def senza_alt(r):
    return not alt(r)
def ignota(r):
    return acc(r)['origine'] == 'ignota' and not acc(r)['archi']
ATTESI.update({
    # A: senza accolta. Il dubbio su un etimo lontano non tocca la parola; le analisi con un'altra ipotesi restano alternative
    'grc:ἅπτω': ('peggio', '< *áptō con certezza 3: «of unclear origin» è di *áptō', lambda r: ha(r, 'áptō') and conf_acc(r) == 3),
    'ar:حبذ': ('peggio', 'حب + ذا', lambda r: ha(r, 'حب', 'ذا')),
    'nb:forrige': ('peggio', 'nella famiglia di vor (vorig = vor + -ig)', lambda r: ha(r, 'vor')),
    'nb:avtale': ('peggio', 'av- + tale con certezza ≤ 2 (dopo «Either …, or»)', lambda r: 'tale' in tutti(r) and conf_acc(r) <= 2),
    'sga:immurgu': ('peggio', 'imm- + rogu di Stüber, con certezza ≤ 2', lambda r: 'rogu' in tutti(r) and conf_acc(r) <= 2),
    'ine-pro:déh₃rom': ('peggio', '*dóh₃r̥ + *-os da {{etymon}}, *deh₃- alternativa', lambda r: ha(r, 'dóh₃r̥') and 'deh₃-' in tutti(r)),
    'fr:boiter': ('peggio', 'boit- (radice di boiteux) + -er', lambda r: ha(r, 'boiteux')),
    # B: solo certezza. Senza un dubbio esplicito resta 3; «An alternative theory» non sale e non si ripete
    'la:eruca': ('peggio', 'il PIE di «an alternative theory» a certezza ≤ 2, una volta', lambda r: conf_acc(r) <= 2 and senza_doppi(r)),
    'gem-pro:stukkiją': ('peggio', '*(s)tewg- di «an alternative theory» a certezza ≤ 2, una volta', lambda r: conf_acc(r) <= 2 and senza_doppi(r)),
    'la:pinus': ('peggio', '< *pīnos con certezza 3: «of disputed origin» è di *pīnos', lambda r: ha(r, 'pīnos') and conf_acc(r) == 3),
    'en:cholo': ('peggio', '< spagnolo cholo con certezza 3', lambda r: ha(r, 'cholo') and conf_acc(r) == 3),
    'nb:Kenya': ('', '< inglese Kenya con certezza 3: ignoto è il nome del monte', lambda r: ha(r, 'Kenya') and conf_acc(r) == 3),
    'gmy:𐀀𐀔': ('', '< *amā con certezza 3', lambda r: ha(r, 'amā') and conf_acc(r) == 3),
    'it:procariota': ('peggio', 'κάρυον, certezza 3', lambda r: ha(r, 'κάρυον') and conf_acc(r) == 3),
    'la:exemplum': ('peggio', 'ex + emo, certezza 3', lambda r: ha(r, 'ex', 'emo') and conf_acc(r) == 3),
    'la:haeresiacus': ('peggio', 'αἵρεσις, certezza 3', lambda r: ha(r, 'αἵρεσις') and conf_acc(r) == 3),
    'en:denumerable': ('peggio', 'denumero, certezza 3', lambda r: ha(r, 'denumero') and conf_acc(r) == 3),
    'fa:مشکی': ('peggio', 'مشک + ـی, certezza 3', lambda r: ha(r, 'مشک') and conf_acc(r) == 3),
    'ar:فتوش': ('peggio', 'فت + یش, certezza 3', lambda r: ha(r, 'فت') and conf_acc(r) == 3),
    'ru:восьмичасовой': ('peggio', 'час, certezza 3', lambda r: ha(r, 'час') and conf_acc(r) == 3),
    'be:утрымліваць': ('peggio', 'трымаць, certezza 3', lambda r: ha(r, 'трымаць') and conf_acc(r) == 3),
    'pl:sędziwy': ('peggio', 'szady, certezza 3', lambda r: ha(r, 'szady') and conf_acc(r) == 3),
    'en:epicleidium': ('peggio', 'κλείς, certezza 3', lambda r: ha(r, 'κλείς') and conf_acc(r) == 3),
    'nb:tilslørt': ('peggio', 'sløre, certezza 3', lambda r: ha(r, 'sløre') and conf_acc(r) == 3),
    'el:ιταλικός': ('peggio', 'Italia, certezza 3', lambda r: ha(r, 'Italia') and conf_acc(r) == 3),
    # C: le teorie in ordine, le smentite, i temi e le forme di composizione, gli omografi
    'grc:αἷμα': ('peggio', '*seh₂y- accolta, *s(w)okʷós («a different theory») alternativa',
                 lambda r: ha(r, 'seh₂y-') and any('sokʷós' in lemmi(h) for h in alt(r))),
    'it:Mangiamele': ('peggio', '< siciliano Manciameli; mangia + mele è smentito', lambda r: ha(r, 'Manciameli') and 'mangiare' not in tutti(r)),
    'en:hamburger': ('peggio', '< tedesco Hamburger, non Hamburg', lambda r: ha(r, 'Hamburger') and 'Hamburg' not in tutti(r)),
    'grc:παντοκράτωρ': ('peggio', 'πᾶς (da πᾰντο-) + κράτος', lambda r: ha(r, 'πᾶς', 'κράτος')),
    'grc:ἰχθυβόλος': ('peggio', 'ἰχθύς + βάλλω (da βολ-)', lambda r: ha(r, 'ἰχθύς', 'βάλλω')),
    'fa:کارکرد': ('peggio', 'کار + کردن (tema del passato), non کرد «nomade»', lambda r: ha(r, 'کار', 'کردن') and 'کرد' not in tutti(r)),
    'fa:قرارداد': ('peggio', 'قرار + دادن, non داد «giustizia»', lambda r: ha(r, 'قرار', 'دادن') and 'داد' not in tutti(r)),
    'gem-pro:saiwalō': ('peggio', 'nessun lemma con «~»; *saiwiz e *sóh₂i-wl̥ tra le teorie',
                        lambda r: not any('~' in x for x in tutti(r)) and {'saiwiz', 'sóh₂i-wl̥'} <= set(tutti(r))),
    # D: alternative in più che non sono altre ipotesi sulla parola
    'en:Bombay': ('peggio', 'bom + baim è un’ipotesi su Bombaim', lambda r: ha(r, 'Bombaim') and 'bom' not in tutti(r)),
    'gl:milleiro': ('peggio', '«by surface analysis» non è un’altra ipotesi', lambda r: ha(r, 'milliarium') and senza_alt(r)),
    'bn:অকুশল': ('peggio', '«Structurally…» non è un’altra ipotesi', lambda r: ha(r, 'अकुशल') and senza_alt(r)),
    'uk:Німеччина': ('peggio', 'турецький è un confronto', lambda r: ha(r, 'німецький') and senza_alt(r)),
    'cy:sawdl': ('peggio', 'gli anelli lontani non sono alternative', lambda r: ha(r, 'saudel') and senza_alt(r)),
    'grc:-ισμός': ('peggio', 'le analisi dell’esempio Ἑλληνισμός non sono del suffisso', lambda r: not {'Ἕλλην', 'ἑλληνίζω'} & set(tutti(r))),
    'sla-pro:onuťa': ('peggio', '*obuti è l’etimologia di *obuťa', lambda r: ha(r, 'on-', 'uti') and 'obuti' not in tutti(r)),
    # un elenco dopo «possibly:» sono proposte alla pari (Κολάξαϊς, «Borrowed from Proto-Scythian, possibly:\n* …»): nessuna
    # scelta a caso e nessun 3, *huHaryah (etimo di un elemento della seconda) resta un'alternativa
    'grc:Κολάξαϊς': ('peggio', 'ignota, le proposte alternative con certezza ≤ 2',
                     lambda r: ignota(r) and conf_acc(r) <= 2 and 'huHaryah' in tutti(r)),
    # i «meglio» del terzo giro restano come sono
    'ast:guirriu': ('meglio', 'quattro teorie, nessuna prevale', lambda r: ignota(r) and len(alt(r)) >= 3),
    'sq:zot': ('meglio', '«multiple etymologies»: ignota', ignota),
    'en:pekkie': ('meglio', 'più teorie, certezza ≤ 2', lambda r: ignota(r) and conf_acc(r) <= 2 and alt(r)),
    'ro:Iași': ('meglio', 'il kipchak resta un’altra proposta', lambda r: ignota(r) and 'yaasi' in tutti(r)),
    'ro:buiestru': ('meglio', 'più teorie: ignota', ignota),
    'ru:бирка': ('meglio', 'più ipotesi: ignota', ignota),
    'la:famex': ('meglio', 'tre derivazioni proposte', lambda r: ignota(r) and alt(r)),
    'it:zattera': ('meglio', 'il longobardo è l’alternativa, certezza ≤ 2', lambda r: ha(r, 'zattera') and conf_acc(r) <= 2),
    'sq:dokërr': ('meglio', 'due ipotesi, certezza ≤ 2', lambda r: ha(r, 'dok') and conf_acc(r) <= 2),
    'sq:esh': ('meglio', 'due ipotesi, certezza ≤ 2', lambda r: ha(r, 'etska') and conf_acc(r) <= 2),
})
# il quarto giro (pacchetto 89a0b5d, 772 parole che non arrivavano più alla radice dichiarata): l'unica proposta della
# pagina, anche incerta, è l'accolta con certezza ≤ 2, anche per le parole PIE, senza doppioni (S1); {{vrd}} è una
# derivazione, e l'analisi «alternatively analysed as» un'altra ipotesi (S2); la radice semitica dichiarata resta principale
# davanti a un confronto o a un «Or …», che diventano alternative (S4); un {{ety}} messo davanti dal filtro porta i suoi
# livelli annidati (S11). Le catene tra più pagine sono nel blocco dopo
def alt_con(r, parola):
    return any(parola in lemmi(h) for h in alt(r))
ATTESI.update({
    'ine-pro:ǵr̥h₂nóm': ('peggio', '< *ǵerh₂- accolta con certezza ≤ 2, una volta', lambda r: ha(r, 'ǵerh₂-') and conf_acc(r) <= 2 and senza_alt(r)),
    'ine-pro:supnós': ('peggio', '< *swep- accolta con certezza ≤ 2', lambda r: ha(r, 'swep-') and conf_acc(r) <= 2),
    'ine-pro:káput': ('peggio', '< *kap- «head» accolta con certezza ≤ 2', lambda r: ha(r, 'kap-') and conf_acc(r) <= 2),
    'ine-pro:h₂ŕ̥ǵn̥tom': ('peggio', '< *h₂erǵ- accolta, nessuna alternativa con lo stesso etimo',
                         lambda r: ha(r, 'h₂erǵ-') and conf_acc(r) <= 2 and not alt_con(r, 'h₂erǵ-')),
    'ine-pro:h₁léngʰus': ('peggio', '< *h₁lengʷʰ- accolta con certezza ≤ 2', lambda r: ha(r, 'h₁lengʷʰ-') and conf_acc(r) <= 2),
    'ine-pro:h₂éǵros': ('peggio', '< *h₂eǵ- accolta con certezza 1 («Possibly a Kulturwort … Possibly derived»)',
                        lambda r: ha(r, 'h₂eǵ-') and conf_acc(r) == 1),
    'ine-pro:móri': ('peggio', '< *mer- accolta con certezza 1 («Unknown; perhaps»)', lambda r: ha(r, 'mer-') and conf_acc(r) == 1),
    'ine-pro:néwos': ('peggio', '< *nu ({{vrd}}) accolta, *new- + *-os alternativa', lambda r: ha(r, 'nu') and alt_con(r, 'new-')),
    'la:clamo': ('peggio', '< *klām-, il {{ety}} messo davanti', lambda r: ha(r, 'klām-')),
    'la:iacio': ('peggio', '*jak-i- è la seconda teoria, con certezza ≤ 2', lambda r: 'jak-i-' in tutti(r) and conf_acc(r) <= 2),
    'itc-pro:arkeō': ('peggio', '< *h₂ork-éye-ti', lambda r: ha(r, 'h₂ork-éye-ti')),
    'ar:جبة': ('peggio', '< la radice ج ب ب', lambda r: ha(r, 'ج ب ب')),
    'ar:حل': ('peggio', '< la radice ح ل ل, l’accadico di un senso alternativa', lambda r: ha(r, 'ح ل ل') and alt_con(r, 'ellum')),
    'ar:جزية': ('peggio', '< la radice ج ز ي, il medio persiano («Or borrowed») alternativa',
                lambda r: ha(r, 'ج ز ي') and any(a[0].startswith('pal:') for h in alt(r) for a in h['archi'])),
    'ar:سورة': ('', '< la radice س و ر, i prestiti proposti tutti alternative', lambda r: ha(r, 'س و ر') and len(alt(r)) >= 4),
})
# il quinto giro (le letture del testo, incertezza4: 51 pagine ricostruite dalle note del pacchetto, perché Kaikki da qui
# non risponde): «via/through B» dà B < A con certezza ≤ 2 e «All … from C» o «<» proseguono la catena (1); l'etimo dopo un
# esempio spiega l'esempio, non l'affisso, tranne «ultimately/all from» (2); «X» di «X is from» non è un avverbio (3);
# «or less likely», «or simply», «or backformed», «or, if», «or *» in un elenco aprono un'altra ipotesi (4); un «or» dopo un
# anello lontano è un'ipotesi della forma intermedia solo con «either»/«directly» o in un'altra lingua (5, 6); i separatori
# («*ahýh ~», «*otъ- +») non entrano nel lemma, e «*a + *b» è un composto (7); «If not from» non nega e «related to» non è un
# etimo (8); le proposte in prosa dopo il dubbio diventano alternative di un'origine ignota (9); la prima ipotesi scritta
# con le menzioni («Traditionally viewed as a δύο + -τερος», «A Germanic derivation from *mari») resta la prima, «Older
# theories» è un'alternativa (10). Esiti per pagina; le catene tra le pagine sono nel blocco del quinto giro più sotto
ATTESI.update({
    'en:commandeer': ('peggio', '< commanderen (kommandeer è la via)', lambda r: ha(r, 'commanderen')),
    'sh:sapun': ('peggio', '< sapo', lambda r: ha(r, 'sapo')),
    'de:Schäre': ('peggio', '< skären', lambda r: ha(r, 'skären')),
    'pt:corniso': ('peggio', '< cornus', lambda r: ha(r, 'cornus')),
    'nb:pakt': ('peggio', '< pactus', lambda r: ha(r, 'pactus')),
    'de:-rich': ('peggio', '< *rīks: «names such as Friedrich …, ultimately from»', lambda r: ha(r, 'rīks')),
    'en:-inda': ('peggio', '< *linþiz: gli esempi illustrano l’affisso', lambda r: ha(r, 'linþiz')),
    'de:-vitz': ('peggio', '< *-vъ con certezza ≤ 2: «all from»', lambda r: ha(r, '-vъ') and conf_acc(r) <= 2),
    'pl:-inier': ('peggio', '< -ārius: «ultimately from»', lambda r: ha(r, '-arius')),
    # (dal settimo giro dei giudizi: un etimo che è un affisso spiega l'affisso, non l'esempio ion)
    'nb:-on': ('peggio', '< -ου: un affisso spiega l’affisso', lambda r: ha(r, '-ου')),
    'la:-ellus': ('', 'nessun etimo: l’etimo spiega l’esempio libellus', lambda r: not con_archi(r)),
    'en:viciosity': ('peggio', '< vitiōsus', lambda r: ha(r, 'vitiosus')),
    'gl:ontre': ('peggio', '< *under', lambda r: ha(r, 'under')),
    'en:ouch': ('peggio', 'origine ignota, autsch alternativa («Some sources say …»)', lambda r: ignota(r) and alt_con(r, 'autsch')),
    'en:scarce': ('peggio', '< scars', lambda r: ha(r, 'scars')),
    'lv:cimds': ('peggio', '< *kimdas, *šim- alternativa', lambda r: ha(r, 'kimdas') and alt_con(r, 'šim-')),
    'ru:озлобить': ('peggio', '< злоба, злобить («or less likely») alternativa', lambda r: ha(r, 'злоба') and alt_con(r, 'злобить')),
    'uk:ощасливити': ('peggio', '< щасливий, щасливити alternativa', lambda r: ha(r, 'щасливий') and alt_con(r, 'щасливити')),
    'en:Gottscheer': ('peggio', 'Gottschee + -er («or simply») alternativa', lambda r: alt_con(r, 'Gottschee')),
    'de:Rechtler': ('peggio', 'Holzrechtler («or backformed») alternativa', lambda r: alt_con(r, 'Holzrecht')),
    'grc:ξενηλασία': ('peggio', 'ξένος + ἔλασις, ξενηλατεῖν («or *» nell’elenco) alternativa',
                      lambda r: ha(r, 'ξένος', 'ἔλασις') and alt_con(r, 'ξενηλατεῖν')),
    'bn:বীরভূম': ('peggio', 'il santali ᱵᱤᱨ alternativa', lambda r: alt_con(r, 'ᱵᱤᱨ')),
    'gem-pro:þakwōną': ('peggio', '< *teh₂g-, *th₂gnéh₂ti («or, if …») alternativa della parola',
                        lambda r: ha(r, 'teh₂g-') and alt_con(r, 'th₂gnéh₂ti')),
    'it:pelandrone': ('peggio', 'ignota, plandra + landrone, houppelande e pullus alternative',
                      lambda r: ignota(r) and {'landrone', 'houppelande', 'pullus'} <= set(tutti(r))),
    'es:somorgujo': ('peggio', '< mergus; le teorie sulla forma intermedia alternative della parola',
                     lambda r: ha(r, 'mergus') and alt_con(r, 'mergulionem')),
    'es:quitar': ('peggio', '< quitāre, quietus alternativa della parola', lambda r: ha(r, 'quitare') and alt_con(r, 'quietus')),
    'fr:ombrage': ('peggio', 'senza doppioni', senza_doppi),
    'en:farm': ('peggio', '< ferme, feorm alternativa della parola', lambda r: ha(r, 'ferme') and alt_con(r, 'feorm')),
    'sq:ai': ('peggio', '< *ahýh, senza «~»', lambda r: ha(r, 'ahýh')),
    'uk:відкіль': ('peggio', '*otъ- + *kolě, senza «+»', lambda r: ha(r, 'otъ-', 'kolě')),
    'sco:bluchan': ('peggio', '< *bluch, senza «+»', lambda r: ha(r, 'bluch')),
    'uk:чаїти': ('peggio', '< *čajiti, senza «and»', lambda r: ha(r, 'čajiti')),
    'scn:pignata': ('peggio', '< pingō: «If not from» non nega', lambda r: ha(r, 'pingo')),
    'scn:antu': ('peggio', '< ante, antae alternativa', lambda r: ha(r, 'ante') and alt_con(r, 'antae')),
    'grc:ἀλύω': ('peggio', 'nessun etimo: «May be related to» non lo dà', lambda r: not con_archi(r)),
    'ru:ахинея': ('peggio', 'ignota, охинить e афинейский alternative', lambda r: ignota(r) and alt_con(r, 'охинить') and alt_con(r, 'афинейский')),
    'gmw-pro:-astrijā': ('peggio', 'ignota, *-astriją e *-sr-ih₂ alternative, niente -istria («rejected»)',
                         lambda r: ignota(r) and alt_con(r, '-astriją') and alt_con(r, '-sr-ih₂') and '-istria' not in tutti(r)),
    'grc:δεύτερος': ('peggio', 'δύο + -τερος accolta con certezza 1, *dews- alternativa',
                     lambda r: ha(r, 'δύο') and conf_acc(r) == 1 and alt_con(r, 'dews-')),
    'la:plaudo': ('peggio', '< *pleh₂-u-d-, *pleh₂k- («Older theories») alternativa', lambda r: ha(r, 'pleh₂-u-d-') and alt_con(r, 'pleh₂k-')),
    'gem-pro:mōraz': ('peggio', '< *mari, *meh₂- alternativa', lambda r: ha(r, 'mari') and alt_con(r, 'meh₂-')),
})
tmp = tempfile.mkdtemp()
gruppi = OrderedDict()
for l in open('esempio/incertezza_veri.jsonl', encoding='utf-8'):
    k = json.loads(l)
    gruppi.setdefault((k['lang_code'], k['word']), []).append(l)
esiti = {}
for (lingua, _), righe in gruppi.items():
    open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(''.join(righe))
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                   stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
    imp = Importatore()
    k0s = []
    for x in open(f'{tmp}/out.jsonl', encoding='utf-8'):
        v = json.loads(x)
        parola = ('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w']
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=parola)
        k0 = imp.lessema(lingua, parola, omografo=int(v['en']) if v.get('en') else 1)
        k0s += [k0] if k0 not in k0s else []
    imp.accogli_principali()
    imp.promuovi_alternative()
    for k0 in k0s:
        l0 = imp.lessemi[k0]
        ip = [{'stato': h['stato'], 'conf': h['confidenza'], 'origine': h['origine'],
               'archi': [(imp.lessemi[r['etimo']]['lingua'] + ':' + imp.lessemi[r['etimo']]['lemma'], r['tipo'], r['conf'])
                         for r in imp.relazioni if r.get('ipotesi') == h['chiave']]}
              for h in imp.ipotesi.values() if h['esito'] == k0]
        esiti[f"{lingua}:{l0['lemma']}" + (f":{l0['omografo']}" if l0['omografo'] > 1 else '')] = {'ipotesi': ip}
sbagliate = [f'{k} ({d}): {esiti.get(k)}' for k, (_, d, prova) in ATTESI.items() if not prova(esiti.get(k, {}))]
sbagliate += [f'{k}: {esiti.get(k)}' for k, prova in APERTE.items() if not prova(esiti.get(k, {}))]
assert not sbagliate, 'banco dell\'incertezza:\n' + '\n'.join(sbagliate)
print(f'banco dell\'incertezza: {len(ATTESI)} voci come le vogliono i giudizi, {len(APERTE)} aperta')
# le catene tra più pagine, nell'Importatore intero (voci, forme intermedie, radici dichiarate, promozione): ἅπτω < *áptō
# e *áptō < *h₂ep- con certezza ≤ 2 dalle proposte su *áptō («Has been connected to …»), come aptus < *aptos < *h₂ep-; ang:croft
# < *kruftaz una volta sola, con la certezza più alta dei voti; «through Italian guercio» non fa del gotico un derivato
# dell'italiano, né «through French carpo-» del greco καρπός
imp = Importatore()
for lingua, parola in [('grc', 'ἅπτω'), ('la', 'aptus'), ('en', 'croft'), ('enm', 'croft'), ('ang', 'croft'), ('ast', 'guirriu'),
                       ('ro', 'carpo-')]:
    open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(''.join(gruppi[(lingua, parola)]))
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                   stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
    for x in open(f'{tmp}/out.jsonl', encoding='utf-8'):
        v = json.loads(x)
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
imp.risolvi_intermedi()
imp.chiudi_su_radici()
imp.promuovi_alternative()
def ipotesi_di(c, w):
    k = imp.chiave_di(c, w)
    return [(h['stato'], h['confidenza'], [(imp.lessemi[r['etimo']]['lemma'], r['conf']) for r in imp.relazioni if r.get('ipotesi') == h['chiave']])
            for h in imp.ipotesi.values() if h['esito'] == k]
_a = ipotesi_di('grk-pro', '*áptō')
assert any(e == 'h₂ep-' and c <= 2 for _, _, archi in _a for e, c in archi) and all(c <= 2 for _, c, _ in _a), _a
assert ipotesi_di('grc', 'ἅπτω') == [('accolta', 3, [('áptō', 3)])], ipotesi_di('grc', 'ἅπτω')
_a = ipotesi_di('itc-pro', '*aptos')
assert any(e == 'h₂ep-' and c <= 2 for _, _, archi in _a for e, c in archi), _a
assert ipotesi_di('ang', 'croft') == [('accolta', 2, [('kruftaz', 2)])], ipotesi_di('ang', 'croft')
assert ipotesi_di('enm', 'croft') == [('accolta', 3, [('croft', 3)])], ipotesi_di('enm', 'croft')
assert not ipotesi_di('got', '𐌸𐍅𐌰𐌹𐍂𐌷𐍃') and not ipotesi_di('grc', 'καρπός'), (ipotesi_di('got', '𐌸𐍅𐌰𐌹𐍂𐌷𐍃'), ipotesi_di('grc', 'καρπός'))
# a pari voti vince la forma intermedia più certa (la:tortuca: tartarucchus a 2, non tartarucha a 1)
imp = Importatore()
for _w, _c in (('tartarucha', 1), ('tartarucchus', 2)):
    imp.intermedi[imp.lessema('la', 'tortuca')][(imp.lessema('la', _w), 'generico', _c, None)] += 1
imp.risolvi_intermedi()
assert [imp.lessemi[r['etimo']]['lemma'] for r in imp.relazioni if r['ipotesi'].endswith('#wikt')] == ['tartarucchus'], imp.relazioni
# due forme ricostruite nello stesso argomento («*kankl-  *kantl-»): vale la prima
imp = Importatore()
imp.voce({'w': 'kañklės', 'p': 'noun', 't': 'From Proto-Balto-Slavic *kankl-  *kantl-.', 'tpl': [{'n': 'inh', 'a': {'1': 'olt', '2': 'ine-bsl-pro', '3': '*kankl-  *kantl-'}, 'e': 'Proto-Balto-Slavic *kankl-  *kantl-'}]}, lingua_voce='olt')
assert [imp.lessemi[r['etimo']]['lemma'] for r in imp.relazioni] == ['kankl-'], imp.relazioni
print('banco dell\'incertezza: catene tra più pagine come le vogliono i giudizi')
# il quarto giro tra più pagine, con i passi di main() nel loro ordine. Le parole sotto (iacto, sequester, Musa) sono figli
# di prova che dichiarano la radice, come quelli che la categoria di Wiktionary mette sotto. L'unica proposta della pagina
# PIE è accolta e la catena sale alla radice (*ǵr̥h₂nóm < *ǵerh₂-, S1); le teorie concorrenti restano alternative e la
# radice dichiarata sceglie solo quella con cui coincide, con la sua catena (secus, Μοῦσα: S10), o la prima teoria scritta
# a parole (iacio, *ajjō: S3), senza doppioni; tutti i passi vedono le stesse accolte, e l'arco sul nodo generico va alla
# radice precisa (Ἄτλας, celo, tolero: S7); un tema di una protolingua figlia è una parola (*klām-, *ūmo-: S5), e così una
# forma che il testo dice «a reduplicated derivative of» (*kekoh₂n-); il {{ety}} messo davanti porta i suoi livelli (S11)
imp = Importatore()
for lingua, parola in [('ine-pro', 'ǵr̥h₂nóm'), ('ine-pro', 'néwos'), ('la', 'iacio'), ('itc-pro', 'ajjō'), ('la', 'secus'),
                       ('grc', 'Μοῦσα'), ('grc', 'Ἄτλας'), ('la', 'celo'), ('la', 'tolero'), ('la', 'clamo'), ('la', 'umeo'),
                       ('la', 'ciconia'), ('itc-pro', 'arkeō')]:
    open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(''.join(gruppi[(lingua, parola)]))
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                   stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
    for x in open(f'{tmp}/out.jsonl', encoding='utf-8'):
        v = json.loads(x)
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
for lingua, parola, etimo, radice, ident in [('gem-pro', '*kurną', 'ine-pro:*ǵr̥h₂nóm', '*ǵerh₂-', None),
                                              ('la', 'iacto', 'la:iaciō', '*(H)yeh₁-', None), ('la', 'sequester', 'la:secus', '*sekʷ-', 'follow'),
                                              ('la', 'Musa', 'grc:Μοῦσα', '*men-', 'think')]:
    le, te = etimo.split(':', 1)
    imp.voce({'w': parola, 't': f'From {te}.', 'tpl': [{'n': 'der', 'a': {'1': lingua, '2': le, '3': te}, 'e': te},
                                                       {'n': 'root', 'a': {'1': lingua, '2': 'ine-pro', '3': radice, **({'id': ident} if ident else {})}, 'e': ''}]},
             lingua_voce=lingua, parola=parola)
for passo in ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
              'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative'):
    getattr(imp, passo)()
def catena(c, w):
    k, cam = imp.chiave_di(c, w), []
    while k and k not in cam:
        cam.append(k)
        acc_k = next((h['chiave'] for h in imp.ipotesi.values() if h['esito'] == k and h['stato'] == 'accolta'), None)
        k = next((r['etimo'] for r in imp.relazioni if r['ipotesi'] == acc_k and r['ordine'] == 1), None)
    return [imp.lessemi[x]['lemma'] + ('@' + imp.lessemi[x]['ident'] if imp.lessemi[x].get('ident') else '') for x in cam]
def etichette(c, w):
    return sorted((h['etichetta'], h['stato']) for h in imp.ipotesi.values() if h['esito'] == imp.chiave_di(c, w))
for (c, w), attesa in {('gem-pro', '*kurną'): ['kurną', 'ǵr̥h₂nóm', 'ǵerh₂-'], ('la', 'iacto'): ['iacto', 'iacio', '(H)yeh₁-'],
                       ('itc-pro', '*ajjō'): ['ajjō', 'h₁eǵ-'], ('la', 'sequester'): ['sequester', 'secus', 'sekʷ-@follow'],
                       ('la', 'Musa'): ['Musa', 'Μοῦσα', 'men-@think'], ('grc', 'Ἄτλας'): ['Ἄτλας', 'telh₂-@bear'],
                       ('la', 'celo'): ['celo', 'ḱel-@cover'], ('la', 'tolero'): ['tolero', 'telh₂-@bear'],
                       ('la', 'clamo'): ['clamo', 'klām-', 'kl̥h₁m-', 'kelh₁-'], ('la', 'umeo'): ['umeo', 'ūmo-', 'wegʷ-'],
                       ('la', 'ciconia'): ['ciconia', 'kikōniā', 'kekoh₂n-', 'keh₂n-'],
                       ('itc-pro', '*arkeō'): ['arkeō', 'h₂ork-éye-ti', 'h₂erk-']}.items():
    assert catena(c, w) == attesa, (w, catena(c, w))
# la radice della prima teoria scritta a parole: la seconda resta alternativa, e nessuna «origine ignota» accanto
assert etichette('la', 'iacio') == [('Wiktionary (altra ipotesi 1)', 'alternativa'), ('Wiktionary (radice dichiarata)', 'accolta')], etichette('la', 'iacio')
assert etichette('itc-pro', '*ajjō') == [('Wiktionary (altra ipotesi 1)', 'alternativa'), ('Wiktionary (radice dichiarata)', 'accolta')], etichette('itc-pro', '*ajjō')
# la proposta che coincide con la radice dichiarata è accolta (certezza ≤ 2), l'altra resta alternativa, l'«origine ignota» se ne va
assert etichette('la', 'secus') == [('Wiktionary (altra ipotesi 1)', 'accolta'), ('Wiktionary (altra ipotesi 2)', 'alternativa')], etichette('la', 'secus')
assert all(h['confidenza'] <= 2 for h in imp.ipotesi.values() if h['esito'] in (imp.chiave_di('la', 'secus'), imp.chiave_di('grc', 'Μοῦσα'))
           and h['stato'] == 'accolta')
assert etichette('ine-pro', '*ǵr̥h₂nóm') == [('Wiktionary', 'accolta')], etichette('ine-pro', '*ǵr̥h₂nóm')
# nei cicli cade l'arco più debole: un'alternativa (stûken < stûke) e non l'accolta certa; un'accolta che resta senza archi
# torna ignota e la radice dichiarata prende il suo posto (alucinor, mitrężyć)
imp = Importatore()
imp.voce({'w': 'stûke', 't': 'From Proto-West Germanic *stūkō.', 'tpl': [{'n': 'inh', 'a': {'1': 'gml', '2': 'gmw-pro', '3': '*stūkō'}, 'e': 'Proto-West Germanic *stūkō'}]}, lingua_voce='gml')
imp.voce({'w': 'stûken', 't': 'From stûke.', 'tpl': [{'n': 'der', 'a': {'1': 'gml', '2': 'gml', '3': 'stûke'}, 'e': 'stûke'}]}, lingua_voce='gml')
imp.ipotesi['x#alt'] = {'chiave': 'x#alt', 'esito': imp.lessema('gml', 'stûke'), 'stato': 'alternativa', 'confidenza': 2, 'origine': 'etimo',
                        'etichetta': 'Wiktionary (altra ipotesi 1)', 'nota': None}
imp.relazioni.append({'chiave': 'x#alt#0', 'ipotesi': 'x#alt', 'etimo': imp.lessema('gml', 'stûken'), 'esito': imp.lessema('gml', 'stûke'),
                      'tipo': 'generico', 'ordine': 1, 'affisso': None, 'conf': 2, 'forma': None})
imp.voce({'w': 'alucinor', 't': 'From Ancient Greek ἀλύω, perhaps.', 'tpl': [{'n': 'der', 'a': {'1': 'la', '2': 'grc', '3': 'ἀλύω'}, 'e': 'Ancient Greek ἀλύω'}]}, lingua_voce='la')
imp.voce({'w': 'ἀλύω', 't': 'From Latin alucinor.', 'tpl': [{'n': 'der', 'a': {'1': 'grc', '2': 'la', '3': 'alucinor'}, 'e': 'Latin alucinor'}]}, lingua_voce='grc')
imp.radici.add((imp.lessema('la', 'alucinor'), imp.lessema('ine-pro', '*h₂elh₂-')))
imp.accogli_principali()
imp.togli_cicli()
assert [(imp.lessemi[r['etimo']]['lemma'], imp.lessemi[r['esito']]['lemma']) for r in imp.relazioni if r['esito'].startswith('enwikt:gml')] == \
    [('stūkō', 'stûke'), ('stûke', 'stûken')], imp.relazioni
imp.chiudi_su_radici()
assert etichette('la', 'alucinor') == [('Wiktionary (radice dichiarata)', 'accolta')] or \
    etichette('grc', 'ἀλύω') == [('Wiktionary (radice dichiarata)', 'accolta')] and catena('la', 'alucinor') == ['alucinor', 'ἀλύω', 'h₂elh₂-'], \
    (etichette('la', 'alucinor'), etichette('grc', 'ἀλύω'), catena('la', 'alucinor'))
# due pagine che si citano a vicenda (goccia «from gocciare or from a Vulgar Latin *guttia», gocciare «from goccia + -are»): cade
# l'arco della più incerta, che prende l'altra ipotesi della sua pagina, in qualunque ordine si leggano. Prima goccia restava sotto
# gocciare, e gocciare senza etimo (frette e fretter); lambrisser restava senza archi, con la sua alternativa accanto
def _a_vicenda(incerta, prima, altra, certa, a_rovescio):
    """Le etimologie accolte di due voci: incerta «from prima or from altra», certa «from incerta»."""
    imp = Importatore()
    voci = [{'w': incerta, 't': f'From {prima} or from {altra[1]}.', 'tpl': [
                {'n': 'der', 'a': {'1': 'it', '2': 'it', '3': prima, 'prima': '1'}, 'e': prima},
                {'n': 'der', 'a': {'1': 'it', '2': altra[0], '3': altra[1], 'altra': '1'}, 'e': altra[1]}]},
            {'w': certa, 't': f'From {incerta}.', 'tpl': [{'n': 'der', 'a': {'1': 'it', '2': 'it', '3': incerta}, 'e': incerta}]}]
    for v in voci[::-1] if a_rovescio else voci:
        imp.voce(v, lingua_voce='it')
    for passo in ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative'):
        getattr(imp, passo)()
    return {imp.lessemi[h['esito']]['lemma']: (h['confidenza'], [imp.lessemi[r['etimo']]['lemma'] for r in imp.relazioni if r['ipotesi'] == h['chiave']])
            for h in imp.ipotesi.values() if h['stato'] == 'accolta'}, [h['chiave'] for h in imp.ipotesi.values() if h['stato'] != 'accolta']
for _rovescio in (False, True):
    assert _a_vicenda('goccia', 'gocciare', ('la-vul', '*guttia'), 'gocciare', _rovescio) == \
        ({'goccia': (2, ['guttia']), 'gocciare': (3, ['goccia'])}, []), _a_vicenda('goccia', 'gocciare', ('la-vul', '*guttia'), 'gocciare', _rovescio)
    # senza un ciclo la prima ipotesi resta accolta e l'altra un'alternativa
    assert _a_vicenda('colmare', 'colmo', ('la', 'cumulo'), 'colmata', _rovescio) == \
        ({'colmare': (2, ['colmo']), 'colmata': (3, ['colmare'])}, ['enwikt:it:colmare#wikt-o1'])
# alla stessa certezza degli archi cade quello che nessuna pagina dichiara (uitbouwen, forma di uitbouw, contro la pagina di uitbouw)
imp = Importatore()
_ub, _ubn = imp.lessema('nl', 'uitbouw'), imp.lessema('nl', 'uitbouwen')
for _e, _o, _c, _nota in ((_ubn, _ub, 3, None), (_ub, _ubn, 2, 'Deverbal from uitbouwen or from uit + bouw.')):
    imp.ipotesi[_e] = {'chiave': _e + '#wikt', 'esito': _e, 'stato': 'accolta', 'confidenza': _c, 'origine': 'etimo', 'etichetta': 'Wiktionary', 'nota': _nota}
    imp.relazioni.append({'chiave': _e + '#wikt#0', 'ipotesi': _e + '#wikt', 'etimo': _o, 'esito': _e, 'tipo': 'generico', 'ordine': 1, 'affisso': None,
                          'conf': 2, 'forma': None})
imp.togli_cicli()
assert [(r['esito'], r['etimo']) for r in imp.relazioni] == [(_ub, _ubn)], imp.relazioni
# «<id:?>» non è un identificativo; le forme in «-» delle protolingue figlie e i temi nominali PIE non sono radici
from wiktionary import forma_ricostruita
assert imp.lessema('ine-pro', '*seyb-', ident='?') == imp.lessema('ine-pro', '*seyb-')
assert forma_ricostruita(imp.lessemi[imp.lessema('itc-pro', '*klām-')]) is None
assert forma_ricostruita(imp.lessemi[imp.lessema('ine-pro', '*kʷolso-')]) is None
assert forma_ricostruita(imp.lessemi[imp.lessema('ine-pro', '*bʰer-')]) == 'radice'
assert forma_ricostruita(imp.lessemi[imp.lessema('ine-pro', '*meh₂-tu-')]) == 'tema'
print('banco dell\'incertezza: le catene del quarto giro arrivano alla radice')
# il quinto giro tra più pagine, con i passi di main(): le forme della via ricevono l'etimo con certezza ≤ 2 (kommandeer
# < commanderen, σαπούνιον < sapo, schēre < sker, Pakt < pactus, outch < autsch), le proposte su un anello lontano sono
# alternative di quell'anello accanto all'etimo della sua pagina (clambren, bony, cleyy, absurdite), l'«or» che riguarda la
# parola non diventa l'etimo dell'anello (quitāre non viene da quietus, firma non da feorm, houppelande non da pullus, mergus
# non da *merguliōnem), nessun etimo doppio (ombrage, kisil), ἀλύω senza etimo e alucinor < ἀλύω; le catene di cimds e
# *mōraz arrivano alla radice dichiarata
# le pagine del quinto giro sono le righe del banco dalla 250ª alla 300ª (quelle dopo sono della revisione, qui sotto)
QUINTO = OrderedDict.fromkeys((json.loads(l)['lang_code'], json.loads(l)['word'])
                              for l in open('esempio/incertezza_veri.jsonl', encoding='utf-8').readlines()[249:300])
imp = Importatore()
for lingua, parola in QUINTO:
    righe = gruppi[(lingua, parola)]
    open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(''.join(righe))
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                   stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
    for x in open(f'{tmp}/out.jsonl', encoding='utf-8'):
        v = json.loads(x)
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
for passo in ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
              'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative'):
    getattr(imp, passo)()
def accolta_di(c, w):
    return [(e, conf) for stato, _, archi in ipotesi_di(c, w) if stato == 'accolta' for e, conf in archi]
def alternative_di(c, w):
    return [e for stato, _, archi in ipotesi_di(c, w) if stato != 'accolta' for e, _ in archi]
for c, w, etimo in [('af', 'kommandeer', 'commanderen'), ('gkm', 'σαπούνιον', 'sapo'), ('gml', 'schēre', 'sker'),
                    ('de', 'Pakt', 'pactus'), ('pdc', 'outch', 'autsch')]:
    assert [e for e, _ in accolta_di(c, w)] == [etimo] and all(conf <= 2 for _, conf in accolta_di(c, w)), (w, ipotesi_di(c, w))
assert [e for e, _ in accolta_di('es', 'cornizo')] == ['corniceus'], ipotesi_di('es', 'cornizo')
for c, w, etimo, proposta in [('enm', 'clambren', 'klambra', 'clambrian'), ('enm', 'bony', 'bugne', 'bugnon'),
                              ('enm', 'cleyy', 'cley', 'clæig'), ('enm', 'absurdite', 'absurdité', 'absurditas')]:
    assert [e for e, _ in accolta_di(c, w)] == [etimo] and proposta in alternative_di(c, w), (w, ipotesi_di(c, w))
assert [e for e, _ in accolta_di('ang', '*clambrian')] == ['klambrōną'], ipotesi_di('ang', '*clambrian')
for c, w, sbagliato in [('la', 'quitare', 'quietus'), ('la', 'firma', 'feorm'), ('fro', 'houppelande', 'pullus'),
                        ('la', 'mergus', 'mergulionem'), ('gem-pro', '*ferhwō', 'firmus')]:
    assert all(sbagliato not in [e for e, _ in archi] for _, _, archi in ipotesi_di(c, w)), (w, ipotesi_di(c, w))
for c, w in [('frm', 'ombrage'), ('fro', 'ombrage'), ('goh', 'kisil'), ('fr', 'ombrage')]:
    _e = [e for _, _, archi in ipotesi_di(c, w) for e, _ in archi]
    assert len(_e) == len(set(_e)), (w, ipotesi_di(c, w))
assert not ipotesi_di('grc', 'ἀλύω') and [e for e, _ in accolta_di('la', 'alucinor')] == ['ἀλύω'], (ipotesi_di('grc', 'ἀλύω'), ipotesi_di('la', 'alucinor'))
assert catena('lv', 'cimds') == ['cimds', 'kimdas', 'kimti', 'kim-', 'kem-'], catena('lv', 'cimds')
assert catena('gem-pro', '*mōraz') == ['mōraz', 'mari', 'mer-@sea'], catena('gem-pro', '*mōraz')
print('banco dell\'incertezza: le catene del quinto giro (le letture del testo) come le vogliono i giudizi')
# la revisione del quarto giro, con le pagine vere (righe del banco dalla 301ª in poi) e i passi di main(). Le catene tra
# più pagine arrivano alla radice dichiarata (रजत < *h₂ŕ̥ǵn̥tom < *h₂erǵ-@white, S1; maidid e mí- alla radice precisa, S7;
# collum, vallum e novitas oltre i temi, S5 e S2; *skurtaz oltre *(s)kerdʰ-, che {{etymon}} dice incerto). Le regole nuove
# non toccano quello che non dicono: «further etymology uncertain, but possibly from *kruftaz» prosegue la catena (croft);
# «Perhaps related to *bʰelǵʰ-», un'antenata, è un etimo (fulcio); «Or formed directly …, either: * combre …; or * cumulus»
# sono due ipotesi sulla parola (ingombro); dopo un punto e virgola l'«or» riguarda la parola (cop); «One derives it from …
# Other theories …» non sceglie la prima (lai); «Alternatively analyzable as» resta un'alternativa accanto al composto
# lontano (उपहार); «via a Proto-Brythonic *tost» non fa ereditare il brittonico dal latino; «A + B, or possibly from C»
# abbassa la principale a 2 (undos, ntsingu); se tutte le teorie arrivano alla radice dichiarata vale la radice comune,
# senza sceglierne una (accubito, con cubito e cubitum di prova), se nessuna ci arriva nessuna scelta (iuxta)
REVISIONE = list(OrderedDict.fromkeys((json.loads(l)['lang_code'], json.loads(l)['word'])
                                      for l in open('esempio/incertezza_veri.jsonl', encoding='utf-8').readlines()[300:]))
imp = Importatore()
for lingua, parola in REVISIONE + [('ine-pro', 'h₂ŕ̥ǵn̥tom'), ('ine-pro', 'néwos'), ('en', 'croft'), ('enm', 'croft'), ('ang', 'croft'),
                                    ('la', 'accubito')]:
    open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(''.join(gruppi[(lingua, parola)]))
    subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                   stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
    for x in open(f'{tmp}/out.jsonl', encoding='utf-8'):
        v = json.loads(x)
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
for _l, _w, _t, _tpl in [
        ('la', 'cubo', 'From Proto-Indo-European *ḱewb-.', [{'n': 'der', 'a': {'1': 'la', '2': 'ine-pro', '3': '*ḱewb-'}, 'e': 'Proto-Indo-European *ḱewb-'}]),
        ('la', 'cubito', 'From cubō + -itō.', [{'n': 'af', 'a': {'1': 'la', '2': 'cubō', '3': '-itō'}, 'e': 'cubō + -itō'}]),
        ('la', 'cubitum', 'From cubō.', [{'n': 'der', 'a': {'1': 'la', '2': 'la', '3': 'cubō'}, 'e': 'cubō'}]),
        ('rup', 'undos', 'From undã + -os, or possibly from Latin undōsus.',
         [{'n': 'suffix', 'a': {'1': 'rup', '2': 'undã', '3': '-os'}, 'e': 'undã + -os'}, {'n': 'der', 'a': {'1': 'rup', '2': 'la', '3': 'undōsus'}, 'e': 'Latin undōsus'}]),
        ('rup', 'ntsingu', 'From n- + tsingu or possibly from Latin incingō.',
         [{'n': 'prefix', 'a': {'1': 'rup', '2': 'n-', '3': 'tsingu'}, 'e': 'n- + tsingu'}, {'n': 'der', 'a': {'1': 'rup', '2': 'la', '3': 'incingō'}, 'e': 'Latin incingō'}])]:
    imp.voce({'w': _w, 't': _t, 'tpl': _tpl}, lingua_voce=_l, parola=_w)
for passo in ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
              'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative'):
    getattr(imp, passo)()
for (c, w), attesa in {('hi', 'रजत'): ['रजत', 'रजत', 'h₂ŕ̥ǵn̥tom', 'h₂erǵ-@white'], ('sga', 'maidid'): ['maidid', 'madyeti', 'meh₂d-@wet'],
                       ('ga', 'mí-'): ['mí-', 'mí-', 'mey-@change'], ('gem-pro', '*skurtaz'): ['skurtaz', '(s)kerdʰ-', '(s)ker-@cut'],
                       ('en', 'collum'): ['collum', 'collum', 'kʷolsom', 'kʷolso-', 'kʷel-'],
                       ('en', 'vallum'): ['vallum', 'vallum', 'walso-', 'uh₂lso-', 'welH-'],
                       ('la', 'novitas'): ['novitas', 'néwoteh₂ts', 'néwos', 'nu', 'new-@new'],
                       ('en', 'croft'): ['croft', 'croft', 'croft', 'kruftaz', 'grewb-'], ('la', 'accubito'): ['accubito', 'ḱewb-'],
                       ('la', 'fulcio'): ['fulcio', 'bʰelǵʰ-'], ('sa', 'उपहार'): ['उपहार', 'उपहृ']}.items():
    assert catena(c, w) == attesa, (w, catena(c, w), ipotesi_di(c, w))
assert accolta_di('ine-pro', '*(s)kerdʰ-') == [('(s)ker-', 1)], ipotesi_di('ine-pro', '*(s)kerdʰ-')
assert accolta_di('la', 'fulcio') == [('bʰelǵʰ-', 1)], ipotesi_di('la', 'fulcio')
assert ipotesi_di('ang', 'croft') == [('accolta', 2, [('kruftaz', 2)])] and not alternative_di('en', 'croft'), ipotesi_di('en', 'croft')
assert accolta_di('it', 'ingombro') == [('ingombrare', 3)] and {'combre', 'cumulus'} <= set(alternative_di('it', 'ingombro')) \
    and not ipotesi_di('it', 'ingombrare'), (ipotesi_di('it', 'ingombro'), ipotesi_di('it', 'ingombrare'))
assert {'caper', 'kapen'} <= set(alternative_di('en', 'cop')) and not ipotesi_di('enm', '*coppen')[1:], (ipotesi_di('en', 'cop'), ipotesi_di('enm', '*coppen'))
assert not accolta_di('ro', 'lai') and {'ljaj', 'galla'} <= set(alternative_di('ro', 'lai')), ipotesi_di('ro', 'lai')
assert alternative_di('sa', 'उपहार') == ['हार'], ipotesi_di('sa', 'उपहार')
assert ipotesi_di('cel-bry-pro', '*tost') == [('accolta', 2, [('tostus', 2)])] and \
    all(r['tipo'] != 'eredita' for r in imp.relazioni if r['esito'] == imp.chiave_di('cel-bry-pro', '*tost')), ipotesi_di('cel-bry-pro', '*tost')
for w, base, altra in [('undos', 'undã', 'undosus'), ('ntsingu', 'tsingu', 'incingo')]:
    _a = [(s_, c_) for s_, c_, archi in ipotesi_di('rup', w) if s_ == 'accolta']
    assert _a == [('accolta', 2)] and [e for e, _ in accolta_di('rup', w)] == [base] and altra in alternative_di('rup', w), ipotesi_di('rup', w)
assert {'cubito', 'cubitum'} <= set(alternative_di('la', 'accubito')), ipotesi_di('la', 'accubito')
assert not accolta_di('la', 'iuxta') and {'jougestos', 'jugistos'} <= set(alternative_di('la', 'iuxta')), ipotesi_di('la', 'iuxta')
assert imp.stat['radici_comuni_a_tutte_le_teorie'] == 1 and imp.stat['radici_fuori_dalle_teorie'] == 1, dict(imp.stat)
print('banco dell\'incertezza: la revisione del quarto giro, catene e regole ai margini come le vogliono i giudizi')
# le regole dell'incertezza ai margini: una forma ricostruita a inizio riga non è una voce di elenco, l'ultima proposta
# finisce con il suo capoverso, una forma «earlier» che non è la parola non ferma il composto lontano, e un elemento che la
# principale nomina solo per un confronto non è comune alle ipotesi
from wiktionary import SEGNO_LISTA, voci_proposte, spiega_un_etimo_lontano
assert not SEGNO_LISTA.search('one form\n*dwi- is the root') and SEGNO_LISTA.search('several:\n*From *dwi-')
assert voci_proposte('Unknown. Proposals:\n* from *a-.\n* from *b-.\nLess likely from *c-, also unlikely.', 0) == \
    ['from *a-.', 'from *b-.'], voci_proposte('Unknown. Proposals:\n* from *a-.\n* from *b-.\nLess likely from *c-.', 0)
t = "Attested earlier in sailors' slang, from Latin fooarius, from foo + bar."
assert spiega_un_etimo_lontano(t, t.index('foo +')), 'earlier che non nomina una forma più antica della parola'
t = 'From earlier Feldweibel, a compound of Feld + Weibel.'
assert not spiega_un_etimo_lontano(t, t.index('Feld +')), 'la forma più antica della parola'
imp_c = Importatore()
imp_c.voce({'w': 'boterwerk', 'l': 'nl', 't': 'Uncertain. Possibly a dialectal word, not related to boter. Alternatively perhaps from boter + werk.',
            'tpl': [{'n': 'unc', 'a': {'1': 'nl'}, 'e': 'Uncertain'}, {'n': 'af', 'a': {'1': 'nl', '2': 'boter', '3': 'werk'}, 'e': 'boter + werk'}]},
           lingua_voce='nl', parola='boterwerk')
assert imp_c.stat['alternative_seconda_ipotesi_esplicita'] == 1 and imp_c.stat['etimi_comuni_alle_ipotesi'] == 0, \
    f'boter è nominato dalla principale solo per negarlo: {dict(imp_c.stat)}'
PY
# le radici dichiarate dopo accogli_principali (esempio/incertezza_radici.jsonl: le righe del sesto giro dei giudizi, per
# caso, in stile Kaikki o già filtrate). Un tema o un etimo intermedio non resta senza la sua radice: vota anche il figlio
# immediato con un solo etimo (vincio, *faβros, temnō, þý), la radice che la pagina scrive dopo la cima decide (πολύς), il
# tema in cima a una teoria scelta prende la radice (*siuniz, *fanhaną), la co-forma alternativa la prende con la catena
# accolta (thonarōn), la principale scritta a parole ha la radice per ripiego (luxus²), una radice senza pagina detta
# variante della dichiarata le si lega (*terbʰ-); la cima che le parole dichiarano come radice resta cima (*ob-), il voto
# lontano di un composto resta fermo (immaterial), e la radice che non va in cima resta un'alternativa della pagina incerta.
# Dalla revisione: niente ripiego se la principale nomina un altro etimo o la pagina dice l'origine ignota (luxus, fulmen), la
# radice scritta dopo la cima in un confronto non ribalta la maggioranza (*kwikwaz), un altro etimo non è una co-forma (baillier)
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from collections import OrderedDict, defaultdict, Counter
from wiktionary import Importatore
tmp = tempfile.mkdtemp()
casi = OrderedDict()
for l in open('esempio/incertezza_radici.jsonl', encoding='utf-8'):
    x = json.loads(l)
    casi.setdefault(x['caso'], []).append(x)
PASSI = ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
         'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative')
imps = {}
for caso, righe in casi.items():
    imp = Importatore()
    per_lingua = OrderedDict()
    for x in righe:
        if 'kaikki' in x:
            per_lingua.setdefault(x['kaikki']['lang_code'], []).append(json.dumps(x['kaikki'], ensure_ascii=False) + '\n')
    for lingua, rr in per_lingua.items():
        open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(''.join(rr))
        subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                       stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
        for y in open(f'{tmp}/out.jsonl', encoding='utf-8'):
            v = json.loads(y)
            imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
    for x in righe:
        if 'voce' in x:
            imp.voce(x['voce'], lingua_voce=x['voce']['l'], parola=x['voce']['w'])
    for passo in PASSI:
        getattr(imp, passo)()
    imps[caso] = imp
def ipotesi(caso, c, w):
    imp = imps[caso]
    k = imp.chiave_di(c, w)
    return sorted((h['stato'], h['confidenza'], h['etichetta'],
                   [imp.lessemi[r['etimo']]['lemma'] + ('@' + imp.lessemi[r['etimo']]['ident'] if imp.lessemi[r['etimo']].get('ident') else '')
                    for r in imp.relazioni if r['ipotesi'] == h['chiave']])
                  for h in imp.ipotesi.values() if h['esito'] == k)
def accolta(caso, c, w):
    return [(conf, e) for s, conf, _, e in ipotesi(caso, c, w) if s == 'accolta']
def alternative(caso, c, w):
    return [x for s, _, _, e in ipotesi(caso, c, w) if s != 'accolta' for x in e]
# la cima si lega alla radice che il figlio immediato dichiara (un solo etimo, non un composto), anche se è grande
assert accolta('vincio', 'ine-pro', '*wi-n-k-') == [(2, ['weyk-@curve'])], ipotesi('vincio', 'ine-pro', '*wi-n-k-')
assert accolta('terrestrial', 'enm', 'terrestrialle') == [(2, ['ters-'])], ipotesi('terrestrial', 'enm', 'terrestrialle')
for caso, c, w, r in [('faber', 'ine-pro', '*dʰh₂bʰ-ró-s', 'dʰh₂ebʰ-'), ('temno', 'ine-pro', '*tm̥-ne-h₁-ti', 'temh₁-'),
                      ('thy', 'gem-pro', '*þiwī', 'tekʷ-')]:
    assert accolta(caso, c, w) == [(2, [r])], (w, ipotesi(caso, c, w))
assert accolta('faber', 'la', 'faber') == [(1, ['faβros'])], ipotesi('faber', 'la', 'faber')
# la radice che la pagina scrive dopo la cima decide tra due radici dichiarate (πολύς: «*polh₁ús …, of the root *pleh₁-»)
assert accolta('polus', 'ine-pro', '*polh₁ús') == [(2, ['pleh₁-'])], ipotesi('polus', 'ine-pro', '*polh₁ús')
# il voto lontano di un composto resta fermo (immaterial per *méh₂tēr)
assert not ipotesi('neg', 'ine-pro', '*méh₂tēr'), ipotesi('neg', 'ine-pro', '*méh₂tēr')
# una cima che le parole dichiarano come radice è una cima: *ob- non prende la radice di *odolěti
assert not ipotesi('ob', 'sla-pro', '*ob-'), ipotesi('ob', 'sla-pro', '*ob-')
# il tema in cima alla teoria scelta prende la radice dichiarata (*siuniz < *sekʷ-ní- < *sekʷ-@see), e l'origine ignota se ne va
assert accolta('siuniz', 'gem-pro', '*siuniz') == [(2, ['sekʷ-ní-'])] and accolta('siuniz', 'ine-pro', '*sekʷ-ní-') == [(2, ['sekʷ-@see'])], \
    (ipotesi('siuniz', 'gem-pro', '*siuniz'), ipotesi('siuniz', 'ine-pro', '*sekʷ-ní-'))
assert ipotesi('fanhaną', 'gem-pro', '*fanhaną') == [('accolta', 2, 'Wiktionary (altra ipotesi 1)', ['ph₂-né-ḱ-'])] and \
    accolta('fanhaną', 'ine-pro', '*ph₂-né-ḱ-') == [(2, ['peh₂ḱ-'])], ipotesi('fanhaną', 'gem-pro', '*fanhaną')
# la co-forma rimasta alternativa prende la radice che la catena accolta raggiunge
assert accolta('donern', 'goh', 'thonarōn') == [(2, ['(s)tenh₂-'])] and alternative('donern', 'gmh', 'donern') == ['thonarōn'], \
    (ipotesi('donern', 'goh', 'thonarōn'), ipotesi('donern', 'gmh', 'donern'))
# la principale scritta a parole («Disputed. …»): la radice dichiarata è il suo ripiego, l'altra teoria resta alternativa
assert accolta('luxus', 'la', 'luxus:2') == [(2, ['lewg-'])] and alternative('luxus', 'la', 'luxus:2') == ['dluk-s-u-'], ipotesi('luxus', 'la', 'luxus:2')
# la radice senza pagina che il testo dice variante della radice dichiarata (*terbʰ-, «a variant of *terp-») le si lega
assert ipotesi('terba', 'ine-pro', '*terbʰ-') == [('accolta', 2, 'Wiktionary (variante dichiarata)', ['terp-'])], ipotesi('terba', 'ine-pro', '*terbʰ-')
# la radice dichiarata che non va in cima resta un'alternativa della pagina incerta che la nomina o la dichiara, con la sua
# certezza; l'accolta resta (λάσιος, fulcio, *dungō, veratrum con «or», *yantus dal testo di ét, نغمة, pullus, cheirar)
for caso, c, w, acc_, alt_ in [('lasios', 'grc', 'λάσιος', (2, ['welH-']), 'h₂welh₁-'), ('lasios', 'la', 'fulcio', (1, ['bʰelǵʰ-']), 'bʰelǵ-'),
                               ('costruiti', 'gem-pro', '*dungō', (1, ['dʰḿ̥ǵʰ-']), 'dʰengʰ-'),
                               ('costruiti', 'la', 'veratrum', (1, ['vere', 'ater']), 'wreyt-'),
                               ('yantus', 'cel-pro', '*yantus', (1, ['yet-']), 'yeh₂-'), ('reali', 'ar', 'نغمة', (1, ['ܢܥܡܐ']), 'ن غ م'),
                               ('cheirar', 'roa-opt', 'cheirar', (2, ['flagro']), 'bʰreHg-')]:
    assert accolta(caso, c, w) == [acc_] and alt_ in alternative(caso, c, w) and \
        all(conf <= acc_[0] for s, conf, _, _ in ipotesi(caso, c, w) if s != 'accolta'), (w, ipotesi(caso, c, w))
# pullus, «Disputed; two etymologies are plausible: * …»: le due teorie alla pari (PROPOSTE), nessuna accolta; *peh₂w-
# resta un'alternativa, e *pelh₂- va in cima alla prima teoria (*polnos < *polH-on- < *pelh₂-)
assert not [e for s, _, _, e in ipotesi('reali', 'la', 'pullus') if s == 'accolta' and e] \
    and {'polnos', 'peh₂w-'} <= set(alternative('reali', 'la', 'pullus')) \
    and accolta('reali', 'ine-pro', '*polH-on-') == [(2, ['pelh₂-'])], (ipotesi('reali', 'la', 'pullus'), ipotesi('reali', 'ine-pro', '*polH-on-'))
assert accolta('costruiti', 'itc-pro', '*tawe-') == [(2, ['tewh₂-'])], ipotesi('costruiti', 'itc-pro', '*tawe-')
# la teoria alternativa che si ferma su una forma con la forma della radice la prende lì (*h₁worseye- < *h₁wers-)
assert accolta('reali', 'ine-pro', '*h₁worseye-') == [(2, ['h₁wers-'])], ipotesi('reali', 'ine-pro', '*h₁worseye-')
# (revisione) il ripiego della principale scritta a parole non vale se la principale nomina un altro etimo (*bʰeh₂-), né se
# la pagina comincia con l'origine ignota (fulmen): la radice resta un'alternativa, l'accolta resta quella della pagina
assert accolta('luxus_altro', 'la', 'luxus') == [(1, [])] and 'dluk-s-u-' in alternative('luxus_altro', 'la', 'luxus'), \
    ipotesi('luxus_altro', 'la', 'luxus')
assert accolta('fulmen', 'la', 'fulmen') == [(1, [])] and '𐌚𐌖𐌋𐌌𐌀' in alternative('fulmen', 'la', 'fulmen'), ipotesi('fulmen', 'la', 'fulmen')
# la radice scritta dopo la cima in un confronto («Compare Latin vīvus, from *gʷeyh₃-») non ribalta la maggioranza
assert accolta('kwikwaz', 'gem-pro', '*kwikwaz') == [(2, ['kʷek-'])], ipotesi('kwikwaz', 'gem-pro', '*kwikwaz')
# un altro etimo della stessa lingua votato da un'altra pagina non è una co-forma: fro:baillier resta senza *bʰer-
assert not ipotesi('baillier', 'fro', 'baillier') and 'baillier' in alternative('baillier', 'enm', 'baren'), \
    (ipotesi('baillier', 'fro', 'baillier'), ipotesi('baillier', 'enm', 'baren'))
st = sum((i.stat for i in imps.values()), Counter())
assert st['radici_ripiego_negato_da_un_altro_etimo'] == 1 and st['radici_ripiego_negato_origine_ignota'] == 1 \
    and st['alternative_non_co_forme_senza_radice'] == 1, dict(st)
print(f'banco dell\'incertezza: le radici dichiarate di chiudi_su_radici, {len(imps)} casi come li vogliono i giudizi')
PY
# le forme intermedie senza pagina (esempio/incertezza_intermedi.jsonl: le righe del sesto giro dei giudizi, in stile
# Kaikki). A pari voti e pari certezza non decide più l'ordine alfabetico delle chiavi: vince la locuzione che contiene
# l'altro candidato (Aquamarin < aqua marina), poi il primo votato, e l'accolta scende a certezza 2 con l'altro accanto
# (dum:boeye, dum:dōre, dum:-esse, *dinám, in tutti e due gli ordini di lettura); il più vicino si riconosce anche sulla
# forma generica (*aksis < *h₂eḱs-i-s < *h₂eḱs-@axle, *bʰáwHati < *bʰéwH-e-ti); un affisso non è l'etimo intero di una
# parola (itc-ola:plēbēs < *-dʰw-); un calco semantico non taglia l'arco che chiude il ciclo (nawba), e l'intermedio
# svuotato da un ciclo prende il voto che segue (dum:rāsen < rasa)
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from collections import OrderedDict
from wiktionary import Importatore
tmp = tempfile.mkdtemp()
casi = OrderedDict()
for l in open('esempio/incertezza_intermedi.jsonl', encoding='utf-8'):
    x = json.loads(l)
    casi.setdefault(x['caso'], []).append(x['kaikki'])
PASSI = ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
         'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative')
imps = {}
for caso, righe in casi.items():
    imp = Importatore()
    for x in righe:
        lingua = x['lang_code']
        open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(json.dumps(x, ensure_ascii=False) + '\n')
        subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                       stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
        for y in open(f'{tmp}/out.jsonl', encoding='utf-8'):
            v = json.loads(y)
            imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
    for passo in PASSI:
        getattr(imp, passo)()
    imps[caso] = imp
def nome(imp, k):
    l = imp.lessemi[k]
    return ('*' if l['ricostruito'] else '') + l['lemma'] + ('@' + l['ident'] if l.get('ident') else '')
def ipotesi(caso, c, w):
    imp = imps[caso]
    k = imp.chiave_di(c, w)
    return sorted((h['stato'], h['confidenza'], [nome(imp, r['etimo']) for r in imp.relazioni if r['ipotesi'] == h['chiave']])
                  for h in imp.ipotesi.values() if h['esito'] == k)
def accolta(caso, c, w):
    return [(conf, e) for s, conf, e in ipotesi(caso, c, w) if s == 'accolta']
def alternative(caso, c, w):
    return sorted(x for s, _, e in ipotesi(caso, c, w) if s != 'accolta' for x in e)
# un pareggio vero: il primo votato, a certezza 2, e l'altro accanto, in tutti e due gli ordini di lettura
for caso, c, w, primo, altro in [('boeye', 'dum', 'boeye', 'boue', 'boie'), ('boeye_rov', 'dum', 'boeye', 'boie', 'boue'),
                                 ('door', 'dum', 'dōre', 'thuro', 'duri'), ('esse', 'dum', '-esse', '-esse', '-esse'),
                                 ('esse_rov', 'dum', '-esse', '-esse', '-esse'), ('din', 'iir-pro', '*dinám', '*dyew-', '*di-nó-')]:
    assert accolta(caso, c, w) == [(2, [primo])] and alternative(caso, c, w) == [altro], (caso, ipotesi(caso, c, w))
k_esse = {caso: imps[caso].lessemi[next(r['etimo'] for r in imps[caso].relazioni if r['ipotesi'] == imps[caso].chiave_di('dum', '-esse') + '#wikt')]['lingua']
          for caso in ('esse', 'esse_rov')}
assert k_esse == {'esse': 'fro', 'esse_rov': 'fro-nor'}, k_esse
# la locuzione intera vince sulla sua prima parola, senza pareggio
assert accolta('aqua', 'de', 'Aquamarin') == [(3, ['aqua marina'])] and alternative('aqua', 'de', 'Aquamarin') == ['aqua'], ipotesi('aqua', 'de', 'Aquamarin')
# il più vicino anche sulla forma generica, e il nodo generico non resta alternativa del suo discendente
for caso in ('axis', 'axis_rov'):
    assert ipotesi(caso, 'itc-pro', '*aksis') == [('accolta', 3, ['*h₂eḱs-i-s'])], (caso, ipotesi(caso, 'itc-pro', '*aksis'))
assert accolta('bhub', 'iir-pro', '*bʰáwHati') == [(3, ['*bʰéwH-e-ti'])] and '*bʰuH-' not in alternative('bhub', 'iir-pro', '*bʰáwHati'), \
    ipotesi('bhub', 'iir-pro', '*bʰáwHati')
# un affisso non è l'etimo intero di una parola: plēbēs prende la radice dichiarata
assert ipotesi('plebs', 'itc-ola', 'plebes') == [('accolta', 2, ['*pleh₁-'])], ipotesi('plebs', 'itc-ola', 'plebes')
# il calco semantico cade per primo nel ciclo: fa-cls:نوبت < ar:نوبة resta
assert accolta('nawba', 'fa-cls', 'نوبت') == [(3, ['نوبة'])] and accolta('nawba', 'ota', 'نوبت') == [(3, ['نوبت'])] \
    and not any(e for s, _, e in ipotesi('nawba', 'ar', 'نوبة') if s == 'accolta'), \
    (ipotesi('nawba', 'fa-cls', 'نوبت'), ipotesi('nawba', 'ar', 'نوبة'))
# «possibly via Serbo-Croatian пантљика, ultimately from Bavarian Bantl»: la forma «via» resta un tramite, Bantl è l'etimo di
# pántlika, e nessun ciclo con la pagina di пантљика; la radice arriva in cima
assert accolta('pantlika', 'hu', 'pántlika') == [(3, ['Bantl'])] and accolta('pantlika', 'bar', 'Bantl') == [(2, ['*bʰendʰ-'])] \
    and not ipotesi('pantlika', 'hu', 'pántlika')[1:], (ipotesi('pantlika', 'hu', 'pántlika'), ipotesi('pantlika', 'bar', 'Bantl'))
# l'intermedio svuotato da un ciclo tra due voti (dum:rāsen < gml:rāsen e gml:rāsen < dum:rāsen) prende il voto che segue,
# a certezza 2
assert accolta('rasen', 'dum', 'rāsen') == [(2, ['rasa'])] and accolta('rasen', 'gml', 'rāsen') == [(3, ['rāsen'])], \
    (ipotesi('rasen', 'dum', 'rāsen'), ipotesi('rasen', 'gml', 'rāsen'))
st = sum((i.stat for i in imps.values()), __import__('collections').Counter())
# (il segmento *-dʰw- non entra più nemmeno come voto: termine_catena lo scarta, suffissi_ricostruiti_in_catena)
assert st['intermedi_pari_voti_a_certezza_2'] == 6 and st['intermedi_scartati_affisso_per_una_parola'] + st['suffissi_ricostruiti_in_catena'] == 1 \
    and st['cicli_calchi_semantici_tolti'] == 1 and st['intermedi_al_voto_dopo_un_ciclo'] == 1, dict(st)
print(f'banco dell\'incertezza: le forme intermedie di risolvi_intermedi, {len(imps)} casi come li vogliono i giudizi')
PY
# le forme «via» di anello() (esempio/incertezza_attraverso.jsonl: le righe del settimo giro dei giudizi, in stile Kaikki).
# Il «from» dopo le forme coordinate fa della forma un anello (almud: 𐡬𐡣𐡩𐡠 < 𒉘𒈨𒌍, non < مد); un voto al contrario che
# chiuderebbe un ciclo con la pagina del candidato non vale (مد), né su una pagina letta senza un etimo (he:חמש, che
# dichiara solo la radice), e tra una lingua e la sua antenata è un'eredità, mai un prestito (*ḥamṯ-); l'etimo ereditato
# prende la forma «via» come etimo suo (prouest < provest, *efeiθ < effectus), non il prestito dotto (pacte < pactum); una
# forma «via» in una lingua antenata è l'origine (*Erīnū́s < *h₁er-, xno:bastard < bastardus); tra due lingue che non
# discendono l'una dall'altra un'eredità al contrario è un prestito (*tost < tostus); l'etimo di una forma «of obscure
# origin» è una proposta, con certezza al massimo 2 (xno:bastard < *bāst)
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from collections import OrderedDict, Counter
from wiktionary import Importatore
tmp = tempfile.mkdtemp()
casi = OrderedDict()
for l in open('esempio/incertezza_attraverso.jsonl', encoding='utf-8'):
    x = json.loads(l)
    casi.setdefault(x['caso'], []).append(x['kaikki'])
PASSI = ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
         'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative')
imps = {}
for caso, righe in casi.items():
    imp = Importatore()
    for x in righe:
        lingua = x['lang_code']
        open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(json.dumps(x, ensure_ascii=False) + '\n')
        subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                       stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
        for y in open(f'{tmp}/out.jsonl', encoding='utf-8'):
            v = json.loads(y)
            imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
    for passo in PASSI:
        getattr(imp, passo)()
    imps[caso] = imp
def nome(imp, k):
    l = imp.lessemi[k]
    return l['lingua'] + ':' + ('*' if l['ricostruito'] and not l['lemma'].startswith('*') else '') + l['lemma'] \
        + (f":{l['omografo']}" if l.get('omografo', 1) > 1 else '')
def ipotesi(caso, c, w, n=1):
    imp = imps[caso]
    k = imp.lessema(c, w, omografo=n)
    return sorted((h['stato'], h['confidenza'], [(nome(imp, r['etimo']), r['tipo']) for r in imp.relazioni if r['ipotesi'] == h['chiave']])
                  for h in imp.ipotesi.values() if h['esito'] == k)
def accolta(caso, c, w, n=1):
    return [(conf, [e for e, _ in ee]) for s, conf, ee in ipotesi(caso, c, w, n) if s == 'accolta']
def etimi(caso, c, w, n=1):
    return {e for _, _, ee in ipotesi(caso, c, w, n) for e, _ in ee}
# almud: «probably via Aramaic 𐡬𐡣𐡩𐡠 (mdyʾ) and מוֹדְיָא or Classical Syriac ܡܘܿܕܝܳܐ from Akkadian»
assert accolta('almud', 'arc', '𐡬𐡣𐡩𐡠') == [(3, ['akk:𒉘𒈨𒌍'])] and not etimi('almud', 'arc', '𐡬𐡣𐡩𐡠') & {'ar:مد', 'ar:مد:2'} \
    and accolta('almud', 'ar', 'مد', 2) == [(3, ['arc:𐡬𐡣𐡩𐡠'])], (ipotesi('almud', 'arc', '𐡬𐡣𐡩𐡠'), ipotesi('almud', 'ar', 'مد', 2))
# مد: il voto 𐡬𐡣𐡩𐡠 < مد (le pagine di almud senza «from» dopo) chiuderebbe un ciclo con la pagina di مد: niente accolta vuota
assert accolta('mudd', 'arc', '𐡬𐡣𐡩𐡠') == [(3, ['akk:𒉘𒈨𒌍'])] and 'ar:مد' not in etimi('mudd', 'arc', '𐡬𐡣𐡩𐡠') \
    and accolta('mudd', 'ar', 'مد') == [(3, ['arc:𐡬𐡣𐡩𐡠'])], ipotesi('mudd', 'arc', '𐡬𐡣𐡩𐡠')
# «From Proto-Semitic *ḥamṯ- … via Hebrew חֹמֶשׁ»: sulla pagina letta, che dichiara solo la radice, nessun voto; senza la
# pagina un'eredità, non un prestito
assert ipotesi('humsh', 'he', 'חמש') == [('accolta', 2, [('sem-pro:*ḫamš-', 'generico')])], ipotesi('humsh', 'he', 'חמש')
assert ipotesi('humsh_nuda', 'he', 'חמש') == [('accolta', 2, [('sem-pro:*ḥamṯ-', 'eredita')])], ipotesi('humsh_nuda', 'he', 'חמש')
# «From Old Danish prouest, via Middle Low German provest»: prouest < provest; «Learned borrowing from Latin pactum, via
# French pacte»: pacte < pactum
assert accolta('provst', 'gmq-oda', 'prouest') == [(2, ['gml:provest'])] and not ipotesi('provst', 'gml', 'provest'), \
    (ipotesi('provst', 'gmq-oda', 'prouest'), ipotesi('provst', 'gml', 'provest'))
assert accolta('patto', 'fr', 'pacte') == [(2, ['la:pactum'])] and not ipotesi('patto', 'la', 'pactum'), ipotesi('patto', 'fr', 'pacte')
assert accolta('effaith', 'cel-bry-pro', '*efeiθ') == [(2, ['la:effectus'])] and not ipotesi('effaith', 'la', 'effectus'), \
    (ipotesi('effaith', 'cel-bry-pro', '*efeiθ'), ipotesi('effaith', 'la', 'effectus'))
# «traditionally connected to ὀρῑ́νω via Proto-Indo-European *h₁er-, but …»: l'unica proposta, con certezza 1; la radice
# resta senza etimi
assert accolta('erinys', 'grk-pro', '*Erīnū́s') == [(1, ['ine-pro:*h₁er-'])] and not ipotesi('erinys', 'ine-pro', '*h₁er-'), \
    ipotesi('erinys', 'grk-pro', '*Erīnū́s')
# bastard: «perhaps via Medieval Latin bastardus, of obscure origin. Likely from Frankish *bāst»: xno:bastard < bastardus,
# che tiene le sue due proposte; senza il latino, *bāst è una proposta su xno:bastard
assert accolta('bastard', 'xno', 'bastard') == [(2, ['la:bastardus'])] \
    and etimi('bastard', 'la', 'bastardus') == {'frk:*bāst', 'la-vul:bastum'}, ipotesi('bastard', 'xno', 'bastard')
assert accolta('bastard_enm', 'xno', 'bastard') == [(2, ['frk:*bāst'])], ipotesi('bastard_enm', 'xno', 'bastard')
# «Perhaps from Latin tostus via a Proto-Brythonic *tost»: il brittonico prende in prestito dal latino
assert ipotesi('tost', 'cel-bry-pro', '*tost') == [('accolta', 2, [('la:tostus', 'prestito')])], ipotesi('tost', 'cel-bry-pro', '*tost')
st = sum((i.stat for i in imps.values()), Counter())
assert st['forme_via_con_il_from_dopo_le_coordinate'] == 4 and st['intermedi_scartati_ciclo_con_la_pagina'] == 1 \
    and st['intermedi_inversi_su_pagine_lette'] == 1 and st['forme_attraverso_eredita_dall_antenata'] == 2 \
    and st['forme_via_etimo_della_fase_antica'] == 2 and st['forme_via_in_una_lingua_antenata'] == 2 \
    and st['forme_attraverso_prestito_non_eredita'] == 1 and st['etimi_di_forme_ignote_a_certezza_2'] == 2 \
    and st['accolte_svuotate_dai_cicli'] == 0, dict(st)
print(f'banco dell\'incertezza: le forme «via» di anello(), {len(imps)} casi come li vogliono i giudizi')
PY
# le letture del testo in voce() (esempio/incertezza_letture.jsonl: le righe del settimo giro dei giudizi, in stile Kaikki o
# già filtrate). «related to» che fa parte della proposta è un etimo con certezza al massimo 2 («From or related to»,
# portzelky, bubă, جن; «related to … via», cote; «related to or is a negated form of», năstrușnic; «or borrowed from it»,
# cioarã; «itself from», takoj; l'unica proposta con un modello di catena, Παρνασός); un influsso non è un etimo (parlay);
# «not favored» non è una preferenza e «appears to favor» sì (οὐρανός); «or rather» preferisce l'ipotesi dopo (lóstrego);
# «or compound of» è un'altra ipotesi (мостоба); il dubbio seguito da un elenco apre le proposte (𐌿𐌻𐌱𐌰𐌽𐌳𐌿𐍃); una seconda
# radice in un'altra frase è un'altra teoria (𒌓𒋻, 𒉺𒀀𒄿); «of uncertain derivation, but perhaps from» e «{{unc}}, but
# possibly from» parlano dell'ultimo anello (sga:mall, ligroin), e il composto a metà catena è l'etimo dell'anello di prima
# (-шний); «Has been suggested» è un dubbio (*suH-); «erroneously for» non smentisce (aracanga); nella pagina di un affisso
# un etimo che è un affisso spiega l'affisso (-on); un segmento ricostruito non è un anello (plebs); l'elemento di
# un'analisi che sta dentro l'ultimo anello ne è la base (کھنڈر); un tema con la sua pagina resta l'elemento, e il nome di
# più parole si legge intero (ناوشکن, واکنش); un elemento ignoto lascia la parola d'origine ignota (Ἀντικύρα); un {{ety}}
# scritto prima del modello classico, in un'altra frase, è l'etimologia della pagina (قطف); l'origine affermata nella frase
# dopo la radice semitica resta la principale (زجاجة), e dopo la radice la catena di un'alternativa prosegue; un'origine
# discussa lascia la radice a certezza 2 (ملة); «Nominalization of» è l'etimo (Marinus); la proposta su una parola condivisa
# vale anche per la forma confrontata senza pagina (pitë, πίτα). Dalla revisione: il dubbio che apre la frase parla della
# parola (glorp, folla), un influsso a metà catena la ferma (quaint), «Related to *R2» non è un'altra teoria (barra), e le
# parti di un composto a metà catena scartato non restano voci senza archi (-чьнии con la sua pagina)
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from collections import OrderedDict, Counter
from wiktionary import Importatore
tmp = tempfile.mkdtemp()
casi = OrderedDict()
for l in open('esempio/incertezza_letture.jsonl', encoding='utf-8'):
    x = json.loads(l)
    casi.setdefault(x['caso'], []).append(x)
PASSI = ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
         'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative')
imps = {}
for caso, righe in casi.items():
    imp = Importatore()
    lette, chiudi = [], [l for x in righe for l in x.get('chiudi', ())]
    for x in righe:
        if 'kaikki' in x:
            lingua = x['kaikki']['lang_code']
            open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(json.dumps(x['kaikki'], ensure_ascii=False) + '\n')
            subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                           stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
            lette += [(lingua, json.loads(y)) for y in open(f'{tmp}/out.jsonl', encoding='utf-8')]
        elif 'voce' in x:
            lette.append((x['voce']['l'], x['voce']))
    for lingua in chiudi:
        # una lingua di chiusura: le sue pagine stanno nell'indice (un tema con una sua pagina, ناوشکن)
        with open(f'{tmp}/chiusura_{lingua}.jsonl', 'w', encoding='utf-8') as f:
            f.writelines(json.dumps(v, ensure_ascii=False) + '\n' for l, v in lette if l == lingua)
        imp.carica_chiusura(lingua, f'{tmp}/chiusura_{lingua}.jsonl')
    for lingua, v in lette:
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
    for passo in PASSI:
        getattr(imp, passo)()
    imps[caso] = imp
def nome(imp, k):
    l = imp.lessemi[k]
    return l['lingua'] + ':' + ('*' if l['ricostruito'] and not l['lemma'].startswith('*') else '') + l['lemma']
def ipotesi(caso, c, w, n=1):
    imp = imps[caso]
    k = imp.lessema(c, w, omografo=n)
    return sorted((h['stato'], h['confidenza'], h['origine'], [nome(imp, r['etimo']) for r in imp.relazioni if r['ipotesi'] == h['chiave']])
                  for h in imp.ipotesi.values() if h['esito'] == k)
def accolta(caso, c, w, n=1):
    return [(conf, ee) for s, conf, _, ee in ipotesi(caso, c, w, n) if s == 'accolta']
def alternative(caso, c, w, n=1):
    return [(conf, ee) for s, conf, _, ee in ipotesi(caso, c, w, n) if s != 'accolta']
def etimi(caso, c, w, n=1):
    return {e for _, _, _, ee in ipotesi(caso, c, w, n) for e in ee}
# «related to» nella proposta: l'etimo resta, con certezza al massimo 2 (1 con «Uncertain», «The origin is uncertain»)
for caso, c, w, n, attesa in [('portzelky', 'en', 'portzelky', 1, (2, ['nds-de:Porzelke'])), ('cote', 'en', 'cote', 3, (2, ['frm:costé'])),
                              ('parnasos', 'grc', 'Παρνασός', 1, (2, ['xlu:𒈦𒈾𒀭𒍝'])), ('cioara', 'rup', 'cioarã', 1, (1, ['sq:sorrë'])),
                              ('nastrusnic', 'ro', 'năstrușnic', 1, (1, ['sla-pro:*strašьnъ'])), ('takoj', 'sq', 'takoj', 1, (2, ['la-vul:*toccare'])),
                              ('buba', 'ro', 'bubă', 1, (1, ['uk:буба'])), ('jinn', 'fa', 'جن', 2, (2, ['ae:𐬫𐬀𐬊𐬥𐬀']))]:
    assert accolta(caso, c, w, n) == [attesa], (w, ipotesi(caso, c, w, n))
# «itself from»: l'etimo è della forma, non della parola; «or alternatively from *buba» resta un'alternativa; niente arco
# diretto جن < *Háy
assert accolta('takoj', 'la-vul', '*toccare') == [(3, ['frk:*tukkōn'])], ipotesi('takoj', 'la-vul', '*toccare')
assert alternative('buba', 'ro', 'bubă') == [(1, ['la-vul:*buba'])], ipotesi('buba', 'ro', 'bubă')
assert 'ira-pro:*Háy' not in etimi('jinn', 'fa', 'جن', 2) and accolta('jinn', 'ae', '𐬫𐬀𐬊𐬥𐬀') == [(3, ['ira-pro:*Háy'])], \
    (ipotesi('jinn', 'fa', 'جن', 2), ipotesi('jinn', 'ae', '𐬫𐬀𐬊𐬥𐬀'))
# un influsso non è un etimo: parlay < paroli, mai < parler
assert accolta('parlay', 'en', 'parlay') == [(3, ['fr:paroli'])] and 'fr:parler' not in etimi('parlay', 'en', 'parlay'), ipotesi('parlay', 'en', 'parlay')
# «Beekes appears to favor this derivation» contro «This is not favored by Beekes»
assert accolta('uranos', 'grc', 'οὐρανός') == [(1, ['ine-pro:*h₁worseye-'])] and alternative('uranos', 'grc', 'οὐρανός') == [(1, ['ine-pro:*wers-'])], \
    ipotesi('uranos', 'grc', 'οὐρανός')
# «or rather»: la preferita è l'accolta, la prima un'alternativa, tutte e due con certezza al massimo 2
assert accolta('lostrego', 'gl', 'lóstrego') == [(1, ['cel-pro:*lowkstriko-'])] and alternative('lostrego', 'gl', 'lóstrego') == [(1, ['la:lustro'])], \
    ipotesi('lostrego', 'gl', 'lóstrego')
# «or compound of маст + оба»: un'altra ipotesi, e la principale scende a 2
assert accolta('mostoba', 'tg', 'мостоба') == [(2, ['tg:мост', 'tg:оба'])] and alternative('mostoba', 'tg', 'мостоба') == [(2, ['tg:маст', 'tg:оба'])], \
    ipotesi('mostoba', 'tg', 'мостоба')
# «The exact derivation is uncertain.» e un elenco: le proposte alla pari, nessuna accolta
assert not [e for _, e in accolta('ulband', 'got', '𐌿𐌻𐌱𐌰𐌽𐌳𐌿𐍃') if e] and all(c <= 2 for c, _ in alternative('ulband', 'got', '𐌿𐌻𐌱𐌰𐌽𐌳𐌿𐍃')) \
    and {'gem-pro:*ulbanduz', 'gem-pro:*elpanduz'} <= etimi('ulband', 'got', '𐌿𐌻𐌱𐌰𐌽𐌳𐌿𐍃'), ipotesi('ulband', 'got', '𐌿𐌻𐌱𐌰𐌽𐌳𐌿𐍃')
# la seconda radice in un'altra frase: un'altra teoria sulla parola, non un anello scartato
assert accolta('hit', 'hit', '𒌓𒋻') == [(1, ['ine-pro:*h₂wodh₂-'])] and (1, ['ine-pro:*weth₂-']) in alternative('hit', 'hit', '𒌓𒋻'), ipotesi('hit', 'hit', '𒌓𒋻')
assert accolta('hit', 'hit', '𒉺𒀀𒄿') == [(2, ['ine-pro:*h₂ey-'])] and (2, ['ine-pro:*h₁ep-']) in alternative('hit', 'hit', '𒉺𒀀𒄿'), ipotesi('hit', 'hit', '𒉺𒀀𒄿')
# «*malnos, of uncertain derivation, but perhaps from *mel- + *-nós»: *malnos < *mel- (2), la parola resta < *malnos
assert ipotesi('mall', 'sga', 'mall') == [('accolta', 3, 'etimo', ['cel-pro:*malnos'])] and accolta('mall', 'cel-pro', '*malnos') == [(2, ['ine-pro:*mel-'])], \
    (ipotesi('mall', 'sga', 'mall'), ipotesi('mall', 'cel-pro', '*malnos'))
# «Further origin uncertain» ({{unc}}), «but possibly from λιγυρός»: la proposta è sul tedesco Ligroin
assert ipotesi('ligroin', 'en', 'ligroin') == [('accolta', 3, 'etimo', ['de:Ligroin'])] and accolta('ligroin', 'de', 'Ligroin') == [(2, ['grc:λιγυρός'])], \
    (ipotesi('ligroin', 'en', 'ligroin'), ipotesi('ligroin', 'de', 'Ligroin'))
# il composto a metà catena: -чьнии < *-ťь + *-ьňь
assert accolta('shnij', 'orv', '-чьнии') == [(3, ['sla-pro:*-ťь', 'sla-pro:*-ьňь'])], ipotesi('shnij', 'orv', '-чьнии')
# «Has been suggested to derive from *sewH-»: una proposta, mai a certezza 3
assert accolta('suh', 'ine-pro', '*suH-') == [(2, ['ine-pro:*sewH-'])], ipotesi('suh', 'ine-pro', '*suH-')
# «Borrowed from New Latin, erroneously for araracanga, borrowed from Old Tupi ararakanga»
assert accolta('aracanga', 'en', 'aracanga') == [(3, ['tpw:ararakanga'])], ipotesi('aracanga', 'en', 'aracanga')
# «A new formation from words such as ion, from Ancient Greek -ου, …, from *-os»: -on < -ου < *-os
assert accolta('on', 'nb', '-on') == [(3, ['grc:-ου'])] and accolta('on', 'grc', '-ου') == [(3, ['ine-pro:*-os'])], ipotesi('on', 'nb', '-on')
# «*-dʰw- would evolve into Latin -b-»: nessun arco verso il segmento, plēbēs alla radice dichiarata
assert '*-dʰw-' not in {e.split(':', 1)[1] for imp in [imps['plebs']] for r in imp.relazioni for e in [nome(imp, r['etimo'])]} \
    and accolta('plebs', 'itc-ola', 'plebes') == [(2, ['ine-pro:*pleh₁-'])], ipotesi('plebs', 'itc-ola', 'plebes')
# «*खण्डघर. Equivalent to کَھنْڈ + ـر, from Sanskrit खण्ड»: *खण्डघर < खण्ड (2), e la parola non prende l'analisi
assert accolta('khandar', 'sa', '*खण्डघर') == [(2, ['sa:खण्ड'])] and ipotesi('khandar', 'ur', 'کھنڈر') == [('accolta', 3, 'etimo', ['hi-mid:کهنڐر'])], \
    (ipotesi('khandar', 'sa', '*खण्डघर'), ipotesi('khandar', 'ur', 'کھنڈر'))
# «شکن (present stem of شکستن)», e شکن ha una pagina: resta l'elemento; «واکن (present stem of وا کردن)» senza pagina: il
# verbo intero, non l'interiezione وا
assert accolta('persiano', 'fa', 'ناوشکن') == [(3, ['fa:ناو', 'fa:شکن'])] and accolta('persiano', 'fa', 'واکنش') == [(3, ['fa:وا کردن'])], \
    (ipotesi('persiano', 'fa', 'ناوشکن'), ipotesi('persiano', 'fa', 'واکنش'))
# «From ἀντι- + an unknown element»: origine ignota, con certezza 1
assert ipotesi('anti', 'grc', 'Ἀντικύρα') == [('accolta', 1, 'ignota', [])] and accolta('anti', 'grc', 'Ἀντικυρεύς') == [(3, ['grc:Ἀντικύρα'])], \
    ipotesi('anti', 'grc', 'Ἀντικύρα')
# {{ety}} scritto prima del modello classico, in un'altra frase: قطف < *qaṭap- (e قطيفة < قطف), non dal siriaco di un senso
assert accolta('qatifa', 'ar', 'قطف') == [(3, ['sem-pro:*qaṭap-'])] and accolta('qatifa', 'ar', 'قطيفة') == [(2, ['ar:قطف'])], \
    (ipotesi('qatifa', 'ar', 'قطف'), ipotesi('qatifa', 'ar', 'قطيفة'))
# «From the root ز ج ج. From Aramaic …, from Akkadian …»: l'origine affermata nella frase dopo la radice resta la principale,
# con la sua catena (filtra.py, origine_dopo_la_radice)
assert accolta('zujaja', 'ar', 'زجاجة') == [(3, ['arc:זגוגיתא'])] and accolta('zujaja', 'arc', 'זגוגיתא') == [(3, ['akk:𒍝𒅗𒅗𒌈'])], \
    (ipotesi('zujaja', 'ar', 'زجاجة'), ipotesi('zujaja', 'arc', 'זגוגיתא'))
# «From the root ز ج ج. Perhaps from Aramaic …, from Akkadian …»: la radice resta l'accolta, l'aramaico un'alternativa, e la
# catena dell'alternativa prosegue fino all'accadico
assert accolta('zujaja_forse', 'ar', 'زجاجة') == [(3, ['ar:ز ج ج'])] and alternative('zujaja_forse', 'ar', 'زجاجة') == [(2, ['arc:זגוגיתא'])] \
    and accolta('zujaja_forse', 'arc', 'זגוגיתא') == [(3, ['akk:𒍝𒅗𒅗𒌈'])], (ipotesi('zujaja_forse', 'ar', 'زجاجة'), ipotesi('zujaja_forse', 'arc', 'זגוגיתא'))
# «Derived or cognate to Aramaic מִלָּה»: la radice م ل ل resta l'accolta, ma l'origine è discussa: certezza al massimo 2
assert accolta('milla', 'ar', 'ملة', 2) == [(2, ['ar:م ل ل'])] and alternative('milla', 'ar', 'ملة', 2) == [(2, ['arc:מלה'])], ipotesi('milla', 'ar', 'ملة', 2)
# «Nominalization of marīnus …. Versions of this name may derive from Aramaic מרא, borrowed into Latin via Ancient Greek
# Μαρῖνος»: Marinus < marīnus (filtra.py, nominalizzazione), Μαρῖνος < Marinus, nessun ciclo che svuota l'accolta
assert accolta('marinus', 'la', 'Marinus') == [(3, ['la:marinus'])] and accolta('marinus', 'grc', 'Μαρῖνος') == [(3, ['la:Marinus'])], \
    (ipotesi('marinus', 'la', 'Marinus'), ipotesi('marinus', 'grc', 'Μαρῖνος'))
# «wanderwort of unknown origin; compare Medieval Greek πίτα … Possibly from Vulgar Latin *picta»: πίτα non è l'etimo di
# pitë, ma la proposta vale anche per lei, che non ha una pagina (il greco medievale non ha un dump), con certezza ≤ 2
assert accolta('pita', 'sq', 'pitë') == [(1, ['la-vul:*picta'])] and 'gkm:πίτα' not in etimi('pita', 'sq', 'pitë') \
    and [e for _, e in accolta('pita', 'gkm', 'πίτα') + alternative('pita', 'gkm', 'πίτα')] == [['la-vul:*picta']] \
    and all(c <= 2 for c, _ in accolta('pita', 'gkm', 'πίτα') + alternative('pita', 'gkm', 'πίτα')), (ipotesi('pita', 'sq', 'pitë'), ipotesi('pita', 'gkm', 'πίτα'))
# (revisione) «Of uncertain origin, perhaps from A, but possibly from B»: il dubbio apre la frase e parla della parola, B
# resta un'alternativa della parola e non diventa l'etimo di A (glorp, folla)
assert accolta('glorp', 'en', 'glorp') == [(1, ['fro:glorpe'])] and alternative('glorp', 'en', 'glorp') == [(1, ['dum:glorpen'])] \
    and not accolta('glorp', 'fro', 'glorpe'), (ipotesi('glorp', 'en', 'glorp'), ipotesi('glorp', 'fro', 'glorpe'))
assert alternative('glorp', 'it', 'folla') == [(1, ['grc:φολλίς'])] and not accolta('glorp', 'la', 'fullo'), \
    (ipotesi('glorp', 'it', 'folla'), ipotesi('glorp', 'la', 'fullo'))
# un influsso a metà catena la ferma: «from Old French cointe, influenced by Latin comptus, from cōmō», cōmō non è
# l'etimo di cointe
assert accolta('quaint', 'enm', 'queynte') == [(3, ['fro:cointe'])] and not ipotesi('quaint', 'fro', 'cointe'), ipotesi('quaint', 'fro', 'cointe')
# «From *bʰer-. Related to *bʰerǵʰ-.»: un confronto tra radici, non un'altra teoria; l'accolta resta a 3
assert ipotesi('barra', 'la', 'barra') == [('accolta', 3, 'etimo', ['ine-pro:*bʰer-'])], ipotesi('barra', 'la', 'barra')
# il composto a metà catena scartato perché la forma ha la sua pagina: le sue parti non restano voci senza archi
imp_s = imps['shnij_pagina']
assert accolta('shnij_pagina', 'orv', '-чьнии') == [(3, ['sla-pro:*-ьnъjь'])] \
    and not {imp_s.chiave_di('sla-pro', '*-ťь'), imp_s.chiave_di('sla-pro', '*-ьňь')} & set(imp_s.lessemi), sorted(imp_s.lessemi)
st = sum((i.stat for i in imps.values()), Counter())
attesi = {'influssi_che_fermano_la_catena': 1, 'radici_dopo_una_radice_confrontate': 1, 'parti_di_composti_scartati_tolte': 2,
          'affini_proposti_come_etimi_con_il_from': 3, 'affini_proposti_come_etimi_con_la_via': 2, 'affini_proposti_come_etimi_o_prestito': 1,
          'affini_proposti_come_etimi_con_il_suo_etimo': 1, 'affini_proposti_come_etimi_unica_proposta': 1, 'affini_non_etimi': 1,
          'influssi_non_etimi': 2, 'proposte_scelte_preferita_dal_verbo': 1, 'alternative_preferite_dal_testo': 1,
          'radici_dopo_una_radice_come_alternative': 2, 'proposte_but_sull_anello': 2, 'composti_a_meta_catena': 3,
          'intermedi_da_un_composto': 2, 'pagine_con_proposte_impersonali': 1, 'grafie_errate_non_smentite': 1,
          'affissi_dopo_un_esempio': 2, 'suffissi_ricostruiti_in_catena': 1, 'basi_visibili_dopo_un_analisi': 1,
          'temi_con_una_loro_pagina': 1, 'temi_di_una_locuzione': 1, 'elementi_ignoti_origine_ignota': 1, 'etimi_smentiti': 0,
          'radici_semitiche_discusse': 1, 'rami_aperti_dopo_la_radice_semitica': 2, 'etimi_delle_parole_condivise_alla_forma_confrontata': 1}
assert all(st[k] == v for k, v in attesi.items()), {k: (st[k], v) for k, v in attesi.items() if st[k] != v}
print(f'banco dell\'incertezza: le letture del testo in voce(), {len(imps)} casi come li vogliono i giudizi')
PY
# le etimologie perse dal sesto pacchetto (esempio/incertezza_perdite.jsonl: le righe dei giudizi sulle perdite, in stile
# Kaikki). Una forma ricostruita con il trattino resta l'etimo nelle pagine degli affissi, anche senza trattino nel titolo
# (ویه, ־ער con il maqaf, ـنا con la tatweel), e in quelle delle enclitiche (च, τε, ἤ); fuori, solo se il testo la propone
# come origine (𐫁𐫀𐫗, uccu, dius < *-diwo-) e nei temi legati (kanata, fundi, majigoodenh), mai se la frase la chiama
# suffisso o cita un affisso della parola (θάνατος = θνῄσκω + *-etos, ուստ, hackmatack). La forma «via» della lingua
# dell'etimo o di una sua figlia sta tra l'etimo e la parola (*sora < soror, *repulu < replum; provst resta); il «from»
# di un'altra ipotesi non è delle forme coordinate (Slovène, уповати); una pagina letta senza radice dichiarata tiene il
# voto inverso (hisser, курултай, kamikaze); un ciclo con un arco impossibile non toglie il voto (tamis, 𑀧𑀼𑀁𑀙𑀇); a pari
# voti il tema vince sulla sua radice, a certezza 2 (*(s)keistéi, *dáuṣas); «from or influenced by» è un etimo a certezza
# 2 (чакаляда, Mutter, -ie), e il «from» dopo un influsso è dell'influsso (*kopp, gabelle, schiezzen); una cima dichiarata
# erede o formazione della radice la prende (क्रन्द्, *dʰanH-, उपव्ये, *plet-; *ob- no); due forme ricostruite che sono la
# stessa forma stanno sulla radice (*bʰudʰros, *sh₂ey-tro-m, *pleh₂-no-s), e ʒ vale z (guz); «First attested as» è una
# fase della parola (ਅਜਬੁ, قدرت); «borrowed into» passa a un'altra forma (بيلسان); l'{{ety}} di una formazione scritto
# prima dei modelli classici esclude la voce da quelle di etimo esterno (lepton², rheostat: il {{der}} dopo spiega un
# elemento); il «from» della base non introduce il suffisso (*dobrota); una radice, il nodo di radici omografe e una forma
# con un'altra laringale non sono co-forme (*gʰebʰ- e *gʰeh₁bʰ-, *h₃eǵ-, *h₃éǵeti)
python3 - <<'PY'
import json, os, subprocess, sys, tempfile
from collections import OrderedDict, Counter
from wiktionary import Importatore
tmp = tempfile.mkdtemp()
casi = OrderedDict()
for l in open('esempio/incertezza_perdite.jsonl', encoding='utf-8'):
    x = json.loads(l)
    casi.setdefault(x['caso'], []).append(x)
PASSI = ('unisci_identificativi', 'risolvi_intermedi', 'accogli_principali', 'precisa_omografe', 'precisa_omografi_parole',
         'elementi_di_composizione', 'unisci_varianti', 'togli_cicli', 'chiudi_su_radici', 'togli_cicli', 'promuovi_alternative')
imps, filtrate = {}, {}
for caso, righe in casi.items():
    imp = Importatore()
    lette = []
    for x in righe:
        lingua = x['kaikki']['lang_code']
        open(f'{tmp}/in.jsonl', 'w', encoding='utf-8').write(json.dumps(x['kaikki'], ensure_ascii=False) + '\n')
        subprocess.run([sys.executable, 'filtra.py', f'{tmp}/out.jsonl', f'{tmp}/gl.tsv'], stdin=open(f'{tmp}/in.jsonl'),
                       stderr=subprocess.DEVNULL, env={**os.environ, 'LINGUA': lingua}, check=True)
        lette += [(lingua, json.loads(y)) for y in open(f'{tmp}/out.jsonl', encoding='utf-8')]
    filtrate[caso] = lette
    for lingua, v in lette:
        imp.voce({**v, 'l': lingua}, lingua_voce=lingua, parola=('*' + v['w']) if v.get('rec') and not v['w'].startswith('*') else v['w'])
    for passo in PASSI:
        getattr(imp, passo)()
    imps[caso] = imp
def nome(imp, k):
    l = imp.lessemi[k]
    return l['lingua'] + ':' + ('*' if l['ricostruito'] and not l['lemma'].startswith('*') else '') + l['lemma']
def ipotesi(caso, c, w, n=1):
    imp = imps[caso]
    k = imp.lessema(c, w, omografo=n)
    return sorted((h['stato'], h['confidenza'], [nome(imp, r['etimo']) for r in imp.relazioni if r['ipotesi'] == h['chiave']])
                  for h in imp.ipotesi.values() if h['esito'] == k)
def accolta(caso, c, w, n=1):
    return [(conf, ee) for s, conf, ee in ipotesi(caso, c, w, n) if s == 'accolta']
def alternative(caso, c, w, n=1):
    return [(conf, ee) for s, conf, ee in ipotesi(caso, c, w, n) if s != 'accolta']
def etimi(caso, c, w, n=1):
    return {e for _, _, ee in ipotesi(caso, c, w, n) for e in ee}
def affissi(caso, c, w, n=1):
    imp = imps[caso]
    k = imp.lessema(c, w, omografo=n)
    return [(nome(imp, r['etimo']), r['affisso']) for r in imp.relazioni if r['esito'] == k]
# le forme ricostruite con il trattino: etimi nelle pagine degli affissi e delle enclitiche, e quando il testo le propone
for caso, c, w, attesa in [
        ('affissi_senza_trattino', 'fa', 'ویه', (3, ['pal:*-ōē'])), ('affissi_senza_trattino', 'peo', '*-iyaθvadā', (3, ['ira-pro:*-iyah'])),
        ('affissi_maqaf', 'yi', '־ער', (3, ['gmh:-ære'])), ('affissi_maqaf', 'he', ('־ה', 2), (3, ['sem-wes-pro:*-hā'])),
        ('affissi', 'pa', 'ـنا', (3, ['pra:-𑀅𑀡'])), ('affissi', 'yi', '־סטווע', (3, ['pl:-stwo'])),
        ('affissi', 'fa', 'وند', (3, ['ira-pro:*-wánts'])), ('affissi', 'xpr', '𐫁𐫀𐫗', (3, ['ira-pro:*-paHā'])),
        ('enclitiche', 'sa', 'च', (3, ['inc-pro:*-ća'])), ('enclitiche', 'gmy', ('𐀤', 2), (3, ['grk-pro:*-kʷe'])),
        ('enclitiche_pagine', 'xpg', 'κε', (3, ['ine-pro:*-kʷe'])), ('enclitiche_pagine', 'grk-pro', '*kʷe', (3, ['ine-pro:*-kʷe'])),
        ('enclitiche_pagine', 'nl', 'ge- -te', (3, ['dum:-te'])), ('enclitica_e', 'grk-pro', '*ēwe', (3, ['ine-pro:*-we'])),
        ('temi_legati', 'lre', 'kanata', (3, ['iro-nor-pro:*-nat-'])), ('temi_legati', 'la', ('dius', 2), (2, ['itc-pro:*-diwo-'])),
        ('temi_legati', 'itc-pro', '*-diwo-', (3, ['ine-pro:*dyḗws'])), ('temi_legati', 'ine-bsl-pro', '*twāˀ', (3, ['ine-pro:*-tweh₂'])),
        ('tema_alg', 'oj', 'majigoodenh', (3, ['alg-pro:*-iko·tay'])), ('fundi', 'en', 'fundi', (3, ['bnt-pro:*-túnda'])),
        ('rai', 'ar', 'راع', (3, ['afa-pro:*-raaʕ-'])), ('uccu', 'sga', 'uccu', (3, ['cel-pro:*-gusom'])),
        ('inas', 'ine-bsl-pro', '*īˀnas', (3, ['ine-pro:*-iHnos'])), ('casi_vari', 'itc-pro', '*ðrā', (3, ['ine-pro:*-dʰrom'])),
        ('pezzi', 'fa', 'وار', (3, ['peo:*-𐎲𐎠𐎼'])), ('pezzi', 'pra-sau', '𑀅𑀡𑀻𑀅', (3, ['sa:-अनीय'])),
        ('pezzi', 'fa-cls', 'چی', (3, ['trk-pro:*-či']))]:
    w, n = w if isinstance(w, tuple) else (w, 1)      # l'omografo: ־ה² (pronome), 𐀤², dius²
    assert accolta(caso, c, w, n) == [attesa], (caso, w, ipotesi(caso, c, w, n))
# restano fuori: il suffisso della parola (θάνατος = θνῄσκω + *-etos, l'affisso è l'etichetta della derivazione), il pezzo
# di un affisso citato nella frase (ուստ), un «from» che non introduce la forma (hackmatack), il segmento di plebs
assert ipotesi('affissi', 'grc', 'θάνατος') == [('accolta', 3, ['grc:θνῄσκω'])] \
    and affissi('affissi', 'grc', 'θάνατος') == [('grc:θνῄσκω', '*-etos')], affissi('affissi', 'grc', 'θάνατος')
assert not ipotesi('enclitiche', 'xcl', 'ուստ') and not ipotesi('pezzi', 'en', 'hackmatack'), \
    (ipotesi('enclitiche', 'xcl', 'ուստ'), ipotesi('pezzi', 'en', 'hackmatack'))
assert accolta('temi_legati', 'la', 'plebs') == [(3, ['itc-pro:*plēðwēs'])] and not ipotesi('temi_legati', 'got', '𐌰𐌷𐌼𐌰')[0][2], \
    (ipotesi('temi_legati', 'la', 'plebs'), ipotesi('temi_legati', 'got', '𐌰𐌷𐌼𐌰'))
# le forme «via» tra l'etimo e la parola: la fase tarda della lingua dell'etimo, o una sua figlia, viene dall'etimo
for caso, c, w, attesa in [('fase_tarda', 'la-vul', '*repulu', 'la:replum'), ('fase_tarda', 'la-vul', '*faoniu', 'la:favonius'),
                           ('fase_tarda', 'la-vul', 'urulo', 'la:ululo'), ('via_lavul', 'la-vul', '*fundula', 'la:funda'),
                           ('via_lavul', 'la-vul', '*rotlu', 'la:rotulus'), ('via_cu', 'cu', '-ъкъ', 'sla-pro:*-ъkъ'),
                           ('sora', 'la-vul', '*sora', 'la:soror'), ('casi_vari', 'la-vul', '*unclus', 'la:avunculus'),
                           ('casi_vari', 'la-vul', '*iunctare', 'la:iunctus')]:
    assert accolta(caso, c, w) == [(2, [attesa])], (caso, w, ipotesi(caso, c, w))
assert not accolta('fase_tarda', 'la', 'replum') and not accolta('sora', 'la', 'soror'), ipotesi('sora', 'la', 'soror')
# provst resta: la forma «via» del basso tedesco medio non è della lingua dell'etimo
assert accolta('provst', 'gmq-oda', 'prouest') == [(2, ['gml:provest'])], ipotesi('provst', 'gmq-oda', 'prouest')
# il «from» di un'altra ipotesi: la forma «via» resta un tramite (esloveno, уповати, kunt)
assert accolta('slovene', 'fr', 'Slovène') == [(2, ['sl:Slovenec'])] and not ipotesi('slovene', 'sl', 'Slovenec'), ipotesi('slovene', 'sl', 'Slovenec')
assert accolta('hisser', 'zle-ort', 'уповати') == [(2, ['cu:оупъвати'])], ipotesi('hisser', 'zle-ort', 'уповати')
# una pagina letta senza radice dichiarata tiene il voto inverso
for caso, c, w, attesa in [('hisser', 'fr', 'hisser', 'gml:hissen'), ('kurultai', 'ru', 'курултай', 'mn:хуралдай'),
                           ('kamikaze', 'en', 'kamikaze', 'ja:神風'), ('riskos', 'grc', 'ῥίσκος', 'cel-pro:*rūskos'),
                           ('kamikaze', 'la-vul', '*pepinem', 'la:pepo'), ('hisser', 'osp', '*pupa', 'la:pulpa')]:
    assert accolta(caso, c, w) == [(2, [attesa])], (caso, w, ipotesi(caso, c, w))
# un ciclo con un arco impossibile (una parola dalla lingua che discende dalla sua) non toglie il voto
assert accolta('tamis', 'fro', 'tamis') == [(3, ['la:tamisium'])] and 'fro:tamis' not in etimi('tamis', 'la', 'tamisium'), \
    (ipotesi('tamis', 'fro', 'tamis'), ipotesi('tamis', 'la', 'tamisium'))
assert accolta('punchai', 'pra', '𑀧𑀼𑀁𑀙𑀇') == [(3, ['sa:प्रोञ्छति'])], ipotesi('punchai', 'pra', '𑀧𑀼𑀁𑀙𑀇')
# a pari voti il tema vince sulla sua radice, sempre a certezza 2 e con la radice accanto
assert accolta('tema_pari', 'ine-bsl-pro', '*(s)keistéi') == [(2, ['ine-pro:*(s)kʷéyt-t'])] \
    and alternative('tema_pari', 'ine-bsl-pro', '*(s)keistéi') == [(2, ['ine-pro:*kʷeyt-'])], ipotesi('tema_pari', 'ine-bsl-pro', '*(s)keistéi')
assert accolta('tie', 'ine-bsl-pro', '*dáuṣas') == [(2, ['ine-pro:*dʰows-o-s'])] \
    and accolta('tie', 'ine-pro', '*dʰows-o-s') == [(2, ['ine-pro:*dʰews-'])], ipotesi('tie', 'ine-bsl-pro', '*dáuṣas')
# «from or influenced by»: l'etimo resta, a certezza 2; «contaminated from» è la base, a certezza 2
for caso, c, w, attesa in [('influssi', 'da', 'norden', 'de:Norden'), ('influssi', 'nds', 'Mutter', 'de:Mutter'),
                           ('influsso_proposta', 'be', 'чакаляда', 'pl:czekolada'), ('boginje', 'sh', 'boginje', 'de:Pocken'),
                           ('casi_vari', 'sh', 'богиње', 'de:Pocken'), ('casi_vari', 'ga', 'taoide', 'enm:tyde'),
                           ('ie', 'de', '-ie', 'fr:-ie'), ('gabel', 'en', 'Fennist', 'fi:fennisti'), ('casi_vari', 'la', 'educus', 'la:ebulum')]:
    assert accolta(caso, c, w) == [(2, [attesa])], (caso, w, ipotesi(caso, c, w))
# il «from» dopo l'influsso del primo etimo è dell'influsso, non della parola
assert accolta('cuppa', 'frk', '*kopp') == [(3, ['gem-pro:*kuppaz'])] and not ipotesi('cuppa', 'la', 'cuppa'), ipotesi('cuppa', 'la', 'cuppa')
assert accolta('gabel', 'frm', 'gabelle') == [(3, ['la:gabella'])] and not etimi('gabel', 'en', 'gabel'), ipotesi('gabel', 'en', 'gabel')
assert accolta('schizzare', 'gmh', 'schiezzen') == [(3, ['goh:sciozzan'])] and not etimi('schizzare', 'it', 'schizzare'), \
    ipotesi('schizzare', 'it', 'schizzare')
# una cima dichiarata che è l'erede o una formazione della radice votata la prende; *ob- no
for caso, c, w, attesa in [('cime_antenata', 'sa', 'क्रन्द्', 'ine-pro:*kelh₁-'), ('cime_antenata', 'iir-pro', '*dʰanH-', 'ine-pro:*dʰenh₂-'),
                           ('cime_formazioni', 'sa', 'उपव्ये', 'sa:व्ये'), ('plet', 'ine-bsl-pro', '*plet-', 'ine-pro:*pleth₂-')]:
    assert accolta(caso, c, w) == [(2, [attesa])], (caso, w, ipotesi(caso, c, w))
assert not ipotesi('ob', 'sla-pro', '*ob-'), ipotesi('ob', 'sla-pro', '*ob-')
# due forme ricostruite che sono la stessa forma con un altro accento o un'altra notazione stanno sulla radice; ʒ vale z
for caso, c, w, attesa in [('budras', 'ine-pro', '*bʰudʰros', 'ine-pro:*bʰewdʰ-'), ('saitrom', 'ine-pro', '*sh₂ey-tro-m', 'ine-pro:*sh₂ey-'),
                           ('planus', 'ine-pro', '*pleh₂-no-s', 'ine-pro:*pleh₂-'), ('guz', 'goh', 'guz', 'ine-pro:*ǵʰewd-')]:
    assert accolta(caso, c, w) == [(2, [attesa])], (caso, w, ipotesi(caso, c, w))
# «First attested as»: la forma attestata è una fase della parola, con la sua stessa origine
assert accolta('ajab', 'inc-opa', 'ਅਜਬੁ') == [(2, ['fa-cls:عجب'])] and not ipotesi('ajab', 'fa-cls', 'عجب'), ipotesi('ajab', 'fa-cls', 'عجب')
assert accolta('qudrat', 'hi-mid', 'قدرت') == [(2, ['fa-cls:قدرت'])] and accolta('qudrat', 'fa-cls', 'قدرت') == [(2, ['ar:ق د ر'])], \
    (ipotesi('qudrat', 'hi-mid', 'قدرت'), ipotesi('qudrat', 'fa-cls', 'قدرت'))
# «borrowed early into Arabic … from Hebrew», «while all other forms … are from»: l'etimo è di un'altra forma
assert not ipotesi('balsamo', 'ira-pro', '*hampr̥sā') and not ipotesi('balsamo', 'he', 'בשם'), ipotesi('balsamo', 'ira-pro', '*hampr̥sā')
# l'{{ety}} di una formazione scritto prima dei modelli classici: la voce non è di etimo esterno, anche se una frase dopo
# ha un {{der}} da un'altra lingua (lepton² = λεπτόν + -on, rheostat = rheo- + -stat: il {{der}} spiega un elemento)
imp_l = Importatore()
imp_l.elenco, imp_l.intere, imp_l.senza_nomi, imp_l.esterni = {'en': set()}, set(), set(), {'en'}
for caso_l, w_l in (('lepton', 'lepton'), ('rheostat', 'rheostat')):
    v_l = next(v for l, v in filtrate[caso_l] if v['w'] == w_l)
    assert v_l['tpl'][0]['n'] == 'af' and not imp_l.ammessa('en', v_l), v_l['tpl']
assert accolta('rheostat', 'en', 'rheostat') == [(3, ['en:rheo-', 'en:-stat'])], ipotesi('rheostat', 'en', 'rheostat')
# il «from» della base non introduce il suffisso: «From *dobrъ with *-ota» non fa di *dobrota una figlia di *-ota
assert not ipotesi('dobrota1', 'sla-pro', '*dobrota') and not ipotesi('dobrota2', 'sla-pro', '*dobrota'), \
    (ipotesi('dobrota1', 'sla-pro', '*dobrota'), ipotesi('dobrota2', 'sla-pro', '*dobrota'))
# una radice resta la cima della sua famiglia: una radice alternativa (*gʰebʰ-, *h₃eǵ-) o la radice stessa (*gʰeh₁bʰ-,
# alternativa al suo tema) non prende la radice della catena accolta, e una forma con un'altra laringale (*h₃éǵeti
# accanto a *h₂éǵeti) è un'altra teoria
for caso, c, w in [('radici_co', 'ine-pro', '*gʰebʰ-'), ('radice_anello', 'ine-pro', '*gʰeh₁bʰ-'),
                   ('laringali_radici', 'ine-pro', '*h₃eǵ-'), ('laringali', 'ine-pro', '*h₃éǵeti')]:
    assert not ipotesi(caso, c, w), (caso, w, ipotesi(caso, c, w))
assert accolta('radice_anello', 'ine-pro', '*gʰh₁bʰ-éh₁-') == [(2, ['ine-pro:*gʰeh₁bʰ-'])], ipotesi('radice_anello', 'ine-pro', '*gʰh₁bʰ-éh₁-')
st = sum((i.stat for i in imps.values()), Counter())
attesi = {'forme_legate_ricostruite_come_etimi': 23, 'suffissi_ricostruiti_in_catena': 10, 'intermedi_affissi_dalle_pagine_di_affissi': 9,
          'influssi_proposti_come_etimi': 8, 'contaminazioni_dalla_base': 1, 'forme_via_fasi_successive_dell_etimo': 11,
          'forme_attestate_della_parola': 3, 'forme_via_con_il_from_di_un_altra_ipotesi': 3, 'intermedi_cicli_con_archi_impossibili': 3,
          'intermedi_pari_vinti_dal_tema': 3, 'etimi_degli_influssi': 3, 'cime_dichiarate_eredi_della_radice': 4,
          'co_forme_ricostruite_sulla_radice': 3, 'co_forme_ricostruite_radici_senza_radice': 5, 'catene_ferme_a_un_altra_forma': 1}
assert all(st[k] == v for k, v in attesi.items()), {k: (st[k], v) for k, v in attesi.items() if st[k] != v}
print(f'banco dell\'incertezza: le etimologie perse dal sesto pacchetto, {len(imps)} casi come li vogliono i giudizi')
PY
LINGUA=it python3 wiktionary.py esempio/lemmi.jsonl esempio/tsv esempio/glosse.tsv \
  --chiudi la=esempio/la_lemmi.jsonl,esempio/la_glosse.tsv,esempio/la_forme.tsv \
  --chiudi fro=esempio/fro_lemmi.jsonl,esempio/fro_glosse.tsv,esempio/fro_forme.tsv \
  --chiudi grc=esempio/grc_lemmi.jsonl,esempio/grc_glosse.tsv,esempio/grc_forme.tsv --passi 5 --intere la,grc > /dev/null
cd esempio/tsv
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q <<'SQL'
truncate stg_lingua, stg_lessema, stg_ipotesi, stg_relazione, stg_doppione, stg_radice, stg_attestazione, stg_wikizionario,
         stg_glossa_wikidata, stg_glossa_tradotta, stg_dizionario, stg_autore, stg_stima, stg_definizione, stg_pronuncia, stg_sensi,
         stg_etimo_dizionario;
\copy stg_lingua from 'lingue.tsv'
\copy stg_lessema from 'lessemi.tsv'
\copy stg_ipotesi from 'ipotesi.tsv'
\copy stg_relazione from 'relazioni.tsv'
\copy stg_doppione from 'doppioni.tsv'
\copy stg_radice from 'radici.tsv'
\copy stg_attestazione from 'attestazioni.tsv'
\copy stg_wikizionario from '../glosse_it.tsv'
\copy stg_glossa_wikidata from '../glosse_wikidata.tsv'
\copy stg_glossa_tradotta from '../glosse_tradotte.tsv'
\copy stg_dizionario from '../dizionari.tsv'
\copy stg_autore from '../autori.tsv'
\copy stg_stima from '../stime.tsv'
\copy stg_etimo_dizionario from '../etimi_dizionari.tsv'
\copy stg_pronuncia from 'pronunce.tsv'
\copy stg_sensi from 'sensi.tsv'
select importa_wiktionary();
select importa_dizionari();
select importa_stime();
select importa_etimi_dizionari();
select importa_glosse_wikizionario();
select importa_glosse_aggiuntive();
select importa_definizioni();
select importa_pronunce();
select importa_sensi();
refresh materialized view mv_allotropi;
refresh materialized view mv_famiglia;
SQL
cd ../..
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -f "${TEST_SQL:-../db/06_test_import.sql}"
