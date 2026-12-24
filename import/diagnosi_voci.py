"""Giro diagnostico, su un ramo da non unire: dal dump grezzo di Kaikki (tutte le lingue), in un passaggio solo,
quello che serve a misurare tre regole prima di scriverle:

  ricostruite.tsv    ogni sezione di una pagina Reconstruction: con gli identificativi che la pagina si dà ({{etymon}} e
                     {{ety}} con id=, {{etymid}}, {{senseid}}): il nodo generico e quello con l'identificativo sono la stessa parola?
  la_omografi.tsv    le pagine latine che sono insieme un lemma e il participio di un verbo (victus, da vīvō e da vincō)
  citazioni_la.tsv   chi cita quelle pagine, con la forma, la glossa e il testo intorno
  grezze.jsonl       le voci di parole.tsv (lingua, parola), per leggerle e per il banco di prova

  gunzip < raw-wiktextract-data.jsonl.gz | grep -F -f <(python3 diagnosi_voci.py schemi parole.tsv) \\
    | python3 diagnosi_voci.py leggi parole.tsv cartella"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import filtra  # noqa: E402
from wiktionary import CATENA, nome_pagina  # noqa: E402

AFFISSI = {'af', 'affix', 'suffix', 'prefix', 'confix', 'compound', 'blend', 'suf', 'pre', 'com', 'con', 'surf'}


def leggi_parole(percorso):
    return {tuple(r.rstrip('\n').split('\t')[:2]) for r in open(percorso, encoding='utf-8') if '\t' in r}


def pulito(x, n=200):
    return re.sub(r'\s+', ' ', str(x or ''))[:n]


def canonica(v):
    testa = ((v.get('head_templates') or [{}])[0].get('expansion') or '')
    return next((f['form'] for f in (v.get('forms') or []) if 'canonical' in (f.get('tags') or [])), None) \
        or testa.split(' (')[0].split(' ')[0]


def identificativi(v):
    """Gli identificativi della sezione, per fonte."""
    out = defaultdict(list)
    for t in v.get('etymology_templates') or []:
        a = t.get('args') or {}
        if t.get('name') in ('ety', 'etymon') and (a.get('id') or '').strip():
            out['etymon'].append(a['id'].strip())
        if t.get('name') == 'etymid' and (a.get('2') or '').strip():
            out['etymid'].append(a['2'].strip())
    for s in v.get('senses') or []:
        for x in s.get('senseid') or []:
            out['senseid'].append(str(x))
    return {k: list(dict.fromkeys(x)) for k, x in out.items()}


def schemi(parole):
    """Le stringhe fisse del primo filtro (grep -F), con e senza lo spazio dopo i due punti."""
    for sp in (' ', ''):
        yield f'"original_title":{sp}"Reconstruction:'
        yield f'"lang_code":{sp}"la"'
        yield f'"2":{sp}"la"'
        for _, w in sorted(parole):
            yield f'"word":{sp}{json.dumps(w, ensure_ascii=False)}'
            yield f'"word":{sp}{json.dumps(w)}'


def leggi(parole, cartella):
    os.makedirs(cartella, exist_ok=True)
    ric = open(f'{cartella}/ricostruite.tsv', 'w', encoding='utf-8')
    grezze = open(f'{cartella}/grezze.jsonl', 'w', encoding='utf-8')
    citazioni = open('/tmp/citazioni_tutte.tsv', 'w', encoding='utf-8')
    latine = defaultdict(list)          # pagina → sezioni
    conti = Counter()
    esempi_id = Counter()
    for riga in sys.stdin:
        try:
            v = json.loads(riga)
        except ValueError:
            conti['righe non lette'] += 1
            continue
        lingua, parola = v.get('lang_code'), v.get('word')
        if not lingua or not parola:
            conti['senza lingua o parola'] += 1
            continue
        conti['righe'] += 1
        etimn = str(v.get('etymology_number') or '')
        sensi = v.get('senses') or []
        glossa = next((g for s in sensi for g in (s.get('glosses') or [])[:1]), '')
        tpl = v.get('etymology_templates') or []
        testo = v.get('etymology_text') or ''
        if (v.get('original_title') or '').startswith('Reconstruction:'):
            ident = identificativi(v)
            conti['ricostruite'] += 1
            for k in ident:
                conti[f'ricostruite con {k}'] += 1
            ric.write('\t'.join((lingua, parola, etimn, v.get('pos') or '', '|'.join(ident.get('etymon', [])),
                                 '|'.join(ident.get('etymid', [])), '|'.join(ident.get('senseid', [])), pulito(glossa, 120),
                                 pulito(testo, 200), ','.join(t.get('name') or '' for t in tpl)[:200],
                                 str(len(v.get('descendants') or [])))) + '\n')
        if (lingua, parola) in parole:
            conti['grezze'] += 1
            v2 = {k: x for k, x in v.items() if k not in ('translations', 'descendants', 'derived', 'related', 'sounds', 'categories',
                                                          'hyphenations', 'wikipedia', 'inflection_templates', 'synonyms', 'antonyms',
                                                          'coordinate_terms', 'hypernyms', 'hyponyms', 'forms')}
            v2['descendants'] = (v.get('descendants') or [])[:6]
            v2['forms'] = [f for f in v.get('forms') or [] if {'canonical', 'romanization', 'participle'} & set(f.get('tags') or [])][:8]
            for s in v2.get('senses') or []:
                s.pop('examples', None)
                s.pop('categories', None)
                s.pop('links', None)
            grezze.write(json.dumps(v2, ensure_ascii=False) + '\n')
        if lingua == 'la' and not (v.get('original_title') or '').startswith('Reconstruction:'):
            filtra.LINGUA = 'la'
            flessa = filtra.forma_flessa(v)
            lf = filtra.lemma_della_forma(v) if flessa else None
            latine[nome_pagina('la', parola)].append((etimn, v.get('pos') or '', canonica(v), 'forma' if flessa else 'lemma',
                                                      (lf or ('', []))[0], ','.join((lf or ('', []))[1])[:80], pulito(glossa, 100),
                                                      pulito(testo, 160)))
            conti['latine flesse' if flessa else 'latine lemmi'] += 1
        # le citazioni di parole latine nelle etimologie di tutte le lingue
        for t in tpl:
            n, a = t.get('name'), t.get('args') or {}
            termini = []
            if n in CATENA and a.get('2') == 'la':
                termini = [(a.get('3'), a.get('4') or a.get('alt'), a.get('5') or a.get('t') or a.get('gloss'), a.get('id'))]
            elif n in AFFISSI and a.get('1') == 'la':
                termini = [(x, a.get(f'alt{int(k) - 1}'), a.get(f't{int(k) - 1}'), a.get(f'id{int(k) - 1}'))
                           for k, x in a.items() if k.isdigit() and int(k) >= 2 and x]
            elif n in filtra.MENZIONI and a.get('1') == 'la':
                termini = [(a.get('2'), a.get('3'), a.get('4') or a.get('t'), a.get('id'))]
            for termine, alt, g, ident in termini:
                termine = re.sub(r'<[^<>]*>', '', termine or '').strip()
                if not termine or termine == '-' or termine.startswith('*'):
                    continue
                e = t.get('expansion') or ''
                i = testo.find(e) if e else -1
                prima, dopo = (testo[max(0, i - 60):i], testo[i + len(e):i + len(e) + 90]) if i >= 0 else ('', '')
                citazioni.write('\t'.join((nome_pagina('la', termine), lingua, parola, etimn, v.get('pos') or '', n, pulito(termine, 60),
                                           pulito(alt, 60), pulito(g, 60), pulito(ident, 40), pulito(prima), pulito(dopo),
                                           pulito(glossa, 60))) + '\n')
    ric.close()
    grezze.close()
    citazioni.close()
    # le pagine latine con un lemma e un participio di un verbo sulla stessa pagina
    doppie = set()
    with open(f'{cartella}/la_omografi.tsv', 'w', encoding='utf-8') as f:
        for pagina in sorted(latine):
            sez = latine[pagina]
            if any(s[3] == 'lemma' for s in sez) and any(s[3] == 'forma' and 'participle' in (s[5] + ' ' + s[6]).lower() for s in sez):
                doppie.add(pagina)
                for s in sez:
                    f.write('\t'.join((pagina, *s)) + '\n')
    conti['pagine latine lemma e participio'] = len(doppie)
    with open(f'{cartella}/citazioni_la.tsv', 'w', encoding='utf-8') as f:
        for r in open('/tmp/citazioni_tutte.tsv', encoding='utf-8'):
            conti['citazioni latine'] += 1
            if r.split('\t', 1)[0] in doppie:
                conti['citazioni di quelle pagine'] += 1
                f.write(r)
    print(json.dumps(dict(conti), ensure_ascii=False))


if __name__ == '__main__':
    if sys.argv[1] == 'schemi':
        print('\n'.join(schemi(leggi_parole(sys.argv[2]))))
    else:
        leggi(leggi_parole(sys.argv[2]), sys.argv[3])
