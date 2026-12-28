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

Con --parole, le parole attestate: l'identificativo con cui una pagina cita un omografo (libellus < liber<id:book>, liber²)
decide l'omografo (omografo_dichiarato() in wiktionary.py). Gli archi che la regola sposta, letti a mano il 28 dicembre 2026
(esempio/identificativi_parole_letti.tsv: fonte, voce, omografo dichiarato, identificativo, giudizio), stanno ancora lì?

    python3 controlla_identificativi.py --parole dati/it/tsv esempio/identificativi_parole_letti.tsv
"""
import re
import sys
from collections import Counter, defaultdict

righe = lambda f: [r.rstrip('\n').split('\t') for r in open(f, encoding='utf-8') if r.strip()]


def main():
    decise = [c for c in righe(sys.argv[1]) if '@' in c[0]]      # non le parole protoslave scritte con la s (*sědъ → *śědъ)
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


def parole_attestate(cartella, file_letti):
    letti = [c for c in righe(file_letti) if not c[0].startswith('#')]
    voci, accolte, etimi = {c[1] for c in letti}, set(), defaultdict(set)
    for riga in open(f'{cartella}/ipotesi.tsv', encoding='utf-8'):
        c = riga.rstrip('\n').split('\t')
        if c[1] in voci and c[3] == 'accolta':
            accolte.add(c[0])
    for riga in open(f'{cartella}/relazioni.tsv', encoding='utf-8'):
        c = riga.rstrip('\n').split('\t')
        if c[1] in accolte:
            etimi[c[2]].add(c[3])
    parola = lambda k: re.sub(r':\d+$', '', k)
    conti, elenco = defaultdict(Counter), []
    for fonte, voce, omografo, ident, giudizio, *_ in letti:
        altri = sorted(e for e in etimi[voce] if parola(e) == parola(omografo))
        dove = 'dichiarato' if omografo in etimi[voce] else 'altro' if altri else 'senza'
        conti[giudizio][dove] += 1
        if giudizio == 'giusto' and dove != 'dichiarato':
            elenco.append(f"{fonte}, {voce[7:]} < {omografo[7:]} ({ident}): "
                          + (f'sta su {altri[0][7:]}' if altri else f"viene da {', '.join(sorted(e[7:] for e in etimi[voce])) or 'niente'}"))
    n = conti['giusto']
    print(f"identificativi di parole attestate: dei {sum(n.values())} archi letti come giusti {n['dichiarato']} sull'omografo dichiarato, "
          f"{n['altro']} su un altro omografo, {n['senza']} senza più quella parola tra gli etimi; letti come sbagliati o dubbi "
          f"{sum(sum(c.values()) for g, c in conti.items() if g != 'giusto')}")
    for x in elenco[:100]:
        print(f'  {x}')


if __name__ == '__main__':
    parole_attestate(*sys.argv[2:4]) if sys.argv[1] == '--parole' else main()
