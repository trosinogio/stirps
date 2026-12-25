"""Giro diagnostico, su un ramo da non unire: le righe grezze di Kaikki delle pagine richieste (lingua, titolo), senza i campi
che il filtro non legge. Servono a provare filtro e parser sulle citazioni con un identificativo ({{senseid}}, {{etymon}}).

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F -f <(python3 diagnosi_pagine.py schemi elenco) | python3 diagnosi_pagine.py leggi elenco > pagine.jsonl"""
import json
import sys

elenco = [tuple(r.rstrip('\n').split('\t')) for r in open(sys.argv[2], encoding='utf-8')]
if sys.argv[1] == 'schemi':
    for w in sorted({w for _, w in elenco}):
        for sp in (' ', ''):
            print('"word":' + sp + json.dumps(w, ensure_ascii=False))
    sys.exit()
vuole = set(elenco)
VIA = {'translations', 'synonyms', 'antonyms', 'related', 'hypernyms', 'hyponyms', 'coordinate_terms', 'wikipedia', 'wikidata',
       'inflection_templates', 'meronyms', 'holonyms', 'troponyms', 'anagrams', 'literal_meaning', 'categories', 'topics'}
trovate = set()
n = 0
for riga in sys.stdin:
    try:
        v = json.loads(riga)
    except ValueError:
        continue
    k = (v.get('lang_code'), v.get('word'))
    if k not in vuole:
        continue
    trovate.add(k)
    n += 1
    v = {a: b for a, b in v.items() if a not in VIA}
    for s in v.get('senses') or []:
        for a in ('examples', 'links', 'categories', 'synonyms', 'wikipedia', 'wikidata', 'related', 'coordinate_terms', 'antonyms', 'hypernyms', 'hyponyms'):
            s.pop(a, None)
    print(json.dumps(v, ensure_ascii=False))
print(json.dumps({'righe': n, 'pagine richieste': len(vuole), 'trovate': len(trovate)}, ensure_ascii=False), file=sys.stderr)
