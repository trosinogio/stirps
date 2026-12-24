"""Giro diagnostico, su un ramo da non unire: tutte le citazioni di una parola ricostruita con un identificativo
({{inh|en|gem-pro|*þrīz|id=three}}, «ine-pro:*kʷetwóres<id:four>» in {{ety}} e {{af}}), da tutte le etimologie del dump grezzo:
lingua, pagina, identificativo, quante volte, un esempio. Con ricostruite.tsv (gli identificativi che le pagine si danno)
misura quante delle voci già unite da unisci_identificativi() sono la stessa parola.

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F -f <(python3 diagnosi_ident.py schemi) | python3 diagnosi_ident.py leggi uscita.tsv"""
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filtra  # noqa: E402
from wiktionary import CATENA, codice_lingua, nome_pagina  # noqa: E402

AFFISSI = {'af', 'affix', 'suffix', 'prefix', 'confix', 'compound', 'blend', 'suf', 'pre', 'com', 'con', 'surf'}


def termini(t, lingua_voce):
    """(lingua, termine, identificativo) di ogni termine ricostruito citato dal modello, anche annidato."""
    n, a = t.get('name'), t.get('args') or {}
    if n in CATENA or n == 'root':
        for i, k in enumerate(('3', '4', '5')) if n == 'root' else ((0, '3'),):
            x = a.get(k)
            if x:
                testo, mod = filtra.scomponi(x)
                ident = mod.get('id') or a.get(f'id{i + 1}') or (a.get('id') if i == 0 else None)
                yield a.get('2'), testo, ident
    elif n in AFFISSI:
        for k, x in a.items():
            if k.isdigit() and int(k) >= 2 and x:
                testo, mod = filtra.scomponi(x)
                m = re.match(r'^([a-z]{2,3}(?:-[a-z]{2,4})*):(.*)$', testo)
                lt, w = (m.group(1), m.group(2)) if m else (a.get('1'), testo)
                yield lt, w, mod.get('id') or a.get(f'id{int(k) - 1}')
    elif n in ('ety', 'etymon'):
        def visita(x, lingua, prof=0):
            if prof > 12:
                return
            lt, w, mod = filtra.termine_ety(x, lingua)
            yield lt, w, mod.get('id')
            if mod.get('ety'):
                for f in filtra.albero_ety(mod['ety'])[1]:
                    yield from visita(f, lt, prof + 1)
        for k, x in a.items():
            if k.isdigit() and int(k) >= 2 and x and not x.strip().startswith(':'):
                yield from visita(x.strip(), (a.get('1') or lingua_voce).strip())


if sys.argv[1] == 'schemi':
    for sp in (' ', ''):
        print(f'"id":{sp}"')
        for i in range(1, 7):
            print(f'"id{i}":{sp}"')
    print('<id:')
else:
    conta, esempio, tipi = Counter(), {}, Counter()
    for riga in sys.stdin:
        try:
            v = json.loads(riga)
        except ValueError:
            continue
        if not v.get('etymology_templates') or not v.get('word'):
            continue
        visti = set()
        for t in v['etymology_templates']:
            for lt, w, ident in termini(t, v.get('lang_code') or ''):
                if not lt or not w or not ident or not re.search(r'\w', ident) or not w.strip().startswith('*'):
                    continue
                lt = codice_lingua(lt)
                k = (lt, nome_pagina(lt, w.strip()).lstrip('*'), ident.strip())
                if k in visti:
                    continue
                visti.add(k)
                conta[k] += 1
                tipi[t.get('name')] += 1
                esempio.setdefault(k, f"{v.get('lang_code')}:{v['word']}")
    with open(sys.argv[2], 'w', encoding='utf-8') as f:
        for k, n in sorted(conta.items()):
            f.write('\t'.join((*(re.sub(r'\s+', ' ', x) for x in k), str(n), esempio[k])) + '\n')
    print(json.dumps({'citazioni': sum(conta.values()), 'parole con identificativo': len(conta), 'modelli': dict(tipi)}, ensure_ascii=False))
