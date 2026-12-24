"""Giro diagnostico, su un ramo da non unire: le citazioni protoslave di tutte le lingue, dal dump grezzo di Kaikki, per
misurare la regola dell'acuto (nome_pagina('sla-pro', …): ś è una consonante, á una vocale accentata) prima di scriverla.

  citazioni_slapro.tsv   ogni termine protoslavo citato da un modello d'etimologia: lingua e pagina che cita, numero
                         d'etimologia, modello, termine com'è scritto, identificativo
  citazioni_gen.tsv      i termini senza lingua protoslava delle stesse voci non servono: solo le voci grezze qui sotto
  grezze_acuto.jsonl     le voci intere delle pagine di PAGINE, e quelle che citano una parola di PAROLE (con s o con ś)

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F -f <(python3 diagnosi_acuto.py schemi) | python3 diagnosi_acuto.py leggi cartella"""
import json
import os
import re
import sys
import unicodedata
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filtra  # noqa: E402
from wiktionary import CATENA, codice_lingua  # noqa: E402

AFFISSI = {'af', 'affix', 'suffix', 'prefix', 'confix', 'compound', 'blend', 'suf', 'pre', 'com', 'con', 'surf'}
CONFRONTI = {'cog', 'cognate', 'ncog', 'noncog', 'm', 'mention', 'l', 'link', 'm+', 'll'}
PAGINE = {'весь', 'вьсь', 'вес', 'wiesz', 'wieś', 'вхе', 'вьхе', 'сав', 'sav', 'ves', 'vse', 'все', 'сиот', 'сив', 'сед', 'сѣдъ', 'сѣръ'}
# le undici pagine con ś e le parole corrispondenti, scritte con s, senza segni
RADICI = ('vьsь', 'vьsak', 'vьsam', 'vьseg', 'vьsěm', 'vьsǫd', 'vьsьd', 'vьsьn', 'vьsem', 'vьsesl', 'vьsev', 'vьsel', 'sěd', 'sěp', 'sěr')


def nudo(t):
    """Il termine senza acuto, grave, circonflesso e gli altri accenti, e con s al posto di ś."""
    return unicodedata.normalize('NFC', ''.join(c for c in unicodedata.normalize('NFD', t.lstrip('*')) if c not in '\u0301\u0300\u030f\u0311\u0302\u0303\u0304\u0306\u030b'))


def termini(t, lingua_voce):
    """(lingua, termine, identificativo) di ogni termine citato dal modello, anche annidato."""
    n, a = t.get('name'), t.get('args') or {}
    if n in CATENA or n == 'root':
        for i, k in enumerate(('3', '4', '5', '6')) if n == 'root' else ((0, '3'), (0, '4')):
            x = a.get(k)
            if x:
                testo, mod = filtra.scomponi(x)
                yield a.get('2'), testo, mod.get('id') or a.get(f'id{i + 1}') or (a.get('id') if i == 0 else None)
    elif n in CONFRONTI:
        for k in ('2', '3'):
            if a.get(k):
                yield a.get('1'), filtra.scomponi(a[k])[0], a.get('id')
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
    else:
        # ogni altro modello che nomina il protoslavo: il primo argomento con l'asterisco
        for k, x in a.items():
            if isinstance(x, str) and x.startswith('*') and 'sla-pro' in (a.get('1'), a.get('2')):
                yield 'sla-pro', x, a.get('id')


if sys.argv[1] == 'schemi':
    print('sla-pro')
    for sp in (' ', ''):
        for p in sorted(PAGINE):
            print(f'"word":{sp}"{p}"')
else:
    dove = sys.argv[2]
    os.makedirs(dove, exist_ok=True)
    conti = Counter()
    with open(os.path.join(dove, 'citazioni_slapro.tsv'), 'w', encoding='utf-8') as f, \
            open(os.path.join(dove, 'grezze_acuto.jsonl'), 'w', encoding='utf-8') as g:
        for riga in sys.stdin:
            try:
                v = json.loads(riga)
            except ValueError:
                continue
            w, l = v.get('word'), v.get('lang_code') or ''
            if not w:
                continue
            conti['voci lette'] += 1
            interessa = w in PAGINE or (l == 'sla-pro' and nudo(w).startswith(RADICI))
            for t in v.get('etymology_templates') or []:
                try:
                    trovati = list(termini(t, l))
                except Exception as e:      # un modello scritto in un modo che non leggiamo: si conta e si va avanti
                    conti['modelli non letti'] += 1
                    continue
                for lt, x, ident in trovati:
                    if not lt or not x or codice_lingua(lt) != 'sla-pro':
                        continue
                    conti['citazioni'] += 1
                    f.write('\t'.join(re.sub(r'\s+', ' ', str(y or '')) for y in (
                        l, w, v.get('etymology_number') or '', t.get('name'), x.strip(), ident)) + '\n')
                    if nudo(x.strip()).startswith(RADICI):
                        interessa = True
            if interessa:
                conti['voci grezze'] += 1
                for c in ('sounds', 'translations', 'hyphenations', 'categories', 'inflection_templates', 'forms'):
                    if c != 'forms':
                        v.pop(c, None)
                v['forms'] = [x for x in v.get('forms') or [] if 'canonical' in (x.get('tags') or [])]
                g.write(json.dumps(v, ensure_ascii=False) + '\n')
    print(json.dumps(dict(conti), ensure_ascii=False))
