#!/usr/bin/env python3
"""Porta i registri del pacchetto sulle voci di oggi. Definizioni, traduzioni, campi di senso e aree stanno sotto la chiave
che la voce aveva quando sono stati scritti; se la chiave cambia, l'import non li trova. Cambia in due casi.

1. Il parser fa una voce sola di due parole ricostruite (*kʷetwóres@four → *kʷetwóres, unisci_identificativi()), e lo dice
identificativi.tsv. Una voce ha una riga sola per registro. Se ne hanno una tutte e due le voci, delle definizioni e delle
traduzioni resta quella nata dalla glossa che la voce ha ora (l'import scarta le altre), poi quella che vale per ogni glossa;
ma tra le righe che valgono una definizione non cede il posto a una sola traduzione (*snusós aveva la definizione,
*snusós@daughter-in-law solo «nuora»). Dei campi e delle aree quella piena, prima della voce rimasta. Le definizioni che non
valgono più si scrivono nel registro del giro: si riscrivono sulla glossa nuova.

2. Il parser scrive in un altro modo il titolo della stessa pagina (nome_pagina(): *podòba → *podoba, *ʾabal- → *ʔabal-), e
la chiave di prima non è in nessun elenco: 178 aree erano rimaste indietro così (26 dicembre 2026). Una riga orfana, la cui
chiave non è una voce, prova allora la chiave di oggi, e passa alla voce solo se quella voce c'è, non ha una riga sua ed è
chiaro che è lei (voce_di_oggi()). I campi e le aree portati si scrivono nel registro del giro, da rileggere con la glossa di
oggi (*mьrzěti «to loathe, to abhor» era tra gli «elementi»), e così le righe che non si sa a chi dare.

Ripeterlo non cambia niente.

    python3 rimappa_registri.py identificativi.tsv lessemi.tsv ../dati
"""
import gzip
import os
import re
import subprocess
import sys
from collections import defaultdict

from controlla_sensi import legate, parole
from wiktionary import chiave, nome_pagina

# registro → se la riga vale solo per la glossa della seconda colonna
REGISTRI = {'definizioni': True, 'glosse_tradotte': True, 'campi_radici': False, 'aree_radici': False}
CHIAVE = re.compile(r'enwikt:([^:]+):(.+?)(?::(\d+))?(?:@(.*))?')         # lingua, lemma, numero d'omografo, identificativo


def leggi(percorso):
    with gzip.open(percorso, 'rt', encoding='utf-8') as f:
        for r in f:
            yield r.rstrip('\n').split('\t')


def scegli(candidate, glossa):
    """La riga che resta e se vale: candidate sono le righe della voce rimasta e di quelle unite, in quest'ordine."""
    if glossa is None:
        return next((c for c in candidate if c[2]), candidate[0]), True
    valide = [c for c in candidate if c[1] == glossa] + [c for c in candidate if not c[1]]
    if not valide:
        return candidate[0], False
    return next((c for c in valide if len(c) > 3 and c[3]), valide[0]), True      # la quarta colonna è la definizione


def chiave_di_oggi(k):
    """La chiave che la stessa parola avrebbe oggi: il lemma come lo scrive nome_pagina(), con il suo numero e il suo
    identificativo. Una chiave del Perseus resta com'è."""
    m = CHIAVE.fullmatch(k)
    if not m:
        return k
    lingua, lemma, numero, ident = m.groups()
    return chiave(lingua, nome_pagina(lingua, lemma), int(numero or 1)) + (f'@{ident}' if ident else '')


def voce_di_oggi(oggi, originale, glossa, omografe):
    """La voce di una riga orfana, dalla sua chiave di oggi (che è una voce); None se non è chiaro quale sia. È lei se la riga
    ha un identificativo, che è lo stesso, o se la parola ha una voce sola. Tra più omografe, o con un numero (che scorre
    quando Wiktionary aggiunge un'etimologia), lo dice la glossa da cui la riga è nata: è la sola con cui ha una linea di
    senso (*mǭkà «flour» è *mǫka:2, non *mǫka «torment»). Mai una con un identificativo che la riga non ha: *ʿayn- «eye» è
    il nodo generico *ʕayn-, non *ʕayn-@eye."""
    lingua, lemma, numero, ident = CHIAVE.fullmatch(oggi).groups()
    if ident or (omografe[lingua, lemma] == [oggi] and not numero):
        return oggi
    senso = parole(originale)
    vicine = [k for k in omografe[lingua, lemma] if legate(senso, parole(glossa[k]))]
    return vicine[0] if len(vicine) == 1 and '@' not in vicine[0] else None


def main():
    unite, lessemi, cartella = sys.argv[1:4]
    destinazione = {k: dove for k, dove, _ in (r.rstrip('\n').split('\t') for r in open(unite, encoding='utf-8')) if dove}
    interessate = set(destinazione.values())
    # le chiavi che oggi si scrivono in un altro modo; restano le sole orfane, che non sono una voce (*-ǭ@nominal lo è)
    oggi = {}
    for nome in REGISTRI:
        for c in leggi(os.path.join(cartella, f'{nome}.tsv.gz')):
            if c[0] not in destinazione and (k := chiave_di_oggi(c[0])) != c[0]:
                oggi[c[0]] = destinazione.get(k, k)
    cercate = {CHIAVE.fullmatch(k).group(1, 2) for k in oggi.values()}
    glossa, omografe = {}, defaultdict(list)
    for r in open(lessemi, encoding='utf-8'):
        c = r.rstrip('\n').split('\t')
        parola = (c[1], '*' * (c[4] == 't') + c[2])
        oggi.pop(c[0], None)
        if c[0] in interessate or parola in cercate:
            glossa[c[0]] = '' if c[7] == '\\N' else c[7]
            omografe[parola].append(c[0])
    note = []
    for nome, con_glossa in REGISTRI.items():
        percorso = os.path.join(cartella, f'{nome}.tsv.gz')
        righe = {c[0]: c for c in leggi(percorso)}
        prese = defaultdict(list)
        for k in sorted(destinazione.keys() & righe.keys()):
            prese[destinazione[k]].append(righe.pop(k))
        unite_qui = sum(map(len, prese.values()))
        orfane = defaultdict(list)
        for k in sorted(k for k in oggi.keys() & righe.keys() if oggi[k] in glossa):
            dove = voce_di_oggi(oggi[k], righe[k][1], glossa, omografe)
            if (dove or oggi[k]) in righe or (dove or oggi[k]) in prese:
                continue                    # la voce ha già la sua riga
            if dove:
                orfane[dove].append(k)
            else:
                note.append(f'{nome}, da leggere: {k[7:]} «{righe[k][1]}» ({righe[k][2]}): {oggi[k][7:]} ha omografe')
        for dove, chiavi in orfane.items():
            # se due orfane della stessa voce non dicono la stessa cosa, non decide l'ordine alfabetico: si leggono
            chiaro = con_glossa or len({tuple(righe[k][2:4]) for k in chiavi if righe[k][2]}) < 2
            if not con_glossa:
                esito = 'portata' if chiaro else 'da leggere, una di più'
                note += [f'{nome}, {esito}: {k[7:]} «{righe[k][1]}» ({righe[k][2]}) → {dove[7:]} «{glossa[dove]}»'
                         for k in chiavi]
            if chiaro:
                prese[dove] = [righe.pop(k) for k in chiavi]
        portate = sum(map(len, prese.values()))
        cadute = 0
        for dove in sorted(interessate | prese.keys()):
            candidate = ([righe[dove]] if dove in righe else []) + prese[dove]
            if not candidate:
                continue
            scelta, vale = scegli(candidate, glossa.get(dove, '') if con_glossa else None)
            righe[dove] = [dove] + scelta[1:]
            if not vale:
                cadute += 1
                if nome == 'definizioni':
                    note.append(f"da riscrivere: {dove[7:]} «{glossa.get(dove, '')}», non «{scelta[1]}» ({scelta[2]})")
        print(f'  {nome}: {unite_qui} righe portate sulla voce rimasta, {portate - unite_qui} sulla chiave di oggi'
              + (f', {cadute} nate da un’altra glossa' if con_glossa else ''))
        if portate:
            testo = ''.join('\t'.join(righe[k]) + '\n' for k in sorted(righe))
            with open(percorso, 'wb') as out:
                subprocess.run(['gzip', '-9', '-n', '-c'], input=testo.encode('utf-8'), stdout=out, check=True)
    for x in note:
        print(f'    {x}')


if __name__ == '__main__':
    main()
