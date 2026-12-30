# Il laboratorio dell’analizzatore di testi

La pagina «Analizza un testo» oggi conta solo le origini delle parole. Quella nuova dirà anche che cosa fa ogni parola nella
frase, preposizioni comprese, che cosa significa lì e di che cosa parla il testo. Il lavoro è in pausa dal 30 dicembre 2026 e
riprende a gennaio: questa cartella ne è la copia di sicurezza. Il sito non usa niente di ciò che contiene.

| file | che cos’è |
|---|---|
| `laboratorio.tar.xz` | la copia: script, annotazioni, tabelle e file nuovi del sito (5 MB, 22 aperti) |
| `laboratorio.sha256` | la sua impronta; dentro la copia `IMPRONTE.sha256` ha quella di ogni file |
| `ripristina.sh` | la riapre, la controlla e rifà i file preparatori |
| `PROGETTO.md` | come funziona, le decisioni prese, le misure, che cosa resta da fare e in che ordine |

## Che cosa c’è nella copia

| cartella | contenuto |
|---|---|
| `analisi/lavoro/` | gli script: parole, lemmi, forme, tratti, treebank, maestro, modello piccolo, significati, prove |
| `analisi/inventario/` | i significati di 7.296 lemmi italiani (15.777 righe), con le istruzioni, le correzioni e `voci.tsv`, che dice a quale voce del dizionario rimanda ogni numero |
| `analisi/valori/`, `analisi/valori2/` | il valore di preposizioni, congiunzioni e pronomi: 14.059 in frasi dei treebank, 11.041 in frasi di tutti i giorni |
| `analisi/sensi/` | il significato di 18.408 parole dentro la loro frase |
| `analisi/esempi/`, `analisi/esempi2/` | le frasi d’esempio scritte per i significati: 24.141, più 17 lotti su 71 del secondo giro (000–015 e 020) |
| `analisi/grammatica/` | le tabelle delle parole grammaticali (243 righe) e delle locuzioni (322) |
| `analisi/sql/`, `analisi/testi/` | la funzione `voci_testo()` e i testi di prova |
| `sito/` | i file nuovi del sito: `lib/analisi/`, `lib/testi-analisi.ts`, `lib/modelli/forme.gz` |
| `flussi/` | gli script con cui gli agenti hanno annotato |
| `FONTI.tsv`, `requisiti.txt` | gli indirizzi e le impronte di ciò che si riscarica, le versioni delle librerie |

**Che cosa non c’è, perché si rifà:** i testi e il modello di partenza sono pubblici, a una versione fissata (`FONTI.tsv`, 1,3 GB); i
vettori delle parole, il dizionario delle forme e i pesi del maestro escono dagli script. Le frasi dei treebank ISDT e VIT, con
licenza non commerciale, servono solo per misurare e non si copiano.

## Riprendere

```bash
bash import/analisi/ripristina.sh CARTELLA prepara
```

`CARTELLA` è nuova o vuota, fuori dal repository, senza spazi nel percorso, con 15 GB liberi; servono Python 3.12 e Node 22, o più
recenti. Il comando riapre la copia, riscarica le fonti e rifà i file preparatori in circa mezz’ora su 4 processori; se si ferma, si
rilancia. Senza `prepara` riapre soltanto la copia, in pochi secondi. Poi si allena, da `CARTELLA/analisi/lavoro`, un comando alla
volta (il maestro occupa tutti i processori):

```bash
../venv/bin/python maestro.py 8 maestro1             # il maestro sui treebank: 22 minuti
../venv/bin/python maestro2.py maestro1 maestro2 4   # con le frasi di tutti i giorni: 16 minuti
../venv/bin/python argento.py copri 50000 60 150000  # sceglie le frasi di Wikipedia, circa 135 mila
../venv/bin/python argento_esempi.py                 # e divide le frasi d’esempio, 28 mila
for i in 0 1 2; do ../venv/bin/python argento.py etichetta maestro2 wiki,esempi $i 3 & done; wait    # il maestro le etichetta: 20 minuti
for n in wiki esempi; do cat ../dati/etichette_$n.[0-2].jsonl > ../dati/etichette_$n.jsonl; done
../venv/bin/python forme.py ../dati/etichette_wiki.jsonl ../dati/etichette_esempi.jsonl    # il dizionario delle forme, contate su queste frasi
../venv/bin/python tratti.py                         # sempre dopo forme.py
../venv/bin/python esporta_forme.py ../../sito/lib/modelli/forme.gz
../venv/bin/python raggiungibili.py                  # i lemmi che si incontrano davvero
../venv/bin/python sensi_dati.py                     # l’inventario con le correzioni e le frasi dei significati
../venv/bin/python allievo.py allievo2 200,200 5 8 wiki,esempi      # il modello piccolo: circa mezz’ora
../venv/bin/python prova_rete.py allievo2 ../dati/mod                # lo esporta per il sito, con qualche frase di confronto
node --experimental-strip-types prova_rete.mts       # e controlla che in TypeScript dia gli stessi risultati
```

I tempi sono quelli misurati a dicembre su 4 processori, senza GPU (quello del modello piccolo è stimato dai primi 100 passi); ogni
processo che etichetta prende fino a 3,5 GB di memoria. Il `forme.gz` della copia nasce dalle etichette di `maestro1`: `prepara` non lo
tocca, perché il dizionario che rifà conta le forme solo sui treebank. I file di `sito/` vanno nel ramo di lavoro quando la lettura è
completa.

## Licenze

Il codice ha la licenza del progetto (AGPL-3.0-or-later). Annotazioni, inventario, tabelle e frasi d’esempio, scritti da agenti di
Claude, sono CC BY-SA 4.0 (vedi [`LICENZE.md`](../../LICENZE.md)). Le frasi annotate vengono dai treebank di Universal Dependencies, versione 2.19:

| fonte | licenza |
|---|---|
| [UD_Italian-MarkIT](https://github.com/UniversalDependencies/UD_Italian-MarkIT) | CC BY 4.0 |
| [UD_Italian-PUD](https://github.com/UniversalDependencies/UD_Italian-PUD) | CC BY-SA 3.0 |
| [UD_Italian-ParlaMint](https://github.com/UniversalDependencies/UD_Italian-ParlaMint) | CC BY-SA 4.0 |
| [UD_Italian-TWITTIRO](https://github.com/UniversalDependencies/UD_Italian-TWITTIRO) | CC BY-SA 4.0 (i nomi utente rimasti sono sostituiti con `@user`) |

Le glosse da cui è nato l’inventario e le forme vengono da Wiktionary e dal Wikizionario (CC BY-SA 4.0).
