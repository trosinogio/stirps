# Il progetto dell’analizzatore di testi

Stato al 30 dicembre 2026. I nomi dei file sono quelli della copia (`LEGGIMI.md`).

## Che cosa deve fare

Per ogni parola: la classe e i tratti, la funzione nella frase, il valore se è una preposizione, una congiunzione o un pronome, il
significato che ha lì, l’origine. Per il testo intero: di che cosa parla, chi fa che cosa, quali proposizioni reggono e quali
dipendono, quali parole sono della stessa famiglia. Il primo banco è il testo della pagina stessa (`testo.json`), poi i cinque di
`testi/testi.json`. Oggi il sito risponde a quel testo con le sole barre delle origini, in 3,2 secondi (`oggi.json`).

**La soglia per pubblicare**, decisa il 16 dicembre 2026: sull’omografo giusto almeno 10 punti sopra l’analisi senza contesto, e al
massimo 2,5 sotto quella con le etichette d’oro, sulla parte di prova di MarkIT e di TWITTIRO. Il numero da battere è quello del
primo modello, sul ramo `claude/analisi-contesto` (mai unito; `import/rapporto_contesto.md`):

| banco | oggi sul sito | senza contesto | primo modello | con le etichette d’oro |
|---|---|---|---|---|
| MarkIT | 73,8% | 77,0% | 91,5% | 93,6% |
| TWITTIRO | 66,6% | 71,2% | 86,7% | 88,3% |
| ISDT (solo misura) | 71,4% | 74,6% | 90,2% | 92,3% |

«Senza contesto» è l’analisi di oggi con due correzioni di quel ramo: una voce senza etimologia non conta se un suo omografo ce l’ha, e
le forme verbali che sono anche lemmi (*sono*, *era*).

Quel ramo non si unisce intero. Se ne prendono i treebank fissati alla 2.19, la tabella delle licenze, la misura dell’omografo giusto
con la soglia, `grafia()` e le idee di `voci_analisi()`; non si toccano `dati/` e i suoi workflow.

## Come funziona

1. **Le parole** (`parole.py`, `lib/analisi/parole.ts`). Il testo si divide in frasi e parole; preposizioni articolate e verbi con
   pronome si separano (*dell’* = *di* + *l’*, *farlo* = *far* + *lo*). *dei* partitivo è *di* determinante + *i*. Regole di contesto per
   *dai!*, *dagli un bacio*, *gli dei*, *i nei*.
2. **Un maestro e un modello piccolo.** Il maestro (`maestro.py`, `maestro2.py`) è BERT multilingue riadattato sui treebank con licenza
   libera: classe, genere, numero, persona, modo, tipo del pronome, reggente, relazione, e uno di 60 valori per preposizioni,
   congiunzioni e pronomi. Il modello piccolo (`allievo.py`), una rete ricorrente bidirezionale a due strati da 200, impara dalle frasi
   annotate e da circa 163 mila che il maestro etichetta. Gira nel server in TypeScript con un piccolo nucleo in WebAssembly (`rete.c`): in
   tutto 10–15 MB, con al massimo 80 mila vettori di parole e 16.384 caselle di pezzi di parola da 32.
3. **Il lemma** (`lemma.py`) esce dal dizionario delle forme e dalle regole di suffisso, data la classe. Lo stesso dizionario dà alla rete
   le classi e i tratti possibili di ogni forma (31 segni), e `raddrizza` toglie quelli impossibili.
4. **Il valore** ha i codici, le domande e gli esempi di `valori/ISTRUZIONI.md`; i nomi per il lettore sono in `lib/testi-analisi.ts`.
5. **Il significato** si sceglie tra le righe dell’inventario, e sceglie anche l’omografo, quindi l’origine: la colonna «voce» diventa
   `lessema.omografo` all’esportazione (`inventario/voci.tsv`), controllando la glossa inglese perché i numeri scorrono tra due
   pacchetti. Per un verbo i candidati sono i significati del lemma e quelli delle forme con pronome (`gruppi.py`), questi solo se il
   verbo ha quei pronomi. Le parole fuori dall’inventario prendono la glossa del database; tra omografi fuori dall’inventario decidono la
   classe, poi il genere, poi il numero più basso.
   - Il maestro dei significati (`maestro_sensi.py`, provato su poche frasi, mai allenato): un vettore per significato, che parte dalla
     media dei suoi esempi meno quella del gruppo; si sceglie dentro il gruppo; per le frasi d’esempio tutti i significati partono pari,
     per i testi annotati conta la quota (`alfa · log quota`); fermi i vettori delle parole e i primi 4 strati.
   - Il modello piccolo: logaritmo della quota, più il prodotto tra il vettore del significato (64 numeri interi) e la somma di stato della
     rete, argomento del testo, reggente e dipendenti, più i vincoli grammaticali.
6. **Le parole grammaticali** vanno per regola: `grammatica/parole.tsv`, vale la prima riga con tutte le condizioni vere, prima
   dell’inventario.
7. **Il significato di una preposizione** è un terzo testo per ogni valore, accanto al nome e alla domanda, in italiano e in inglese.
8. **Le locuzioni** (`grammatica/locuzioni.tsv`, per `lib/analisi/locuzioni.ts`, da scrivere):
   - le righe si dividono con lo stesso `Divisore`, con *d’* = *di*, *ad* = *a*, *ed* = *e*, *od* = *o*; vince la più lunga, da sinistra; per
     *a parte* la preposizione viene prima dell’avverbio;
   - l’albero le conferma. Un avverbio ha una sola parola con il reggente fuori, e nessun dipendente esterno oltre a segni e
     coordinazioni (così *per questo libro* e *in tempo di guerra* non sono locuzioni). Una preposizione ha il suo nome fuori e dopo: il
     reggente dell’ultima parola, o l’oggetto o il soggetto se l’ultima è un verbo (*per quanto riguarda*). Una congiunzione regge una
     proposizione;
   - poi l’albero cambia: il nome prende il reggente della locuzione, la prima parola ne diventa la preposizione con il valore della
     tabella, le altre sono `fixed`. Niente cambi se la locuzione è un predicato (*in grado di*, *d’accordo con*);
   - se il valore dato dalla rete è tra quelli ammessi, resta (*fino a*: tempo, moto, misura); vanno aggiunti più valori a *fin da*, *prima
     di*, *dopo di*, *intorno a*, *di fronte a*, *davanti a*, *rispetto a*, *lontano da*; escono dalla tabella *dal fatto che* e *c’era una volta*.
9. **Il testo intero:** gli argomenti (i campi dei significati, pesati, senza «generale»), chi fa che cosa, principali e subordinate, parole
   della stessa famiglia.
10. **Il database:** una funzione nuova, `voci_testo()` (`sql/voci_testo.sql`). La vecchia `analizza_testo()` resta, perché durante il deploy
    il sito di prima la usa ancora. Un nome proprio si cerca com’è scritto, mai il suo omografo minuscolo. Le classi del database (`pos`):
    `s.m.`, `s.f.`, `s.`, `agg.`, `v.`, `np`, `avv.`, `num.`, `inter.`, `cong.`, `pron.`, `det.`, `prep.`, `pref.`, `suff.`, `loc.`, o niente.
11. **La risposta** di `/api/analizza` porta solo codici; i testi li compone il client da `lib/testi-analisi.ts`. I tipi:
    `ParolaLetta {f; l; cat; tr[]; fun; di; val?; sic?; con?; sin: [n, n]; loc?; ant?; voce?; sensi?: [n, n][]}` (forma, lemma, classe,
    tratti, funzione, reggente, valore con la sua sicurezza, coordinata, sintagma, locuzione, antecedente, voce, significati con il loro
    peso), `ScrittaLetta {da; a; parole}`, `FraseLetta {da; a; scritte; parole; proposizioni}`, `SignificatoTesto {glossa; campo; tipo;
    lemma}`, `LetturaTesto {testo; frasi; voci; significati}`. Il server entra da `lib/analisi/analizza.ts`: la classe `Lettore` con
    `leggi(testo)`, poi `componi(letto, voci)`, che non tocca il database.
12. **La pagina** ha una riga di sintesi, «Di che cosa parla» e quattro viste: Lettura, Parola per parola, Frasi, Origini (le barre di oggi);
    bottoni con testi d’esempio; «forse» sotto una sicurezza di circa 0,6; «origine incerta» con certezza 2 o meno.

## Che cosa è fatto

- **Parole, forme, lemmi, tratti,** in Python e in TypeScript, con gli stessi risultati (nessuna differenza su 22.266 lemmi, 111.144
  divisioni, 22.266 tratti, 11.930 frasi). Lemma giusto con la classe d’oro: MarkIT 98,5%, PUD 97,2%, ParlaMint 98,2%, ISDT 97,9%, VIT 97,3%.
- **Le annotazioni,** con due annotatori e un arbitro sulle frasi di prova: accordo del 97,1% sui valori (1.717, kappa 0,969) e del 98,1% sui
  significati (2.261).
- **L’inventario** copre l’86% dei nomi, il 70% dei verbi, l’81% degli aggettivi e il 78% degli avverbi in 4 milioni di parole.
- **Il maestro,** sulle frasi di prova (`dati/maestro1.log`, `dati/maestro2.log`):

| banco | classe | valore | reggente | reggente e relazione |
|---|---|---|---|---|
| PUD | 97,8% | 89,5% | 94,9% | 92,1% |
| MarkIT | 97,1% | 84,7% | 91,4% | 86,6% |
| ParlaMint | 98,5% | 82,2% | 93,5% | 90,2% |
| TWITTIRO | 94,9% | 73,8% | 87,6% | 80,4% |
| ISDT (solo misura) | 97,5% | – | 92,8% | 89,6% |
| frasi di tutti i giorni | – | 79,5% (64,8% prima del secondo giro) | – | – |

- **La funzione `voci_testo()`,** provata su una copia del database: 885 lemmi in 0,56 secondi.
- **La lettura** (`lib/analisi/lettura.ts`): dalle etichette alla funzione, al sintagma e alle proposizioni. I testi in due lingue.

## Che cosa resta, in ordine

1. Etichettare le frasi con `maestro2` (dalla copia ripristinata sono 135 mila di Wikipedia e 28 mila d’esempio; a dicembre, con
   `maestro1`, erano 174 mila), allenare il modello piccolo (`allievo2`), esportarlo e confrontare la rete in Python e in TypeScript: i
   comandi sono in `LEGGIMI.md`, «Riprendere». Il 30 dicembre 2026 sono stati provati tutti, in piccolo: con un modello allenato per
   una sola epoca le due reti danno gli stessi risultati su 7.536 parole, in 1,8 secondi.
2. Scrivere le frasi d’esempio dei 54 lotti che mancano di `esempi2/` (016–019, 021–070; `flussi/frasi-esempio-significati-2.js`
   elenca solo questi; controllo con `esempi2/controlla.py NN`). Poi, perché entrino nel modello, rifare `argento_esempi.py`,
   `argento.py etichetta maestro2 esempi …` e i passi che seguono.
3. Allenare il maestro dei significati (`maestro_sensi.py NOME EPOCHE`; per cominciare tre epoche, circa 20 minuti l’una secondo la prova
   in piccolo). Nei testi annotati di prova (2.244 parole con più significati) il più frequente è giusto nel 64,8% dei casi: è il numero
   da battere. Restano da scrivere lo script che etichetta i significati e la loro parte nel modello piccolo (`allievo.py`,
   `esporta_rete.py`, `rete.ts`). Poi misurare l’omografo giusto con la soglia.
4. In `lettura.ts`: una proposizione avverbiale con il verbo finito e senza congiunzione (accostata, o il verbo di un discorso
   diretto), e il lemma di un nome proprio com’è scritto; poi `locuzioni.ts`, `regole.ts` (le parole grammaticali), `analizza.ts`, il
   terzo testo dei valori.
5. I tipi, `vociTesto()` in `lib/dati.ts`, `/api/analizza`, la pagina con le quattro viste, i testi di «intro» e «metodo», il CSS.
6. `voci_testo()` in `db/02_logica.sql` e in un file datato di `db/aggiornamenti/`, con i test in `db/04_test.sql`.
7. `allowImportingTsExtensions` in `tsconfig.json` e `outputFileTracingIncludes: {'/api/analizza': ['./lib/modelli/**']}` in
   `next.config.ts`; la prova di parità con `node --test` nel collaudo; `npx tsc --noEmit`, `import/collauda.sh`, `scripts/collauda.sh`.
8. Gli script in ordine in `import/analisi/` (al posto di questa copia), i pesi in `LICENZE.md` (CC BY-SA 4.0), la documentazione.

## Trappole già incontrate

- Node 22 legge TypeScript togliendo i tipi: in `lib/analisi/` niente `enum`, niente proprietà nei parametri del costruttore, e gli
  `import` relativi con `.ts`.
- `forme.py` riscrive `dati/forme.pkl` senza i tratti: dopo va sempre `tratti.py`. L’ordine dei lemmi di una forma viene dai conti: senza
  argomenti conta sui treebank, con le frasi etichettate su quelle; `esporta_forme.py` va lanciato solo dopo il secondo giro.
- `corpus.py` ha un divisore suo, di partenza: quello di `parole.py` usa il dizionario delle forme, che si fa contando le parole che
  `corpus.py` ha diviso.
- WebAssembly si compila con `-fno-builtin`; `BertModel` vuole `attn_implementation='sdpa'`.
- Mai due lavori pesanti insieme: chi etichetta prende 3,5 GB a processo.
- *redazione* risulta da *redare* < *reda* < *heres* (certezza 2, analisi automatica): è sbagliata, e la lettura la mostrerebbe.
