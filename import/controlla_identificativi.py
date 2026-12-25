#!/usr/bin/env python3
"""Le parole ricostruite citate con e senza un identificativo (*kʷetwóres dalle pagine sanscrite, *kʷetwóres@four da
quelle greche): la regola che ne fa una voce sola (unisci_identificativi() in wiktionary.py) unisce parole uguali o omografi?

Le decisioni del giro si confrontano con le coppie lette a mano una per una (esempio/identificativi_letti.tsv: chiave con
l'identificativo, giudizio, glossa della pagina, perché). Il giudizio è «stessa» parola, «omografo» o «dubbia». Il 24 dicembre
2026 sono lette tutte le 301 coppie che il pacchetto teneva in due voci e le 51 unioni di prima che la regola nuova disfa:
non è un campione, e la regola è scritta su di loro. Poi le altre 136 che la regola decideva, e che non aveva visto. Le
coppie che i dump portano dopo sono elencate qui come «da leggere» finché non entrano nel file; quelle in cui la pagina letta
si dà proprio quell'identificativo non servono. Una parola citata con più identificativi, se la pagina ha più etimologie,
resta com'è, per scelta: le sue coppie «stessa» si contano a parte, non tra le decisioni contro il giudizio.

    python3 controlla_identificativi.py dati/it/tsv/identificativi.tsv esempio/identificativi_letti.tsv
"""
import sys
from collections import Counter

righe = lambda f: [r.rstrip('\n').split('\t') for r in open(f, encoding='utf-8') if r.strip()]


def main():
    # non le grafie di prima delle parole protoslave, con la s o con la quantità (*sědъ → *śědъ, *dōlto@chisel → *dolto)
    decise = [c for c in righe(sys.argv[1]) if '@' in c[0] and c[2] != 'scritta_con_la_quantita']
    lette = {c[0]: c[1] for c in righe(sys.argv[2])}
    conti = {'unite': Counter(), 'distinte': Counter()}
    regole, sbagliate, da_leggere, con_piu = Counter(), [], [], 0
    for k, dove, regola in decise:
        # unita alla voce di un'altra etimologia della pagina (*lěpъ@beautiful → *lěpъ:2): dalla prima è distinta
        esito = 'unite' if dove == k.split('@')[0] else 'distinte'
        regole[esito, regola] += 1
        giudizio = lette.get(k)
        if giudizio:
            conti[esito][giudizio] += 1
            if giudizio == 'stessa' and regola == 'uno_di_piu':
                con_piu += 1
            elif giudizio == ('omografo' if esito == 'unite' else 'stessa'):
                sbagliate.append(f'{k[7:]} ({esito}: {regola})')
        elif regola != 'della_pagina_letta':
            da_leggere.append(f'{k[7:]} ({esito}: {regola})')
    parte = lambda e: ', '.join(f'{n} {g}' for g, n in conti[e].most_common()) or 'nessuna'
    n = Counter(e for e, _ in regole.elements())
    print(f"identificativi di parole ricostruite: {n['unite']} uniti, {n['distinte']} distinti; tra le coppie lette a mano, "
          f"{sum(conti['unite'].values())} unite ({parte('unite')}) e {sum(conti['distinte'].values())} distinte ({parte('distinte')}); "
          f'decisioni contro il giudizio {len(sbagliate)}, coppie da leggere {len(da_leggere)}; della stessa parola, ma distinte '
          f'perché gli identificativi sono più di uno: {con_piu}')
    for (esito, regola), quante in sorted(regole.items(), key=lambda x: (x[0][0] == 'distinte', -x[1])):
        print(f'  {esito}, {regola.replace("_", " ")}: {quante}')
    for nome, elenco in (('contro il giudizio', sbagliate), ('da leggere', da_leggere)):
        for x in elenco[:200]:
            print(f'  {nome}: {x}')


if __name__ == '__main__':
    main()
