"""Giro diagnostico, su un ramo da non unire: le parole protoslave citate con macron, doppio acuto o breve (*dāvati, *őlkota,
*licemĕrъ) e la stessa parola senza il segno, dal dump grezzo di Kaikki, per leggere le coppie prima di unirle.

  pagine_slapro.tsv   ogni sezione di ogni pagina protoslava: titolo, numero d'etimologia, parte del discorso, testata,
                      sensi, identificativi, inizio dell'etimologia
  pagine.jsonl        le sezioni intere delle pagine delle parole di diagnosi_quantita.txt
  citazioni.jsonl     le voci che citano una di quelle parole, con o senza segno: lingua, parola, sensi, etimologia, modelli

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F sla-pro | python3 diagnosi_quantita.py cartella"""
import json
import os
import re
import sys
import unicodedata
from collections import Counter

QUI = os.path.dirname(os.path.abspath(__file__))
SEGNI = '\u0301\u0300\u030f\u0311\u0302\u0303\u0304\u030b'


def nudo(t):
    """Il termine senza segni sopra le vocali, e con ě al posto di ĕ."""
    out, lettera = [], ''
    for ch in unicodedata.normalize('NFD', t.strip().lstrip('*').split('#')[0]):
        if not unicodedata.combining(ch):
            lettera = ch
        elif ch in SEGNI and lettera in 'aeiouyrlъьAEIOUY':
            continue
        elif ch == '\u0306' and lettera in 'eE':
            ch = '\u030c'
        out.append(ch)
    return unicodedata.normalize('NFC', ''.join(out))


bersagli = {r.strip() for r in open(os.path.join(QUI, 'diagnosi_quantita.txt'), encoding='utf-8') if r.strip()}
dove = sys.argv[1]
os.makedirs(dove, exist_ok=True)
conti = Counter()
uno = lambda x: re.sub(r'\s+', ' ', str(x or '')).strip()
with open(os.path.join(dove, 'pagine_slapro.tsv'), 'w', encoding='utf-8') as fp, \
        open(os.path.join(dove, 'pagine.jsonl'), 'w', encoding='utf-8') as fg, \
        open(os.path.join(dove, 'citazioni.jsonl'), 'w', encoding='utf-8') as fc:
    for riga in sys.stdin:
        try:
            v = json.loads(riga)
        except ValueError:
            continue
        w, l = v.get('word'), v.get('lang_code') or ''
        if not w:
            continue
        conti['voci lette'] += 1
        tpl = v.get('etymology_templates') or []
        sensi = [uno(' / '.join(s.get('glosses') or [])) for s in v.get('senses') or []]
        testo = uno(v.get('etymology_text'))
        if l == 'sla-pro':
            conti['sezioni protoslave'] += 1
            ident = [f"{t['name']}={(t.get('args') or {}).get('id') or (t.get('args') or {}).get('2')}" for t in tpl
                     if t.get('name') in ('etymon', 'ety', 'etymid') and ((t.get('args') or {}).get('id') or t.get('name') == 'etymid')]
            ident += [f'senseid={x}' for s in v.get('senses') or [] for x in s.get('senseid') or []]
            testata = uno(' ; '.join(t.get('expansion') or '' for t in v.get('head_templates') or []))
            fp.write('\t'.join((w, uno(v.get('etymology_number')), uno(v.get('pos')), testata[:120], ' | '.join(sensi)[:500],
                                ', '.join(ident), testo[:300])) + '\n')
            if nudo(w) in bersagli:
                conti['sezioni delle parole'] += 1
                for c in ('sounds', 'translations', 'hyphenations', 'categories', 'inflection_templates', 'forms', 'etymology_links'):
                    v.pop(c, None)
                for s in v.get('senses') or []:
                    for c in ('categories', 'links', 'wikipedia'):
                        s.pop(c, None)
                fg.write(json.dumps(v, ensure_ascii=False) + '\n')
        citati = []
        for t in tpl:
            a = t.get('args') or {}
            blocco = json.dumps(a, ensure_ascii=False)
            if 'sla-pro' in blocco and any(nudo(x) in bersagli for x in re.findall(r"\*[^\s<>,;/\"\\|()]+(?: [^\s<>,;/\"\\|()]+)?", blocco)
                                           for x in (x, x.split(' ')[0])):
                citati.append({'n': t.get('name'), 'a': a, 'e': (t.get('expansion') or '')[:300]})
        if citati:
            conti['voci che citano'] += 1
            fc.write(json.dumps({'l': l, 'w': w, 'en': v.get('etymology_number'), 'p': v.get('pos'), 'g': sensi[:4], 't': testo[:900],
                                 'c': citati}, ensure_ascii=False) + '\n')
print(json.dumps(dict(conti), ensure_ascii=False))
