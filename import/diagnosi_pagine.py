"""Giro diagnostico, su un ramo da non unire: le righe grezze di Kaikki delle pagine richieste (lingua, titolo; «*» per tutte
le pagine di una protolingua), senza i campi che il filtro non legge. Servono a provare in locale filtro e parser sulle
citazioni di parole ricostruite con omografi.

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F -f <(python3 diagnosi_pagine.py schemi elenco) | python3 diagnosi_pagine.py leggi elenco > pagine.jsonl"""
import json
import sys

elenco = [tuple(r.rstrip('\n').split('\t')) for r in open(sys.argv[2], encoding='utf-8') if r.strip()]
intere = {l for l, w in elenco if w == '*'}
if sys.argv[1] == 'schemi':
    for w in sorted({w for _, w in elenco if w != '*'}):
        for sp in (' ', ''):
            print('"word":' + sp + json.dumps(w, ensure_ascii=False))
    for l in sorted(intere):
        for sp in (' ', ''):
            print('"lang_code":' + sp + json.dumps(l))
    sys.exit()
vuole = {x for x in elenco if x[1] != '*'}
VIA = {'translations', 'synonyms', 'antonyms', 'related', 'hypernyms', 'hyponyms', 'coordinate_terms', 'wikipedia', 'wikidata',
       'inflection_templates', 'meronyms', 'holonyms', 'troponyms', 'anagrams', 'literal_meaning', 'categories', 'topics', 'sounds'}
FORME = {'canonical', 'romanization', 'infinitive', 'genitive'}
trovate, n, per_lingua = set(), 0, {}
for riga in sys.stdin:
    try:
        v = json.loads(riga)
    except ValueError:
        continue
    k = (v.get('lang_code'), v.get('word'))
    if k not in vuole and k[0] not in intere:
        continue
    trovate.add(k)
    n += 1
    per_lingua[k[0]] = per_lingua.get(k[0], 0) + 1
    v = {a: b for a, b in v.items() if a not in VIA}
    if k[0] in intere:
        v['forms'] = [f for f in v.get('forms') or [] if FORME & set(f.get('tags') or [])][:12]
    for s in v.get('senses') or []:
        for a in ('examples', 'links', 'categories', 'synonyms', 'wikipedia', 'wikidata', 'related', 'coordinate_terms', 'antonyms', 'hypernyms', 'hyponyms'):
            s.pop(a, None)
    print(json.dumps(v, ensure_ascii=False))
print(json.dumps({'righe': n, 'pagine richieste': len(vuole), 'trovate': len(trovate & vuole), 'protolingue': len(intere),
                  'più righe': sorted(per_lingua.items(), key=lambda x: -x[1])[:8]}, ensure_ascii=False), file=sys.stderr)
