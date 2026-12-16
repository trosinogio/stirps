#!/usr/bin/env python3
"""Le forme flesse italiane più frequenti e i loro lemmi, per l'analisi di un testo (dati/forme_it.tsv.gz, tabella
forma_lemma, analizza_testo()): andava → andare, occhi → occhio, era → essere, hanno → avere, nel → in + il.

Le forme sono quelle del lessico di frequenza (dati/frequenze_it.tsv.gz, 50 mila), i lemmi devono essere voci del
dizionario e vengono da due elenchi di filtra.py:
- forme.tsv (FORME): le pagine che sono soltanto forme flesse;
- forme_analisi.tsv (ANALISI), facoltativo: anche i sensi «form of» delle pagine con altri sensi (giorni), le
  riduzioni (dalla = da + la, l' = lo) e le tavole delle forme dei lemmi (avere: ho, hai, ha, hanno).
Una forma che rimanda a un'altra forma si segue fino alla voce (dell' → di + l' → lo). Una forma che il lessico scrive
senza apostrofo o senza accento si legge con l'apostrofo (po → po' → poco) o con l'accento (piu → più, puo → può →
potere, perchè → perché). Una forma che è anche un lemma (era, porta) non ha bisogno di una riga per sé: l'analisi prova
sempre anche la forma stessa; gli altri lemmi li prende solo se li danno insieme la tavola delle forme del lemma e un
senso «forma di» della pagina della forma (era → essere, porta → portare; nato → nascere, non natare, che la pagina di
nato non nomina), mai da una variante accentata (la non è là, se non è sé). Se quel lemma è solo una riduzione (dalla,
l'), la quarta colonna (t) dice all'analisi di contare i lemmi a cui rimanda e non la voce. Le altre forme prendono i
lemmi della loro pagina, e quelli delle tavole solo se la pagina non nomina una voce (le tavole dei verbi arcaici hanno
le forme di oggi: va è di andare, non di gire); una forma che ha solo righe delle tavole prova prima l'apostrofo e
l'accento (po → po' → poco, non pò di potere). Dove forme_analisi.tsv ha i sensi «forma di» di una forma, quelli di
forme.tsv non servono: forme_analisi.tsv lascia fuori i sensi arcaici e poetici (po' → poi), e le tavole le forme
arcaiche, poetiche o alternative (su non è suo, ne non è in). Le tavole delle coniugazioni segnano l'accento tonico
(sóno, pòrta, portàvo): grafia() le porta alla grafia corrente.

Misura del 16 dicembre 2026 sulle frasi di prova dei treebank UD (import/apprendi_contesto.py misura, ISDT): per le
forme che sono anche lemmi, con la sola tavola il lemma giusto senza contesto scendeva dall'87,2% all'83,8%, con la sola
pagina all'86,6%, con tutte e due restava all'86,9%. Con tutte le regole di qui il lemma giusto è 87,6% senza contesto
e 92,1% con la parte del discorso nel contesto (import/rapporto_contesto.md).

    python3 forme_frequenti.py ../dati/frequenze_it.tsv.gz dati/it/forme.tsv dati/it/tsv/lessemi.tsv \
        [dati/it/forme_analisi.tsv] > forme_it.tsv
"""
import os, re, sys
from collections import defaultdict
import gzip

ACCENTO = {'a': 'à', 'e': 'è', 'i': 'ì', 'o': 'ò', 'u': 'ù'}
SCAMBIO = {'è': 'é', 'é': 'è', 'ì': 'í', 'ò': 'ó', 'ù': 'ú'}
# le tavole delle coniugazioni di Wiktionary segnano l'accento tonico su ogni forma (sóno, hò, pòrta, portàvo, fàtto):
# nella grafia corrente resta solo sull'ultima vocale dei polisillabi (portò, sarò) e dei monosillabi che lo vogliono
SENZA_ACCENTO = str.maketrans('àáèéìíòóùú', 'aaeeiioouu')
VOCALI = 'aeiouàáèéìíòóùú'
MONOSILLABI_ACCENTATI = {'è', 'dà', 'dì', 'là', 'lì', 'né', 'sé', 'sì', 'tè', 'ché', 'già', 'giù', 'più', 'può', 'ciò',
                         'piè', 'scià'}


def grafia(forma):
    """La forma di una tavola nella grafia corrente: sóno → sono, pòrta → porta, portàvo → portavo, hò → ho, fà → fa;
    portò, sarò, è, dà, può restano. Le altre forme restano come sono."""
    if not forma or not any(c in 'àáèéìíòóùú' for c in forma):
        return forma
    corpo, ultima = forma[:-1].translate(SENZA_ACCENTO), forma[-1]
    # un monosillabo con una sola vocale (hò, fà, stà) perde l'accento, se non è tra quelli che lo vogliono (è, dà, sé);
    # con due vocali (può, già, più, cioè) resta: la grafia corrente lo scrive
    if ultima in 'àáèéìíòóùú' and sum(c in VOCALI for c in forma) == 1 and corpo + ultima not in MONOSILLABI_ACCENTATI:
        ultima = ultima.translate(SENZA_ACCENTO)
    return corpo + ultima


def leggi(percorso):
    if not percorso or not os.path.exists(percorso):
        return []
    apri = gzip.open if percorso.endswith('.gz') else open
    with apri(percorso, 'rt', encoding='utf-8') as f:
        return [r.rstrip('\n').split('\t') for r in f if r.strip()]


def main():
    frequenze, forme, lessemi = sys.argv[1:4]
    analisi = sys.argv[4] if len(sys.argv) > 4 else None
    # le voci, senza le pagine di servizio di Wiktionary («i/languages A to L») e le locuzioni
    voci = {c[2] for c in leggi(lessemi) if len(c) > 4 and c[1] == 'it' and c[4] != 't' and not re.search(r'[/ ]', c[2])}
    voci_min = {v.lower(): v for v in voci if v == v.lower()}      # Sara (nome) non ferma sara → sarà
    da_forme = defaultdict(set)     # forma → lemmi di forme.tsv (le pagine che sono solo forme)
    da_sensi = defaultdict(set)     # forma → lemmi dei sensi «forma di» e delle riduzioni (forme_analisi.tsv)
    da_tavole = defaultdict(set)    # forma → lemmi nelle cui tavole delle forme compare
    riduzioni = set()               # le forme che sono solo riduzioni di altre parole (dalla, l')
    for c in leggi(forme):
        if len(c) >= 2 and c[0].lower() != c[1].lower():
            da_forme[c[0].lower()].add(c[1])
    for c in leggi(analisi):
        if len(c) >= 3 and c[0].lower() != c[1].lower():
            if c[2] == 'tavola':
                # la forma com'è scritta (fà, grafia errata frequente nei sottotitoli) e nella grafia corrente (fa)
                for f in {c[0].lower(), grafia(c[0].lower())}:
                    da_tavole[f].add(c[1])
            else:
                da_sensi[c[0].lower()].add(c[1])
            if c[2] == 'riduzione':
                riduzioni.add(c[0].lower())
    rimandi = defaultdict(set)      # forma → lemmi (voci o altre forme)
    solo_tavole = set()             # le forme che non hanno una pagina, solo righe delle tavole (gia, po)
    for f in set(da_forme) | set(da_sensi) | set(da_tavole):
        if f in voci_min and f not in riduzioni:
            # una forma che è anche un lemma prende un altro lemma solo se lo danno la tavola e la pagina della forma
            # (porta → portare: pòrta nella tavola e «third-person singular … of portare»; nato → nascere, non natare)
            rimandi[f] = set(da_tavole.get(f, ())) & set(da_sensi.get(f, ()))
        else:
            # le altre forme: i lemmi della loro pagina; le tavole solo se la pagina non nomina una voce (le tavole dei
            # verbi arcaici hanno le forme di oggi: va è di andare, non anche di gire)
            pagina = set(da_sensi.get(f) or da_forme.get(f, ()))
            if pagina & voci or any(l.endswith("'") for l in pagina):
                rimandi[f] = pagina
            else:
                rimandi[f] = pagina | da_tavole.get(f, set())
                if not pagina:
                    solo_tavole.add(f)

    def risolvi(forma, prof=0):
        """Le voci a cui una forma rimanda. Si passa per un'altra forma solo se è elisa (dell' → l' → lo): una grafia
        antica come tramite porterebbe fuori strada (hai → ai, che è a + i). Una forma elisa che è anche una voce (l')
        si segue lo stesso, perché la voce non dice da dove viene."""
        out = set()
        for l in rimandi.get(forma, ()):
            lm = l.lower()
            elisa = lm.endswith("'")
            if l in voci and not (elisa and lm in riduzioni and lm in rimandi):
                out.add(l)
            elif elisa and lm in rimandi and prof < 3:
                out |= risolvi(lm, prof + 1)
        return out

    def con_accento(forma):
        """piu → più, perchè → perché, e' → è: le varianti della forma con l'accento giusto sull'ultima vocale."""
        cand = []
        if forma.endswith("'") and len(forma) >= 2 and forma[-2] in ACCENTO:
            cand.append(forma[:-2] + ACCENTO[forma[-2]])
        if forma and forma[-1] in ACCENTO:
            cand.append(forma[:-1] + ACCENTO[forma[-1]])
            if forma[-1] == 'e':
                cand.append(forma[:-1] + 'é')
        if forma and forma[-1] in SCAMBIO:
            cand.append(forma[:-1] + SCAMBIO[forma[-1]])
        return cand

    def completa(forma):
        """Le voci di una forma che non ne ha di sue: l'accento (piu → più, sara → sarà), l'apostrofo che il lessico dei
        sottotitoli toglie (po → po' → poco), la vocale di una forma elisa (un' → una, uno)."""
        cand = [] if forma.endswith("'") else [forma + "'"]       # prima l'apostrofo: po → po', non pò
        cand += con_accento(forma)
        if forma.endswith("'") and len(forma) >= 2:
            cand += [forma[:-1] + v for v in 'aoei']
        trovate = set()
        for x in cand:
            if x in voci_min and x not in riduzioni:
                trovate.add(voci_min[x])
            trovate |= risolvi(x)
            if trovate and not forma.endswith("'"):
                break
        return trovate

    righe = 0
    conti = defaultdict(int)
    viste = set()
    frequenti = [c[1].lower() for c in leggi(frequenze) if len(c) >= 2 and c[0] == 'it']
    # le riduzioni con l'apostrofo entrano anche se il lessico non le ha (po', un'): il lessico dei sottotitoli le scrive
    # senza, ma chi incolla un testo no
    for forma in frequenti + sorted(r for r in riduzioni if r.endswith("'")):
        if forma in viste:
            continue
        viste.add(forma)
        lemmi, sostituisce = risolvi(forma), forma in riduzioni
        if forma in voci_min and not sostituisce:
            lemmi.discard(voci_min[forma])
        # una forma senza pagina che i sottotitoli scrivono senza apostrofo o senza accento è quella parola (po → po' →
        # poco, gia → già), non una forma delle tavole (pò di potere, gìa di gire)
        if forma in solo_tavole and forma not in voci_min:
            c = completa(forma)
            if c:
                lemmi, sostituisce = c, True
                conti['completate dalle tavole'] += 1
        if not lemmi and (forma not in voci_min or forma in riduzioni):     # la resta la, non là
            lemmi = completa(forma)
            if lemmi:
                sostituisce = forma not in voci_min
                conti['completate'] += 1
        for lemma in sorted(lemmi):
            print(f"it\t{forma}\t{lemma}\t{'t' if sostituisce else 'f'}")
            righe += 1
        if lemmi:
            conti['riduzioni' if forma in riduzioni else 'forme'] += 1
    print(f'forme frequenti con un lemma: {righe} righe ({dict(conti)}), da {len(rimandi)} forme note', file=sys.stderr)


if __name__ == '__main__':
    main()
