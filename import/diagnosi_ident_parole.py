"""Giro diagnostico, su un ramo da non unire: gli identificativi delle parole attestate, dal dump grezzo di Kaikki. Una
citazione con id= ({{inh|ru|orv|вьсь|id=village}}) punta all'ancora che la pagina si dà con {{etymid}} o {{senseid}}, non solo
con {{etymon}}: il parser legge solo l'ultimo, e degli archi verso parole omografe 2.592 citano un identificativo «senza pagina».

  pagine_ident.tsv      lingua, pagina, numero d'etimologia, parte del discorso, fonte (etymon, etymid, senseid), identificativo
  citazioni_parole.tsv  chi cita (lingua, pagina, numero, parte del discorso), modello, lingua e termine citati, identificativo

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F -f <(python3 diagnosi_ident_parole.py schemi) | python3 diagnosi_ident_parole.py leggi cartella"""
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filtra  # noqa: E402
from wiktionary import CATENA, codice_lingua  # noqa: E402

AFFISSI = {'af', 'affix', 'suffix', 'prefix', 'confix', 'compound', 'blend', 'suf', 'pre', 'com', 'con', 'surf'}


def termini(t, lingua_voce):
    n, a = t.get('name'), t.get('args') or {}
    if n in CATENA or n == 'root':
        for i, k in enumerate(('3', '4', '5')) if n == 'root' else ((0, '3'),):
            x = a.get(k)
            if x:
                testo, mod = filtra.scomponi(x)
                yield a.get('2'), testo, mod.get('id') or a.get(f'id{i + 1}') or (a.get('id') if i == 0 else None)
    elif n in AFFISSI:
        for k, x in a.items():
            if k.isdigit() and int(k) >= 2 and x:
                testo, mod = filtra.scomponi(x)
                m = re.match(r'^([a-z]{2,3}(?:-[a-z]{2,4})*):(.*)$', testo)
                lt, w = (m.group(1), m.group(2)) if m else (a.get(f'lang{int(k) - 1}') or a.get('1'), testo)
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
    print('etymid')
    print('"senseid"')
else:
    dove = sys.argv[2]
    os.makedirs(dove, exist_ok=True)
    conti = Counter()
    pulito = lambda x: re.sub(r'\s+', ' ', str(x or '')).strip()
    with open(os.path.join(dove, 'pagine_ident.tsv'), 'w', encoding='utf-8') as f, \
            open(os.path.join(dove, 'citazioni_parole.tsv'), 'w', encoding='utf-8') as g:
        for riga in sys.stdin:
            try:
                v = json.loads(riga)
            except ValueError:
                continue
            w, l, en, pos = v.get('word'), v.get('lang_code') or '', v.get('etymology_number') or '', v.get('pos') or ''
            if not w or not l:
                continue
            conti['voci lette'] += 1
            miei = []
            for t in v.get('etymology_templates') or []:
                a = t.get('args') or {}
                if t.get('name') in ('ety', 'etymon') and re.search(r'\w', a.get('id') or ''):
                    miei.append(('etymon', a['id']))
                elif t.get('name') == 'etymid' and re.search(r'\w', a.get('2') or ''):
                    miei.append(('etymid', a['2']))
                try:
                    trovati = list(termini(t, l))
                except Exception:
                    conti['modelli non letti'] += 1
                    continue
                for lt, x, ident in trovati:
                    if not lt or not x or not ident or not re.search(r'\w', ident) or x.strip().startswith('*'):
                        continue
                    conti['citazioni'] += 1
                    g.write('\t'.join(pulito(y) for y in (l, w, en, pos, t.get('name'), codice_lingua(lt), x, ident)) + '\n')
            for s in v.get('senses') or []:
                for x in s.get('senseid') or []:
                    miei.append(('senseid', re.sub('^' + re.escape(l) + ':', '', str(x))))
            for fonte, x in dict.fromkeys(miei):
                conti[f'identificativi {fonte}'] += 1
                f.write('\t'.join(pulito(y) for y in (l, w, en, pos, fonte, x)) + '\n')
    print(json.dumps(dict(conti), ensure_ascii=False))
