#!/usr/bin/env python3
"""Le parole ricostruite con omografe (*kupiti «to pile» e *kupiti@buy): le scelte di precisa_omografi_ricostruiti() in
wiktionary.py sono giuste? La misura di ogni regola, sugli archi in cui l'omografa l'ha dichiarata la citazione, e il
confronto con gli archi letti a mano uno per uno (esempio/omografi_ricostruiti_letti.tsv: chi cita, omografa, giudizio
«giusta», «sbagliata» o «dubbia» su quell'omografa, glossa di chi cita, glossa dell'omografa, perché). Il 28 dicembre 2026
sono letti tutti gli archi spostati, non un campione, e tutti quelli su cui le regole tacciono. Quelli che i dump portano
dopo sono elencati qui come «da leggere» finché non entrano nel file.

Restano sulla prima omografa gli archi che le regole non decidono (una regola con meno di 50 prove, due regole in contrasto,
un'etimologia della pagina che nel dizionario non è una voce) e quelli muti, su cui nessuna regola dice niente. Se la lettura
non li dà giusti dove sono, vanno nella lista di lavoro, gruppo «Omografa da scegliere»
(db/aggiornamenti/2026-12-28-omografi-ricostruiti.sql): --sql ne scrive le righe.

    python3 controlla_omografi_ricostruiti.py dati/it/tsv/omografi_ricostruiti.tsv dati/it/rapporto_parser.json esempio/omografi_ricostruiti_letti.tsv [--sql]
"""
import json
import sys
from collections import Counter

REGOLE = {'elenchi': 'gli elenchi della pagina', 'glossa': 'la glossa della citazione', 'trasmessi': 'i sensi della parola trasmessa',
          'derivati': 'i sensi del derivato', 'figli': 'le parole che ne vengono'}
NON_DECISI = {'in_attesa': 'in attesa di 50 prove', 'in_contrasto': 'in contrasto', 'senza_voce': "di un'etimologia che non è una voce"}
righe = lambda f: [r.rstrip('\n').split('\t') for r in open(f, encoding='utf-8') if r.strip() and not r.startswith('#')]
nudo = lambda k: k.removeprefix('enwikt:')


def scrivi_sql(archi, lette):
    """Le righe del gruppo «Omografa da scegliere»: chi cita, l'etimo di ora, il suggerimento per la redazione."""
    corta = lambda g: (g[:70].rsplit(' ', 1)[0] + '…') if len(g) > 70 else g
    for esito, chi, g_chi, etimo, g_etimo, dove, g_dove, regole in archi:
        giudizio, *_, perche_letta = lette.get((chi, dove), ('', '', '', ''))
        # sbagliata la proposta di una regola, l'arco è giusto dov'è; un arco muto è da scegliere se è sbagliata la prima
        if esito not in (*NON_DECISI, 'mute') or (giudizio != 'sbagliata' if esito == 'mute' else giudizio == 'sbagliata'):
            continue
        dette = ' e '.join(REGOLE[x.split('=')[0]] for x in regole.split(',') if x)
        base = etimo.split(':', 2)[2].split('@')[0]
        if esito == 'in_contrasto':
            perche = f'{dette} dicono due omografe diverse'
        elif esito == 'mute':
            perche = 'le regole non dicono niente'
        elif esito == 'senza_voce':
            perche = f"secondo {dette} è l'etimologia {dove} della pagina, che nel dizionario non è una voce"
        else:
            perche = f'secondo {dette} è {dove.split(":", 2)[2]} «{corta(g_dove)}»'
        testo = f'Wiktionary cita {base} senza dire quale, e l\'arco va alla prima, «{corta(g_etimo)}»: {perche}.' + (
            f' {perche_letta[0].upper()}{perche_letta[1:]}.' if perche_letta else '')
        print("  ('" + "', '".join(x.replace("'", "''") for x in (chi, etimo, testo.replace("'", '’'))) + "'),")


def main():
    archi, st, lette = righe(sys.argv[1]), json.load(open(sys.argv[2])), {(c[0], c[1]): c[2:] for c in righe(sys.argv[3])}
    if '--sql' in sys.argv:
        return scrivi_sql(archi, {k: tuple(v) + ('',) * (4 - len(v)) for k, v in lette.items()})
    conto = lambda x: st.get(f'omografi_ricostruiti_{x}', 0)
    giudizi, mute, sbagliate, da_leggere, non_decisi = Counter(), Counter(), [], [], Counter()
    for esito, chi, g_chi, etimo, g_etimo, dove, g_dove, regole in archi:
        if esito == 'discorde_sul_banco':
            continue
        giudizio = lette.get((chi, dove), ('',))[0]
        riga = f'{nudo(chi)} «{g_chi[:60]}» < {nudo(dove)} «{g_dove[:60]}» ({regole}), non {nudo(etimo)} «{g_etimo[:60]}»'
        if esito in NON_DECISI:
            non_decisi[esito] += 1
        elif esito == 'mute':
            mute[giudizio or 'da leggere'] += 1
            riga = f'{nudo(chi)} «{g_chi[:60]}» < {nudo(etimo)} «{g_etimo[:60]}»'
        else:
            giudizi[giudizio or 'da leggere'] += 1
            if giudizio == 'sbagliata':
                sbagliate.append(riga)
        if not giudizio:
            da_leggere.append(f'[{esito}] {riga}')
    quanti = lambda c: ', '.join(f'{n} {g}' for g, n in c.most_common()) or 'nessuno'
    print(f"omografe di parole ricostruite: {conto('gruppi')} parole, {conto('generici')} citazioni generiche; spostati {conto('spostati')} archi "
          f"({quanti(giudizi)}), confermati {conto('confermati')}, muti {conto('mute')} (la prima: {quanti(mute)}); non decisi "
          f"{sum(non_decisi.values())} (" + ', '.join(f'{NON_DECISI[e]} {n}' for e, n in non_decisi.most_common()) + ')')
    print(f"  banco: {conto('banco')} archi dichiarati; " + '; '.join(
        f"{x} {conto(x + '_concorde')} su {conto(x + '_concorde') + conto(x + '_discorde')}" for x in REGOLE))
    print(f'  contro il giudizio {len(sbagliate)}, archi da leggere {len(da_leggere)}')
    for nome, elenco in (('contro il giudizio', sbagliate), ('da leggere', da_leggere)):
        for x in elenco[:300]:
            print(f'  {nome}: {x}')


if __name__ == '__main__':
    main()
