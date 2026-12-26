#!/usr/bin/env python3
"""Porta i registri del pacchetto sulle voci rimaste, quando il parser fa una voce sola di due parole ricostruite
(*kʷetwóres@four → *kʷetwóres, unisci_identificativi()): definizioni, traduzioni, campi di senso e aree stanno sotto la
chiave della voce che non c'è più, e l'import non le troverebbe.

Una voce ha una riga sola per registro. Se ne hanno una tutte e due le voci, delle definizioni e delle traduzioni resta
quella nata dalla glossa che la voce ha ora (l'import scarta le altre), poi quella che vale per ogni glossa; ma tra le righe
che valgono una definizione non cede il posto a una sola traduzione (*snusós aveva la definizione, *snusós@daughter-in-law
solo «nuora»). Dei campi e delle aree quella piena, prima della voce rimasta. Le definizioni che non valgono più si scrivono nel registro del giro: si
riscrivono sulla glossa nuova. Ripeterlo non cambia niente.

    python3 rimappa_registri.py identificativi.tsv lessemi.tsv ../dati
"""
import gzip
import os
import subprocess
import sys
from collections import defaultdict

# registro → se la riga vale solo per la glossa della seconda colonna
REGISTRI = {'definizioni': True, 'glosse_tradotte': True, 'campi_radici': False, 'aree_radici': False}


def scegli(candidate, glossa):
    """La riga che resta e se vale: candidate sono le righe della voce rimasta e di quelle unite, in quest'ordine."""
    if glossa is None:
        return next((c for c in candidate if c[2]), candidate[0]), True
    valide = [c for c in candidate if c[1] == glossa] + [c for c in candidate if not c[1]]
    if not valide:
        return candidate[0], False
    return next((c for c in valide if len(c) > 3 and c[3]), valide[0]), True      # la quarta colonna è la definizione


def main():
    unite, lessemi, cartella = sys.argv[1:4]
    destinazione = {k: dove for k, dove, _ in (r.rstrip('\n').split('\t') for r in open(unite, encoding='utf-8')) if dove}
    interessate = set(destinazione.values())
    glossa = {}
    for r in open(lessemi, encoding='utf-8'):
        c = r.rstrip('\n').split('\t')
        if c[0] in interessate:
            glossa[c[0]] = '' if c[7] == '\\N' else c[7]
    for nome, con_glossa in REGISTRI.items():
        percorso = os.path.join(cartella, f'{nome}.tsv.gz')
        righe, prese = {}, defaultdict(list)
        with gzip.open(percorso, 'rt', encoding='utf-8') as f:
            for r in f:
                c = r.rstrip('\n').split('\t')
                if c[0] in destinazione:
                    prese[destinazione[c[0]]].append(c)
                else:
                    righe[c[0]] = c
        cadute = []
        for dove in sorted(interessate):
            candidate = ([righe[dove]] if dove in righe else []) + sorted(prese[dove])
            if not candidate:
                continue
            scelta, vale = scegli(candidate, glossa.get(dove, '') if con_glossa else None)
            righe[dove] = [dove] + scelta[1:]
            if not vale:
                cadute.append(f"{dove[7:]} «{glossa.get(dove, '')}», non «{scelta[1]}» ({scelta[2]})")
        portate = sum(map(len, prese.values()))
        print(f'  {nome}: {portate} righe portate sulla voce rimasta' + (f', {len(cadute)} nate da un’altra glossa' if con_glossa else ''))
        if nome == 'definizioni':
            for x in cadute:
                print(f'    da riscrivere: {x}')
        if portate:
            testo = ''.join('\t'.join(righe[k]) + '\n' for k in sorted(righe))
            with open(percorso, 'wb') as out:
                subprocess.run(['gzip', '-9', '-n', '-c'], input=testo.encode('utf-8'), stdout=out, check=True)


if __name__ == '__main__':
    main()
