# Import da Wiktionary

L’importatore porta nel dizionario le etimologie del Wiktionary inglese, attraverso i dump strutturati di Kaikki (wiktextract). Tutto entra come strato `wiktionary` (CC BY-SA 4.0) con stato `importato`, separato dalla redazione.

## Uso

Servono `python3` (solo libreria standard), `curl` e `psql`. Il database deve avere già lo schema: `db/01`–`03` e `db/05_import_wiktionary.sql`.

```bash
DATABASE_URL="postgres://…" ./importa.sh            # italiano, con la chiusura su latino e francese antico
CHIUSURA="la:Latin" DATABASE_URL="postgres://…" ./importa.sh                  # chiusura sul solo latino
CHIUSURA="" DATABASE_URL="postgres://…" ./importa.sh                          # senza chiusura
WIKIZIONARIO=0 DATABASE_URL="postgres://…" ./importa.sh                       # senza glosse italiane
LINGUA=fr NOME=French CHIUSURA="la:Latin fro:Old French" DATABASE_URL="…" ./importa.sh   # un'altra lingua
INTERE="" DATABASE_URL="postgres://…" ./importa.sh                            # latino e greco solo dove arrivano le catene
CHIUSURA="… en:English enm:Middle English ang:Old English" CON_ETIMOLOGIA=en ./importa.sh   # anche l’inglese con etimologia
SOLO_ANALISI=1 ./importa.sh                         # solo le tabelle (dati/it/tsv), senza database
DATABASE_URL="postgres://…" ./collauda.sh           # test su voci reali (esempio/)
```

Lo script lavora in quattro fasi e impiega circa quattro minuti:

1. **Download e filtro, circa 2 minuti e mezzo.** `filtra.py` scarica in streaming i dump di Kaikki (italiano 779 MB, latino 1,25 GB, francese antico 37 MB). Tiene i lemmi con un’etimologia, l’elenco di tutti i lemmi con le forme che distinguono gli omografi, e per le lingue di chiusura la mappa forme flesse → lemma. `filtra_wikizionario.py` scarica il Wikizionario (665 MB) e tiene una glossa italiana per parola, lingua e parte del discorso.
2. **Analisi, circa 1 minuto.** `wiktionary.py` legge le etimologie e scrive i file delle tabelle di appoggio.
3. **Caricamento:** `psql \copy` riempie le tabelle di appoggio.
4. **Fusione, circa 30 secondi, più 8 di ricalcoli.** `importa_wiktionary()` fonde etimologie e attestazioni, `importa_dizionari()` aggiunge i lemmi del Perseus, `importa_glosse_wikizionario()` le glosse italiane; poi si ricalcolano allotropi e famiglie.

L’import si può rilanciare: è idempotente. E scrive solo ciò che cambia: voci, ipotesi, archi e glosse uguali restano dove sono (lo verifica un test sullo `xmin` delle righe). In Postgres ogni riga riscritta lascia una copia morta che occupa spazio fino al vacuum: prima, ogni reimport riscriveva quasi tutto e raddoppiava le tabelle, e il piano gratuito di Neon ha 1 GB (era 0,5 GB). Dopo il commit `scripts/inizializza-db.mjs` svuota le tabelle di appoggio e fa il vacuum.

**Tre modi per una lingua di chiusura.** Di norma entrano solo le voci che una catena raggiunge. Con `INTERE` (latino, greco) entra tutta la lingua, anche i lemmi senza etimologia. Con `CON_ETIMOLOGIA` (inglese) entrano tutte le voci che hanno un’etimologia, ma non i lemmi vuoti: l’inglese ne ha centinaia di migliaia. Con `ELENCHI` (`en=../dati/frequenze_en.tsv.gz`) entrano da sole solo le voci dell’elenco, cioè il lessico comune: i lemmi tra le 50 mila forme più frequenti (FrequencyWords), senza nomi propri né locuzioni. Le parole che una catena raggiunge entrano sempre. Con `ESTERNI` (`en`) entrano anche le voci fuori elenco il cui primo etimo è in un’altra lingua (*hound* < inglese medio, *kennel* < anglonormanno), non le formazioni interne (*houndlike*, *doghouse*): `etimo_esterno()`. Le 472 mila voci inglesi con etimologia occuperebbero circa 700 MB, troppo anche per il piano gratuito di Neon da 1 GB; il lessico comune con le parole di etimo esterno circa 180 MB, più le glosse italiane (stima del 6 novembre 2026). Per l’inglese valgono il suo alfabeto in `lemma_valido()` (con æ, þ, ð, ƿ, ȝ dell’inglese antico e medio), le forme verbali in `FORMA` («simple past tense and past participle of») e, per tutte le lingue, `non_parola()` in `filtra.py`: sigle, abbreviazioni, simboli e segni non sono voci (NASA, BBC, SPQR); le sigle diventate parole minuscole (*laser*, *radar*) restano.

**Le glosse non cambiano senza motivo.** Prima resta la glossa già pubblicata, se è ancora tra le candidate (`PRECEDENTI`, il `lessemi.tsv.gz` di `main`: *vacca* resta «cow», \*h₁es- «to be, exist»); poi viene quella della sua voce di Wiktionary, non quella delle menzioni nelle catene altrui (*apis*, «bee (insect of the clade Anthophila)», non il «bee» di un `t=`); poi la più citata: `scegli_glossa()`. Le definizioni e le traduzioni di Claude sono legate alla glossa da cui sono nate, e una lingua nuova non deve farle cadere; quelle nate senza glossa restano quando la glossa arriva. Un suffisso scritto senza trattino non è una base (*forty* < «y»): `arco_impossibile()`, «affisso_come_base».

**Il testo etimologico senza l’albero.** Wiktionary mette davanti al testo un albero etimologico, che Kaikki restituisce appiattito («Etymology tree Latin obstruō Proto-Indo-European *-tis … From obstruō + -tiō.»): `senza_albero()` lo toglie e tiene la prosa, che comincia con una formula fissa («From», «Inherited from», «Borrowed from», «Possibly»…). Nel pacchetto del 7 novembre 2026 erano 25 mila note.

**Lo spazio durante l’import.** Le tabelle d’appoggio contengono tutto il pacchetto: sono unlogged, e con le tabelle temporanee della fusione stanno sul disco locale del calcolo di Neon. Con l’inglese, misurato in locale il 6 novembre 2026: file normali al massimo 584 MB, appoggio 248 MB, temporanee 167 MB; a import finito 571 MB.

**Prima di un import grande, la stima.** `stima_import.py` confronta il pacchetto nuovo con quello di prima e moltiplica le righe nuove per i byte per riga del database vero (indici compresi, misurati il 6 novembre 2026: voce 510, ipotesi 425, passaggio 355 più 100 nella vista delle famiglie, glossa 340, attestazione 336). Per la lingua esaminata conta parti del discorso, nomi propri e locuzioni, dice in che lingua finiscono le catene e stampa un campione da guardare a mano. Il workflow Dati la esegue prima del commit del pacchetto; la misura vera resta quella della build in locale (`[db] spazio occupato`).

## La chiusura delle catene

Una voce italiana dice da dove viene la parola italiana, ma il legame tra un antenato e l’altro lo descrive bene solo la voce dell’antenato. Il caso esemplare è *burro*. La voce italiana scrive «from Old French *bure*, from Latin *butyrum*» con un `der`, che resta un legame indeterminato. È la voce del francese antico *bure* a dichiarare l’eredità da *butyrum*, e solo con quella *burro* e *butirro* risultano allotropi.

Per ogni lingua di chiusura (per impostazione predefinita latino e francese antico) l’importatore legge le etimologie delle voci già presenti nel dizionario, comprese le forme ricostruite del latino volgare. La voce dell’antenato prevale sulle spiegazioni che le voci italiane danno di passaggio. Il perimetro è un solo passaggio: le parole nuove che la chiusura introduce non vengono a loro volta chiuse, salvo con `--passi N`.

Il latino ha richiesto regole proprie:

- **Solo le forme di citazione sono la parola.** *noctem* è *nox*: nominativo e accusativo singolari e infinito si riconducono al lemma.
- **Participi, gerundi, supini, comparativi e superlativi sono parole a sé.** Derivano dalla loro base: *aperto* < *apertus* < *aperiō*. Fonderli faceva di *aprire*/*aperto* e *forte*/*fortissimo* due falsi allotropi.
- **Le altre forme flesse si legano al lemma con un legame indeterminato.** *loro* < *illōrum*, forma di *ille*: così *loro* non risulta allotropo di *egli*.
- **Una pagina che è un lemma non si riconduce a un altro lemma.** *pugnō* è un verbo, anche se è pure il dativo di *pugnus*. Per questo l’indice comprende tutti i lemmi latini (54.627), non solo i 10.068 con un’etimologia.
- **Gli omografi si distinguono con le forme citate.** Forma canonica, infinito e genitivo: *fondare* viene da *fundō* «fondare» (*fundāre*), *fondere* da *fundō* «versare» (*fundere*). A parità vince l’etimologia principale.
- **Più forme nello stesso template valgono come una.** In «ἀββα,ἀββᾶς» vale la forma già presente nel dizionario.

## Le glosse italiane del Wikizionario

Le glosse di Wiktionary sono inglesi. Il Wikizionario (it.wiktionary.org), estratto anch’esso da Kaikki, dà definizioni scritte in italiano: entrano come traduzioni nella tabella `glossa`, con lo strato `wikizionario` (CC BY-SA 4.0), e la voce lo cita tra le fonti quando ne mostra una, anche per le parole collegate.

- **Una definizione vera.** Per ogni voce vale la prima definizione che non sia una forma flessa o un rimando («plurale di…», «terza persona di…», «variante di…»), senza etichette iniziali come «(botanica)» e accorciata a un confine naturale.
- **Nessuna glossa indovinata.** Una glossa si assegna solo se la parte del discorso combacia, oppure se la parola non ha omografi e il Wikizionario ne dà una sola parte del discorso. *torta* e *torta*², entrambi sostantivi femminili, restano senza.
- **La redazione prevale.** Le parole con una glossa italiana di redazione non ricevono la glossa del Wikizionario.

Risultato, ottobre 2026:
- **Parole italiane:** 34.600 su 73.069 hanno una glossa italiana. Sono il 73% delle parole ereditate dal latino e il 58% dei prestiti; il resto sono in gran parte derivati rari che il Wikizionario non registra.
- **Etimi:** 4.975 hanno una glossa italiana, tra cui 2.833 latini e 953 greci.

Dove la glossa italiana manca, l’interfaccia mostra quella inglese e lo dichiara.

## Le voci sono parole

Prima di scrivere le tabelle il parser toglie le voci che non sono parole (`lemma_valido()`), con gli archi che le toccano e le ipotesi rimaste senza archi.
- **In ogni lingua:** niente frammenti di testo, cioè parentesi, uncini o virgolette.
- **Per latino e greco**, salvo le forme ricostruite, solo lettere dell’alfabeto con i loro diacritici, più spazi, trattini e apostrofi interni.

Restano fuori:
- le lettere isolate (A, α, Ϝ), salvo le parole di una lettera con i loro segni (ὁ, ὦ; latino ā, ē, ō);
- i simboli (☉), le abbreviazioni (A., ꝑ) e i numeri (6tus);
- il sillabario cipriota e le lettere epicoriche (ϝοῖκος, ͷοῖκος).

I modificatori in linea dei modelli (`scorciare<t:to shorten>`) si staccano dal termine in `lessema()`.

**Le forme flesse non sono voci, in nessuna lingua** (novembre 2026). Una voce è una forma flessa se ogni suo senso con una glossa lo è (`forma_flessa()` in `filtra.py`):
- lo dice Wiktionary: il modello `nonlemma`, oppure `form_of` o il tag `form-of`;
- oppure lo dice la glossa: «second-person plural present passive indicative/imperative of contemperō», «genitive singular of nox», «superlative degree of piccolo», «past participle of fare».

Serve la glossa perché Wiktionary non marca sempre il senso: prima di questa regola erano entrate così circa 5.000 forme latine, 322 greche e 103 italiane. Basta un senso lessicale perché la voce resti un lemma (*amatus*, «beloved»). Le varianti («alternative form of», «Epic form of») non sono forme flesse.

Una forma flessa non entra mai come voce, nemmeno quando ha un'etimologia sua (*vicinissimo* < *vicino* + *-issimo*, *fatta* < *facta*). Va solo in `forme.tsv`, con il suo lemma: da `form_of`, o dalla glossa quando Wiktionary non la marca («… of contemperō» → *contemperō*; `lemma_della_forma()`). Una catena che la cita si lega al lemma, con la forma citata accanto: *noctem* → *nox*, *battipanni* < *battere* («batti»). Le parole lessicalizzate restano perché hanno anche un senso lessicale: *ottimo* («very good»), *amatus* («loved one»).

Il registro del filtro riporta quante forme ha riconosciuto in tutto e quante dalla sola glossa: un numero che cambia molto da un import all'altro va guardato.

La glossa di un lemma è il suo primo senso che non è una forma (dicembre 2026): nella pagina lettone di *audzināt* la seconda persona plurale, che coincide con l'infinito, viene prima di «to raise, bring up», e la voce prendeva per glossa «second-person plural present indicative of audzināt». Per questa scelta un senso è una forma se Wiktionary lo marca o se la glossa di `FORMA` nomina il suo lemma («… of audzināt»; «second-person plural pronoun: you» non lo è; `senso_forma()`). La prima glossa della pagina, se è un'altra, va nel record (`gf`) e nella nona colonna di `glosse.tsv`: il parser la tiene quando è la glossa già pubblicata, perché le 925 glosse pubblicate di questo tipo (*più*, *spaghetti*, *transversus*) non cambino e le 257 definizioni nate da loro non cadano. Il registro del filtro conta le voci con la «glossa dal primo senso che non è una forma».

Le parole scritte nel sillabario cipriota, che Wiktionary mette sotto il greco antico, diventano voci del **greco arcadocipriota** (`grc-arp`, varietà del greco antico), con il loro indice per segni. Le parole con lettere epicoriche (ϝοῖκος) restano voci del greco, forme attestate, ma fuori dall’indice a 24 lettere, come nell’LSJ, che le cita sotto la forma comune; si trovano con la ricerca.

**Etimologie scritte solo nel testo.** Una voce senza modelli etimologici, ma con un testo che comincia con «From», «Derived from», «Deverbal from» o «Back-formation from» e un modello di menzione («From the verb {{m|it|segare}}»), non si scarta più. La prima menzione diventa un `der` (`menzione_come_der()` in `filtra.py`), cioè un legame indeterminato o una derivazione, mai un’eredità.

Le traduzioni automatiche valgono solo per la glossa inglese che è stata tradotta: se la glossa cambia, la traduzione aspetta il pacchetto successivo.

Per riapplicare le regole a un pacchetto già fatto, senza riscaricare i dump: `python3 filtra_pacchetto.py ../dati`.

Le traduzioni automatiche tentate restano nel pacchetto anche quando la verifica le scarta (terza colonna vuota): un nuovo pacchetto traduce solo le voci nuove o con la glossa cambiata.

## I dizionari del Perseus: latino e greco completi

Wiktionary dà circa 56 mila voci latine e 25 mila greche antiche (pacchetto del 1° novembre 2026, tutte le voci comprese, anche senza etimologia). Perché le due lingue siano complete entrano anche i lemmi dei due dizionari di riferimento che Wiktionary non ha: 22.329 latini dal Lewis & Short e 100.448 greci dall’LSJ. Il latino arriva così a 78 mila voci e il greco a 125 mila. I lemmi vengono dall’edizione digitale del Perseus Digital Library (Tufts University, http://www.perseus.tufts.edu/), con licenza CC BY-SA 4.0:

- *A Latin Dictionary* di Charlton T. Lewis e Charles Short (1879): `lat.ls.perseus-eng2.xml`;
- *A Greek-English Lexicon* di Henry George Liddell, Robert Scott e Henry Stuart Jones (9ª ed., 1940): `grc.lsj.perseus-eng1.xml` … `grc.lsj.perseus-eng27.xml`.

I file TEI vengono dal repository [PerseusDL/lexica](https://github.com/PerseusDL/lexica), fissati a un commit nel workflow «Dati». Entrano come strato `perseus`, con stato `importato` e senza etimologia: la redazione può aggiungerla.

```bash
python3 filtra_perseus.py dati/it/tsv/dizionari.tsv --escludi dati/it/tsv/lessemi.tsv lat.ls.perseus-eng2.xml grc.lsj.perseus-eng*.xml
```

`filtra_perseus.py` usa solo la libreria standard e scrive le stesse colonne di `lessemi.tsv`:

- **Il lemma come il titolo di Wiktionary.** Senza quantità, e per il latino *i* al posto di *j* (*iam*, non *jam*). Il greco dell’LSJ è in Beta Code (`*)/abrwn` → Ἄβρων) e diventa Unicode.
- **La glossa è la prima traduzione che dice qualcosa.** Nel Lewis & Short è il primo dei primi tre corsivi che sia una definizione, saltando le note grammaticali («doub. dim.», «P. a. fin.») e i pezzi di parola (POSIER*unt*). Nell’LSJ è la prima delle prime tre traduzioni del primo senso che ne ha, saltando i titoli citati («Aus Lydien»). Una glossa senza parole piene («of …», «to be») non basta, e una tronca cede a una completa. Le glosse lunghe si fermano al primo punto e virgola.
- **Misurata su Wiktionary.** Sui lemmi che hanno entrambi, il senso principale concorda con la glossa di Wiktionary nel 68% dei casi per il Lewis & Short e nel 76% per l’LSJ; quasi tutti i disaccordi sono sinonimi («an ascending» e «ascent»).
- **La traslitterazione del greco** segue lo schema di Wiktionary e dà l’indirizzo: ἀκρίς → `grc/akris`.
- **Gli omografi** si numerano nell’ordine del dizionario: *abactus*¹, *abactus*².
- **Restano fuori** le voci spurie del Lewis & Short, le voci dell’LSJ che non sono in greco (142) e, con `--escludi`, i lemmi che Wiktionary ha già, con la stessa forma.

Nel database li fonde `importa_dizionari()`, dopo `pulisci_wiktionary()`:

- **Le voci nuove** sono i lemmi che non ci sono già, né in Wiktionary con la stessa forma né nella redazione con la stessa forma normalizzata. Se l’indirizzo è occupato da un’altra parola (ἀκρίς «cavalletta» e ἄκρις «cima» danno entrambi `grc/akris`), la nuova prende il numero d’omografo libero successivo. Le voci già presenti tengono il loro.
- **Le voci che nessuno ha toccato** si aggiornano (glossa e parte del discorso), e si tolgono se il pacchetto non le ha più.
- **Quando Wiktionary arriva a una parola del dizionario,** `importa_wiktionary()` toglie la voce del dizionario e le prende il posto e l’indirizzo, se nessuno l’ha toccata. Se la redazione l’ha toccata (una glossa, un’ipotesi, un rimando), la voce resta e Wiktionary la abbina per lingua e lemma, senza doppioni.
- **Mai per forma normalizzata:** come tra voci di Wiktionary, maiuscola e accento distinguono parole diverse (*carus* e *Carus*).

Le glosse inglesi passano dalla stessa traduzione automatica delle voci di Wiktionary, con il segno ≈. La pagina della voce cita il Perseus tra le fonti, con la licenza.

**Licenza.** Il Perseus chiede di citare il Perseus Digital Library con un collegamento a http://www.perseus.tufts.edu/, di identificare ogni testo con il suo repository (qui sopra e nello strato `perseus`) e di offrirgli le correzioni: se la redazione corregge una glossa che viene da questi dizionari, va segnalata su https://github.com/PerseusDL/lexica/issues.

**Limiti.** La glossa è la prima traduzione della voce, non sempre la più rappresentativa. Quando il dizionario continua con una parola greca o latina la traduzione resta tronca, e porta i puntini: «like an …», «the daughter of a …» (il 4% delle glosse latine, il 7% delle greche). Qualche glossa ha un refuso della digitalizzazione («carue on» per «carve on»). Circa 9 mila voci del Lewis & Short e 25 mila dell’LSJ non hanno una glossa: soprattutto nomi propri e rimandi a un’altra voce.

## Le prime attestazioni

Wiktionary data poche parole italiane: il template `etydate` compare in 187 voci, e altre 50 hanno una data nella prosa («First attested in 1590», «Attested from the 1560s»). Le attestazioni importate sono 231. Si legge solo la data che ha per soggetto la parola stessa: «From Old French *bure* (attested 1150)» data l’etimo, non la parola italiana.

Entrano come attestazioni di tipo lessicografico, con la precisione dichiarata (anno, circa, ante, intervallo, secolo), e la voce le presenta «secondo Wiktionary». Le datazioni sistematiche delle parole italiane stanno nei dizionari storici (DELI, TLIO), che non hanno licenza libera: sono lavoro di redazione.

## Le regole generali

**Le catene si leggono dal testo, non solo dai template.** In «From Latin *carnem*, from Proto-Italic \*karō, from Proto-Indo-European \*(s)ker-» ogni «from» fa proseguire la catena. Le parole che la interrompono sono «or», «compare», «cf.», «cognate», «influenced». Si ferma anche quando il testo comincia a spiegare gli elementi di un composto: in «First element *con-* derives from *cum*…» quello che segue riguarda una parte, non la parola.

**Il tipo di un anello intermedio non viene dal template.** In una voce il template descrive il rapporto tra la parola e ciascun antenato, non quello tra un antenato e l’altro. Per gli anelli intermedi valgono quindi tre regole:
- un’eredità resta tale solo tra lingue in linea genealogica;
- qualunque trasmissione tra due parole diverse della stessa lingua (\*terraceus e *terra*) diventa un legame indeterminato;
- se la forma più recente allunga di almeno tre lettere quella più antica, è un derivato.

**`der` è un legame indeterminato, anche al primo livello.** Wiktionary lo usa sia per «la stessa parola per via non precisata» sia per le derivazioni. Un collaudo con `der` trattato come trasmissione ha raddoppiato gli allotropi calcolati, ma metà dei nuovi erano falsi. Gli allotropi si calcolano quindi solo su eredità e prestiti espliciti.

**Una radice non è una parola.** Dalla radice si arriva per formazione o per legame indeterminato, mai per eredità. Gli affissi (*ex-*, *-oso*) non diventano lessemi: restano testo dell’arco.

**Le radici dichiarate chiudono le catene, ma non sopra un’altra radice.** Se una voce dichiara la radice (template `root`) e la catena si ferma prima, la cima della catena viene attaccata alla radice con un legame indeterminato: «risale a questa radice, percorso da completare». Se la cima è già una radice, la dichiarazione è in conflitto e non si applica.

**Le radici omografe restano distinte.** \*(s)ker- «tagliare» e \*(s)ker- «girare» diventano due nodi grazie all’identificativo dei template (`id=cut`, `id=turn`), con numeri di omografo in ordine alfabetico dell’identificativo. Le citazioni senza identificativo restano su un nodo generico, senza glossa, da smistare in redazione. Una parola ricostruita, che non è una radice, con un identificativo solo è invece una voce sola (vedi «Le parole ricostruite in due voci»).

**Wiktionary vale al massimo «probabile».** Quello che Wiktionary afferma vale 3, mai 4: la certezza è un giudizio di redazione. Gli altri casi:
- «perhaps», «possibly» o un «or» davanti al primo anello abbassano a 2 e l’ipotesi diventa alternativa;
- «uncertain» abbassa a 1;
- la catena vale quanto il suo anello più debole.

**I periodi del latino sono la stessa voce.** Latino tardo, medievale, classico ed ecclesiastico confluiscono nel latino. I titoli latini e greci perdono macron e brevi (*carō* → *caro*); la forma citata li conserva.

**Tra più spiegazioni di un etimo intermedio vince la più vicina, poi la più frequente.** Per *rēx* vince \*rēks, perché discende a sua volta da \*h₃rḗǵs; le altre spiegazioni restano ipotesi alternative.

**La redazione prevale sempre.** Il trattamento dei record dipende da chi li ha toccati:
- se una parola ha già un’ipotesi accolta, quella di Wiktionary entra come alternativa;
- i record di redazione non si toccano;
- i record importati che un redattore ha portato a «rivisto» o «verificato» sopravvivono al reimport.

**Niente cicli.** Il parser toglie l’arco che chiude un ciclo, tipicamente un prestito di ritorno; la fusione controlla i cicli che coinvolgono archi di redazione.

## Validazione

`v_validazione_wiktionary` confronta i calcoli con quello che Wiktionary dichiara. Italiano con chiusura su latino e francese antico, dump del 21 ottobre 2026:

| misura | valore |
|---|---|
| allotropi dichiarati da Wiktionary (`doublet`) | 971 |
| di questi, trovati anche dal calcolo | 279 |
| allotropi calcolati in totale | 822 |
| radici dichiarate da Wiktionary (`root`) | 1.453 |
| di queste, raggiunte dalle catene | 1.246 (86%) |

## Limiti noti

- **Prosa libera.** Le etimologie scritte in prosa senza template restano fuori: dei 54 mila lemmi latini solo 10 mila hanno un’etimologia strutturata. Gli altri entrano lo stesso, senza catena, perché latino e greco entrano interi.
- **Formazioni tra lingue.** 1.261 sono segnalate in `v_anomalie`: per lo più radici indoeuropee collegate direttamente a una parola latina, senza il derivato intermedio.
- **Traslitterazioni mancanti.** 477 parole in scritture non latine ne sono prive: il loro indirizzo contiene caratteri non latini.
- **Radici omografe.** 195 citazioni senza identificativo restano sul nodo generico.
- **Glosse.** Circa 38 mila parole italiane restano con la sola glossa inglese, perché il Wikizionario non le registra; l’interfaccia italiana lo dichiara. Le lingue rare hanno ancora il nome inglese.
- **Date.** Le prime attestazioni importate sono 231: la linea del tempo richiede il lavoro di redazione.

`esempio/` contiene voci reali di Wiktionary e del Wikizionario (CC BY-SA 4.0) usate dal collaudo. Per l’italiano ci sono `lemmi.jsonl` e `glosse.tsv`; per la chiusura `la_*`, `fro_*` e `grc_*`; per le glosse italiane `glosse_it.tsv`; per i dizionari del Perseus `dizionari.tsv`, l’uscita vera di `filtra_perseus.py` per dieci lemmi (CC BY-SA 4.0).

## Caricare i dati già analizzati, senza Python

`dati-wiktionary-it.tar.gz` contiene i file delle tabelle di appoggio prodotti dall’analisi di ottobre 2026, con la chiusura su latino e francese antico, le prime attestazioni e le glosse del Wikizionario (CC BY-SA 4.0). Basta `psql`; l’app fa lo stesso da sola al primo deploy (`scripts/inizializza-db.mjs`):

```bash
tar xzf dati-wiktionary-it.tar.gz && cd tsv
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 <<'SQL'
truncate stg_lingua, stg_lessema, stg_ipotesi, stg_relazione, stg_doppione, stg_radice, stg_attestazione, stg_wikizionario;
\copy stg_lingua from 'lingue.tsv'
\copy stg_lessema from 'lessemi.tsv'
\copy stg_ipotesi from 'ipotesi.tsv'
\copy stg_relazione from 'relazioni.tsv'
\copy stg_doppione from 'doppioni.tsv'
\copy stg_radice from 'radici.tsv'
\copy stg_attestazione from 'attestazioni.tsv'
\copy stg_wikizionario from 'glosse_it.tsv'
select importa_wiktionary();
select importa_glosse_wikizionario();
refresh materialized view mv_allotropi;
refresh materialized view mv_famiglia;
SQL
```

## Greco antico (ottobre 2026)

L'import chiude le catene anche sul greco antico (`CHIUSURA="la:Latin fro:Old French grc:Ancient Greek"`). La chiusura si ripete finché trova voci nuove (`PASSI=5`, si ferma da sola al quarto passaggio), perché il greco forma parole dentro sé stesso: *βούτυρον* da *βοῦς* e *τυρός*, *βοῦς* da \*gʷṓws.

- **Traslitterazione:** le parole greche citate senza `tr=` ricevono una traslitterazione con lo schema di Wiktionary (χ kh, φ ph, υ u, η ē, ω ō, spirito aspro h, γ nasale n). L'indirizzo resta in caratteri latini: *ὄφελος* diventa `grc/ophelos`.
- **Segni vocalici:** ebraico, aramaico, arabo e siriaco li perdono nei titoli, come in Wiktionary (*אַבָּא* → *אבא*). La hamza resta: è una lettera.
- **Incisi tra parentesi:** un inciso chiuso dentro un connettore non interrompe più la catena («from \*gʷous (compare Mycenaean qo-o), from \*gʷṓws»).
- **Radici ambigue:** una radice dichiarata da una voce formata con un prefisso o da più basi non va più in cima alla catena, perché può appartenere a un altro elemento. *Εὔβοια* dichiara \*h₁es- per *εὐ-*, non per *βοῦς*.

Risultati sui dati di ottobre 2026: le parole italiane che arrivano al protoindoeuropeo passano da 10.150 a 12.529 (+23%), quelle nelle famiglie indoeuropee da 14.515 a 19.620 (+35%), quelle che arrivano al protoellenico da 24 a 1.742.

## Glosse italiane aggiuntive (ottobre 2026)

- `filtra_wikidata.py` filtra il dump dei lessemi di Wikidata e ne tiene i lessemi italiani con una definizione in italiano: 21.377 su 65.130. Nel pacchetto dati entrano quelli i cui lemmi sono nel dizionario, ed entrano nel database solo con la stessa parte del discorso: 1.194 parole.
- `traduci_glosse.py` traduce le glosse inglesi degli etimi stranieri senza glossa italiana. Ne tiene 5.657 su 13.486, verificate per ritorno e con il dizionario rovesciato; sono segnate con ≈ nell'interfaccia. Comandi e controlli sono descritti nel README dell'app.
- `stg_glossa_wikidata` e `stg_glossa_tradotta` sono le tabelle di appoggio; `importa_glosse_aggiuntive()` va chiamata dopo `importa_glosse_wikizionario()`.
- Le traduzioni e le definizioni di Claude (`definisci.py`, novembre 2026) sono descritte nel README dell'app: tabella d'appoggio `stg_definizione`, `importa_definizioni()` dopo `importa_glosse_aggiuntive()`.

## Catene ricostruite meglio (31 ottobre 2026)

Quattro regole nuove del parser danno una catena a 3.425 parole italiane che ne erano prive. Le parole che arrivano al protoindoeuropeo passano da 12.529 a 17.767.

- **Le glosse non sono dubbi.** L'incertezza si legge senza le glosse tra virgolette e senza le parentesi: in *chiaroscuro* l'«obscure» della glossa di *oscuro* non è un dubbio.
- **Le voci-affisso hanno per etimo un affisso:** *foto-* < *φωτο-*, *-grafia* < *-γραφία*.
- **Le formazioni di soli elementi si legano agli elementi:** *fotografia* = *foto-* + *-grafia*, due passaggi di composizione. Così i composti dotti raggiungono le loro radici greche e latine (2.635 parole).
- **L'unica ipotesi è accolta, anche se incerta,** e conserva la sua certezza bassa (1 o 2). Il lettore vede l'etimologia con il suo dubbio, invece del vuoto; un'origine ignota diventa un'ipotesi accolta di origine ignota. Le storie del sito seguono solo i passaggi con certezza 3 o 4.

Restano fuori le etimologie scritte solo nel testo, come *sega*: «From the verb segare», senza modello. Il filtro non conserva i modelli di menzione (`m`, `l`); è un lavoro per un import futuro.

## Radici rigorose (novembre 2026)

Il controllo `controlla_radici.py` confronta, per le 2.941 parole che dichiarano la loro radice in Wiktionary (`{{root}}`), la radice dichiarata con la cima della loro catena. Solo il 73% arrivava alla radice giusta, per tre errori del parser:
- **anelli rovesciati.** Gli anelli intermedi incatenano in sequenza le forme citate in un'etimologia, e 211 radici avevano un falso etimo: *\*steh₂-* < *\*stnéh₂ti*, *\*dʰeh₁-* < *\*steh₂-*, *\*bʰoln-* < longobardo *\*palla*. La cima mostrata era sbagliata nel 14% dei casi;
- **omografe mescolate.** Il nodo generico di radici omografe (*\*(s)ker-*) mescolava famiglie diverse: *carne* finiva sotto «girare»;
- **ripiego a caso.** Il ripiego sulla radice dichiarata sceglieva a caso tra due radici (*audientia* sotto *\*dʰeh₁-* «porre»).

Le regole (`arco_impossibile()`, `precisa_omografe()`, `chiudi_su_radici()`), con le loro prove in `collauda.sh`:
- una radice (*\*meh₂-*) non ha etimi automatici;
- un tema (*\*meh₂-tu-*) deriva solo da una radice della stessa lingua;
- nessuna parola deriva da una lingua che discende dalla sua (`antenato_lingua()`, `discende_da()`; un prestito come *\*kaisaraz* < *Caesar* resta);
- un arco verso il nodo generico passa alla radice precisa se tutte le parole sotto la dichiarano;
- il ripiego collega solo con una maggioranza chiara.

Dopo: 86% giuste, 0 radici sotto un loro derivato, 0,4% su un nodo generico. Il resto è soprattutto incompletezza: composti con due radici, catene che si fermano a una parola di una lingua che non leggiamo (inglese), voci latine con l'etimologia nel nuovo modello `{{ety}}`, che il filtro non legge ancora (21.527).

## Il ripiego sulla radice dichiarata, più cauto (7 novembre 2026)

Gli esempi sotto le radici nell'indice hanno mostrato catene false nate dal ripiego (`chiudi_su_radici()`), che lega una cima senza etimo alla radice dichiarata dalle parole che le stanno sotto: *madre* sotto \*h₂el- «crescere», *uomo* sotto \*kh₂eyd- «tagliare», *in* sotto \*steh₂-, *tuo* sotto \*ten-, *cento* sotto la radice araba ق ن ط ر. Contando i voti dal pacchetto: 2.899 delle 4.722 cime legate così si reggevano su un solo voto indiretto, e per le cime grandi quel voto viene quasi sempre da un composto che dichiara la radice dell'altro suo elemento (*immaterial* per \*méh₂tēr, *omicidio* per \*ǵʰmṓ, *island* per \*h₂ékʷeh₂, *enhypostasia* per \*h₁én). Tre cautele, con le prove in `collauda.sh`:
- **la radice di una parola a metà della catena non va in cima:** *quintal* dichiara la radice araba di *qinṭār*, che sta nella sua catena tra *quintal* e *centum*; se la lingua della radice compare sotto la cima, il voto non conta;
- **una forma ricostruita non deriva dalla radice di una lingua attestata** (\*ḱm̥tóm non viene dall'arabo, il protosemitico non viene dall'arabo);
- **una cima grande (almeno 10 parole sotto, `CIMA_GRANDE`) non si lega per un voto solo,** se non è la cima stessa a dichiarare la radice. Nel campione metà di questi legami era sbagliata; l'altra metà era giusta, ma la catena si ferma un passo prima, alla cima, e una catena più corta è meglio di una falsa. Le cime piccole si legano anche con un voto (*olens* sotto \*h₃ed-, una parola araba sotto la sua radice), perché lì il voto viene quasi sempre da una parola vicina.

Il registro del parser conta i voti scartati: `radici_di_una_parola_intermedia`, `radici_attestate_per_forme_ricostruite`, `radici_con_un_solo_voto_lontano`.

## Le parole che abbiamo già (7 novembre 2026)

Molte voci entrano perché una catena le cita, ma restano senza etimologia. La stima dell'import (`stima_import.py`) ora le conta per lingua, prima e dopo. Quattro cause, quattro rimedi:
- **lingue non lette.** L'etimologia si legge solo nelle lingue di chiusura: napoletano 48 voci senza etimologia su 63, spagnolo 1.648 su 2.281. La chiusura ora comprende una quarantina di lingue in più, di cui entrano solo le voci che le catene raggiungono (spagnolo da 1.653 a 710, olandese da 713 a 295, napoletano da 48 a 32). Kaikki toglie anche i trattini dal nome del file delle proto-lingue (*ProtoGermanic*): `scarica()` prova i due nomi;
- **latino e greco dei dizionari.** Le voci del Lewis & Short e dell'LSJ non avevano etimologia, ma i dizionari la scrivono nel tag `<etym>`: la base (*anguinus*: *anguis*), il composto (*anguicomus*: *anguis-coma*), il prefisso (*abduco*: *ab-duco*), «id.» per la voce precedente; l'LSJ la base in Beta Code (ἀγυρτάζω: ἀγύρτης). `filtra_perseus.py --etimi` le legge, `importa_etimi_dizionari()` le porta come ipotesi con la fonte, certezza 3, solo per le voci senza altre etimologie e con esito ed etimo certi (un lemma con più voci è ambiguo). Radici e confronti («root ten», «cf. Sanscr.», una parola greca da sola: *aratrum*, ἄροτρον, sono affini) restano fuori;
- **composti con preverbo.** Dove i dizionari tacciono, `analisi_composti.py` riconosce un prefisso seguito da una parola nota: καταδάπτω = κατα- + δάπτω, *transtollo* = trans- + *tollo*. È un'analisi di superficie (*procuratrix* viene da *procuro*, non da pro- + *curatrix*): entra come «Analisi della forma», certezza 2, senza fonte, e le storie non la usano. Mai un nome proprio come base, ἀ- privativo solo davanti a consonante, i prefissi latini assimilati solo davanti alla loro consonante. Sulla copia di produzione: latino da 42.177 voci senza etimologia a 31.002, greco da 110.568 a 78.618;
- **italiano.** Una forma flessa citata in una catena italiana (*occhi* in *quattrocchi*) restava una voce a sé, senza etimologia: ora va al suo lemma come forma citata (`--forme-base`, il `forme.tsv` della lingua di partenza). Il filtro legge anche `deverbal`, `it-deverbal fpp`, `pseudo-loan`, `{{surf}}` quando non c'è altro etimo, e le etimologie scritte solo a parole, se la prima frase è semplice: «Deverbal of domandare», «Past participle of trovare», «From Latin dominus», «From divertire + -ente»; mai «Possibly», «Compare» o un influsso. Il registro del filtro ne mostra 25 esempi («dal testo»): *andante* ← *andare*, *fattoria* ← *fattore*, *vite* ← lat. *vītis*. Se la voce non ha altri etimi valgono anche il composto di verbo e oggetto (`{{it-verb-obj|girare|Sole}}`: *girasole*, 1.289 voci), `{{from|it|l'aquila}}` e la contrazione di parole singole (*c'è* = *ci* + *è*, non *vaffanculo*).
- **affissi ricostruiti.** Con le proto-lingue nella chiusura sono entrate voci come *\*bʰéreti* = `{{af|ine-pro|*bʰer-|*-eti}}`, e il parser prendeva il suffisso per la base: l'asterisco nascondeva il trattino di *\*-eti*, e la radice *\*bʰer-*, che finisce con il trattino, sembrava un prefisso. Le catene finivano su *\*-eti* (*dicto*, *prositi*). Ora (`e_affisso()`) l'asterisco non conta, e una forma ricostruita che finisce con il trattino è una radice o un tema, cioè la base.

## Altre etimologie e omografi (7 novembre 2026, secondo giro)

- **Wikizionario.** Delle 60 mila voci italiane senza etimologia utile in Wiktionary inglese, 18 mila ne hanno una nel Wikizionario. `etimi_wikizionario.py` ne legge le frasi brevi e regolari («dal latino avarus», «composto da ago e puntura», «da osso», «participio passato di …»; «vedi …» con certezza 2), mai quelle che dubitano o «Etimologia mancante», e scrive righe come gli etimi dei dizionari, con opera «Wikizionario». Valgono solo per le voci che il dizionario ha già senza etimologia, con l'etimo tra le sue voci. Se il dump non si scarica, il workflow tiene le righe del pacchetto di `main`, perché un pacchetto senza le toglierebbe dal sito.
- **Greco, suffissi e composti.** L'analisi della forma (`analisi_composti.py`) riconosce anche una base con un suffisso regolare (σκοτίζω = σκότος + -ίζω, σκοτεινότης = σκοτεινός + -ότης) e i composti di due parole note con la vocale -ο- (μοσχομάγειρος = μόσχος + μάγειρος), la seconda di almeno cinque lettere e con la consonante iniziale: con elisioni e parole corte i composti sbagliavano una volta su due. Certezza 2.
- **Omografi con una radice.** Una pagina con più etimologie di cui una sola è una radice (sanscrito वा: la congiunzione «o» e la radice «soffiare»): l'etimo citato senza altri indizi è la radice (`idx['omo_radice']` in `carica_chiusura()`). *nirvāṇa* risaliva a \*-we, la congiunzione.
- **Dump che Kaikki non ha per lingua** (protoellenico, francone, basso tedesco medio): si cercano tutti insieme nel dump grezzo di Wiktionary inglese (`raw-wiktextract-data.jsonl.gz`), tenendo le righe con il loro codice.
- **Il controllo delle radici** conta come giusta la radice dichiarata in forma generica (\*bʰeh₁-) con la catena sulla variante precisa (\*bʰeh₁- «scaldare»): le «omografe generiche» erano per 375 su 401 questo, e scendono allo 0,2%.

## Il sistema nuovo di Wiktionary: {{ety}} e {{etymon}} (novembre 2026)

Nel dump latino 21.527 voci scrivono l'etimologia con `{{ety}}` o `{{etymon}}`, che il filtro non leggeva: restavano senza catena. Il modello ha come argomento 1 la lingua della voce, poi parole chiave con i due punti seguite dai loro termini: `{{ety|la|:af|fābula<id:discourse>|-lus<alt:-la>}}`, `{{ety|it|:inh|la:aquila}}`. Un termine senza prefisso è della stessa lingua; senza parola chiave vale `:from`. Dice solo il primo livello: gli etimi hanno le loro voci.

- `da_ety()` converte il primo etimo nel modello classico equivalente: `:inh` → `inh`, `:bor`/`:lbor`/`:ubor` → i prestiti, `:der`/`:from` → `der`, `:af` → `af`. `:influence` e le parole chiave che non danno un etimo non contano.
- **I preverbi.** Nei composti latini e greci un preverbo scritto come parola (`ad`, `κατά`), quando non è l'ultimo elemento, diventa un prefisso: *acquiēscō* va con *quiēscō*, non con *ad*.
- **Quando vale.** Solo se nessun modello classico dà già un etimo (`porta_etimo()`). `{{suffix|la|-ia}}` senza la base non lo dà, e allora vale `{{ety}}`: così *fabella* va con *fābula*. Un termine vuoto (`itc-pro:`) non è un etimo, e `lemma_valido()` non accetta lemmi vuoti.
- **Le abbreviazioni.** Quelle dei modelli classici (`suf`, `pre`, `com`, `con`, `univerbation`, `back-formation`…) diventano il modello pieno.
- **Il risultato.** Le voci latine con etimologia passano da 10.060 a 32.545, e le ipotesi del pacchetto da 97.847 a circa 120.300; le catene giuste nel controllo delle radici restano all'86%.
- **La diagnosi.** `SENZA=…` scrive le cause dei lemmi senza etimologia (nessuna, solo testo, modelli non letti), `DIAGNOSI_MODELLI=…` e `DIAGNOSI_PAROLE=…` stampano esempi grezzi nel registro.

*Audientia* resta senza catena: la sua pagina ha `{{suffix|la|-ia}}` e scrive la base *audiēns* solo nel testo. Servirà la lettura della prosa.


## Composti, varianti e greco appreso (7 novembre 2026, terzo giro)

- **Composti con due radici.** Un affisso che viene da una parola lessicale (*radio-* < *radius*, *bio-* < βίος, *-φόρος* < φέρω) è un elemento di composizione: la parola che lo usa (*radioattivo* = *radio-* + *attivo*) riceve il secondo etimo, `composizione`, e sta in tutte e due le famiglie (`elementi_di_composizione()`). Non i suffissi diventati grammaticali (*-mente*, *-ly*, `ELEMENTI_GRAMMATICALI`), non gli elementi che vengono da un affisso o da una forma ricostruita, e solo se l'elemento comincia con lo stesso suono della parola: nei dati *-ulentus* risultava da *frustum*. «In breve» mostra tutti gli etimi del primo passo (A + B) e tutti i capostipiti; il controllo delle radici conta come giusta una catena che arriva alla radice dichiarata per un altro elemento del composto (77% con questa misura).
- **Ricostruzioni alternative.** Wiktionary scrive a volte la stessa radice in due modi, e le parole si dividono tra le due pagine: *give* dichiara \*gʰebʰ-, *habeō* \*gʰeh₁bʰ-. Il filtro conserva, per le pagine ricostruite, i sensi «alternative reconstruction of» (`alt_of`) e le «Alternative reconstructions» (forme con il tag `alternative`) in `varianti.tsv`; il parser lega la variante alla forma principale con un passaggio `variante`, certezza 3 (`unisci_varianti()`), e le due famiglie diventano una. È l'unico etimo ammesso per una radice, perché non è un etimo ma la stessa radice. Solo tra voci che ci sono già, nella stessa lingua, per una variante senza etimo e con una sola forma principale; se le due pagine si citano a vicenda è principale quella con più parole sotto. Mai per somiglianza di grafia: \*ker- e \*ḱer- restano due radici.
- **Greco, regole apprese.** `apprendi_greco.py` impara le regole di formazione dalle voci greche di etimologia nota (le relazioni accolte di Wiktionary e le righe dell'LSJ): suffissi (σκοτίζω < σκότος: -ιζω al posto di -ος), prefissi, secondi elementi dei composti (-φόρος è φέρω). Misura ogni regola, comprese quelle scritte a mano in `analisi_composti.py`, dove scatta sull'80% delle voci note: è giusta se la base è un etimo della voce, o se ha con l'etimo un antenato comune nel greco (εὔσηπτος = εὐ- + σηπτός, e σηπτός viene da σήπω). Restano le regole con almeno 5 casi, l'85% nella famiglia giusta e il 50% esatte; poi si misura tutto sul 20% tenuto da parte. Sul pacchetto del 7 novembre: le regole scritte a mano, tutte insieme, indovinavano la famiglia il 57% delle volte (esatte il 41%: prefissi 38%, suffissi 51%, composti 25%); le regole scelte l'84% (esatte il 79%). Le voci greche analizzate scendono così da 40.155 a 3.494 (συνείλησις < συνειλέω, κήρυξις < κηρύσσω, ἑτερογνωμοσύνη < ἑτερογνώμων): le altre analisi erano sbagliate quasi una volta su due. Le righe greche di `analisi_composti.py` sono sostituite da queste; il latino resta com'è, non ancora misurato. Il rapporto è nel registro del workflow Dati («Greco, regole apprese»).
- **Wikizionario, solo voci.** Le righe del Wikizionario si scrivono solo se la parola e l'etimo sono voci del dizionario: le forme flesse («comprò: vedi comprare») ne davano 475 mila, inutili, nel pacchetto.
- **I due Wiktionary a confronto** (regola di Giovanni). Per ogni parola italiana con un'etimologia sia in Wiktionary inglese sia nel Wikizionario, `confronta_wikizionario.py` segna la riga del Wikizionario: «concorda» se il suo etimo sta nella catena di Wiktionary, anche più in alto o in un'altra forma di citazione (*ascendĕre* e *ascendo*, *papam* e *papa*, *cycnus* e *cygnus*, gli affissi e le forme citate compresi); «discorda» se dà un'origine che la catena non ha (*miniera* dal francese *minière*, *contado* dal provenzale *comtat*, *regata* dal veneziano); niente se sono due analisi italiane diverse ma possibili (*tavolo* da *tavola* o dal latino), o una formazione italiana per Wiktionary e un prestito dotto per il Wikizionario (*ottaedro* = *otta-* + *-edro*, o dal greco ὀκτάεδρος). Le righe «vedi» delle parole che hanno un'etimologia vanno via. In `importa_etimi_dizionari()` l'accordo diventa un rimando al Wikizionario («accoglie», nota «concorda con Wiktionary») sull'etimologia accolta di Wiktionary; il disaccordo un'ipotesi alternativa con certezza 2 e il gruppo «Wiktionary e Wikizionario discordano» nella lista `catene-da-sistemare`. Mai sulle voci che la redazione ha toccato. Sul pacchetto del 7 novembre: 95% concordano, 1% discordano (202 parole: *troppo* dal francese *trop*, *sabbia* dal francese *sable*, *molo* dal latino *moles*), 445 analisi diverse; nella copia di produzione 12.123 rimandi e 187 alternative. Gli aggettivi delle varietà staccati da una virgola («dal latino tardo, aciarium») non sono l'etimo: 22 righe tolte dal pacchetto. Il lettore del Wikizionario ora scarta le locuzioni («dal latino contra passum», «dall'inglese hand in cap»), legge le varietà con l'aggettivo («latino moderno», «latino volgare») e vuole l'etimo nella scrittura della sua lingua.

## Analizza un testo (8 novembre 2026)

La pagina «Analizza un testo» (`/it/analisi`) mostra da quali lingue vengono le parole di un testo italiano, come la «distribuzione etimologica» di Teodorescu, Bolea e Teodorescu (IEEE HPEC 2025). Le forme flesse vanno al loro lemma con la tabella `forma_lemma`: il workflow Dati ne ricava il file `dati/forme_it.tsv.gz` con `forme_frequenti.py`, dalle forme flesse di Wiktionary (il `forme.tsv` dell'italiano) ristrette alle 50 mila forme del lessico di frequenza, e `importa_forme()` lo carica per differenza. Una forma che è anche un lemma (*era*, *porta*) conta per ciascun lemma possibile in parti uguali. Per ogni lemma `analizza_testo()` risale la catena accolta finché resta in italiano (l'italiano antico compreso): la prima lingua diversa, raggruppata per lingua madre (il latino volgare sotto il latino), è l'origine, e il tipo di quel passaggio dà la via (popolare, dotta, prestito, altro). Le forme del Wikizionario («vedi comprare») non bastano: mancano le più frequenti (*anni*, *fatto*, *era*, *sono*, *ho*).

### Più forme e le parole comuni (9 novembre 2026)

Dopo le prime prove («non riconosce referto, gli articoli, le coniugazioni, i pronomi») l'analisi riconosce, delle 500 parole più frequenti del lessico, tutte tranne quattro (*ok*, *po*, *eh*, *sara*; prima ne mancavano 39), e delle prime mille tutte tranne 20, quasi solo nomi e parole inglesi dei sottotitoli.

- **`forme_analisi.tsv`** (`filtra.py`, `ANALISI`): serve solo all'analisi; `forme.tsv`, che lega le forme citate nelle catene, non cambia. Contiene i sensi «form of» anche nelle pagine che hanno altri sensi (*giorni*: «plural of giorno» e «days»), i lemmi multipli divisi (*hanno*: «avere,havere<l:obsolete>»; *nel*: «in il»), le riduzioni lette dalla glossa (*dalla* = *da* + *la*, *l'* = *lo*, senza le parole inglesi della glossa) e le tavole delle forme dei lemmi (*avere*: *ho, hai, ha, hanno*; *suo*: *sua, suoi, sue*), non quelle degli articoli, che elencano gli altri articoli (*la*: *il*), né le forme con le maiuscole (il numerale *I* di *primo*).
- **`forme_frequenti.py`** segue una forma fino alla voce solo attraverso le forme elise (*dell'* → *l'* → *lo*: una grafia antica come tramite portava *hai* a *a* + *i*), scarta le pagine di servizio di Wiktionary (*i/languages A to L*) e legge con l'accento le forme che il lessico dei sottotitoli scrive senza (*piu* → *più*, *puo* → *può* → *potere*).
- **`forma_lemma.sostituisce`**: una riduzione o una grafia senza accento conta per i lemmi a cui rimanda, non per la voce omonima senza etimologia (*dalla*, *l'*).
- **Parole comuni senza etimologia** (`wiktionary.py --comuni it=../dati/frequenze_it.tsv.gz`): nella lingua principale entrano anche i lemmi senza etimologia del lessico di frequenza, minuscoli e di una parola (*referto*: 2.890 voci in più, 4 MB). L'analisi li riconosce, «senza un'origine nel dizionario» finché Wiktionary o il Wikizionario non ne danno una.
- ***il* < *lo***: Kaikki non conserva i modelli di menzione dell'etimologia di *il* (resta solo {{cog|scn|lu}}); «From earlier 'l, a reduced form of lo» si legge dal testo (`menzione_come_der()`), e *il* entra nella catena di *lo* (< latino *ille*).
- **Colori**: la casella e il pulsante usavano due variabili che il sito non definisce, e nel tema scuro restavano bianchi; ora seguono il tema. La pagina è anche nel menu in alto («Analizza»).
- **Altre forme** (seconda prova): *ha* non dimezza più il peso con l'omografo senza etimologia (un omonimo senza etimologia non conta come lemma possibile); *po* → *po'* → *poco*, *sara* → *sarà*, *un'* → *una*, *perchè* → *perché* (`completa()` in `forme_frequenti.py`: prima l'apostrofo che i sottotitoli tolgono, poi l'accento, la vocale di una forma elisa); i pronomi restano fuori dalle tavole delle forme, come gli articoli.
- **Le parole che sono già voci** (terza prova): l'import di prova mostrava *la* letta anche come *là*, *se* come *sé*, *e* come *essere*, *da* come *dare*, *su* come *suo* e *ne* come *in* (sensi arcaici). Ora una parola che è una voce prende altri lemmi solo dalle tavole delle forme (*era* → *essere*, *do* → *dare*), mai dai sensi «forma di» della sua pagina né da una variante accentata; e `forme_analisi.tsv` lascia fuori i sensi arcaici, poetici, letterari e non standard (`MARGINALI` in `filtra.py`: *po'* è *poco*, non *poi*).
- **Lista `senza-etimologia`**: le parole comuni (prime 30.000 per frequenza) senza nessuna ipotesi, né forme di altre parole né omografi di una voce con etimologia; nel cruscotto della redazione e nell'editor.
- **Il Perseus senza riscritture**: `importa_dizionari()` toglie l'etimologia di una voce del Perseus solo se la voce va davvero via; una voce che il pacchetto non ha più ma che una catena di Wiktionary usa resta, con la sua etimologia (prima 576 ipotesi si toglievano e rimettevano a ogni import: *orbatio*, etimo dell'inglese *orbation*).
- **Voci spurie**: niente lemmi con il codice di un'altra lingua davanti (*xaa:زوق* nelle voci spagnole: ora è la voce *زوق* dell'arabo andaluso) né con la barra.

## Il Wiktionnaire per il francese (8 novembre 2026)

La regola dei due Wiktionary vale anche per il francese. `etimi_wiktionnaire.py` legge dal dump del Wiktionnaire di Kaikki (`frwiktionary`, letto mentre si scarica: è grande) la prima etimologia di ogni parola francese, tolta la data tra parentesi («(XIIe siècle)», «(Date à préciser)»): «Du latin X», «De l’ancien français X», «Emprunté à l’anglais X», «Dérivé de X, avec le suffixe -Y» (il suffisso va nella colonna dell’affisso), «Composé de X et de Y», «Déverbal de X», «Voir X» (certezza 2). Mai una frase che dubita, mai una forma ricostruita. Le righe hanno opera «Wiktionnaire» e provenienza `wiktionnaire`; `confronta_wikizionario.py … fr Wiktionnaire` le confronta con Wiktionary come per l’italiano, e `importa_etimi_dizionari()` le tratta come quelle del Wikizionario: etimologia dove manca, rimando «concorda con Wiktionary», alternativa con certezza 2 e gruppo «Wiktionary e Wiktionnaire discordano» nella lista di lavoro. In bibliografia, accanto al TLFi e al FEW, il DMF e il DEAF.

Il primo giro (8 novembre): 13.615 etimologie lette su 425.504 voci francesi con un’etimologia, di cui 151.776 scartate perché la parola o l’etimo non sono voci del dizionario. Dove ci sono tutte e due, il Wiktionnaire concorda con Wiktionary il 94% delle volte (11.734), discorda sull’origine il 2% (279: *seuil* dal latino *solea*, *ballon* dall’italiano *pallone*), dà un’altra analisi francese 487 volte (*ouvrage* da *ouvrer*). Nell’import di prova sulla copia della produzione 718 parole francesi senza etimologia ne ricevono una dal Wiktionnaire (*incandescence* < *incandescent*, *gliome* < γλοιός), 254 hanno l’alternativa del disaccordo, 11.158 etimologie di Wiktionary citano anche il Wiktionnaire. Gli inizi non letti più frequenti erano «Mot dérivé de» (7.365, spesso scritto «motdérivé» perché Kaikki toglie lo spazio dopo il corsivo), «Locution composée de» (9.865) e «Dénominal de» (1.120): dal secondo giro si leggono. Restano i composti di più di due elementi (18.907); «Voir à» (101.082) sono forme flesse.

## Numerali, ipotesi discusse e linea del senso (8 novembre 2026)

Giovanni ha segnalato che *tréyes* («tre») derivava da qualcosa. La catena dei numerali, nel pacchetto dell'8 novembre, in sette lingue:

| numero | dove arrivavano | perché |
| --- | --- | --- |
| 3 | *tre*, *tres*, τρεῖς, *trois*, *три* → *ǵembʰ-* «dente» | *tryzub*: «три (… ultimately from *tréyes) + зуб (… ultimately from *ǵómbʰos)», letto come catena |
| 8 | *acht*, *eight*, ὀκτώ, *восемь* → *ǵónu* «ginocchio»; *otto*, *octo*, *huit* fermi al protoitalico | *octagon* («ὀκτώ … + γωνία (… from *ǵónu)»); *oktō*@eight senza la sua pagina |
| 7 | tutte → protosemitico *šabʕ-* | *septḿ̥*: «similar to Proto-Semitic *šabʕ-, from which it may be a borrowing», accolto come certo |
| 1 | *uno*, *unus* → *ís* | *h₁óynos*: «perhaps built on the pronominal stem», promosso ad accolto |
| 2, 3, 6 | *two*, *zwei*, *drei*, *three*, *шесть* fermi a metà | voci doppie con un identificativo (*þrīz* e *þrīz*@three) |

Le correzioni in `wiktionary.py`: un «+» o una parentesi aperta prima di un etimo fermano la catena (`catene_ferme_al_composto`); «may», «might», «could» sono un dubbio e «similar to», «resembles» un dubbio forte; una parola PIE con un'etimologia solo dubbia non la vede promossa (`alternative_pie_non_promosse`), e una parola PIE la cui pagina non dà un etimo non lo prende dalle catene di altre pagine (`intermedi_pie_senza_etimo`); una voce citata solo con `id=` fa leggere lo stesso la sua pagina, e si unisce alla voce della pagina se è l'unica variante o se la pagina si dà lo stesso identificativo (`identificativi_uniti`; le radici omografe restano distinte). Dal 24 dicembre 2026 la regola è un'altra: vedi «Le parole ricostruite in due voci».

**Le ipotesi discusse.** Gli etimi introdotti da «or», «alternatively», «otherwise», «another theory», con «from» o «borrowed» e senza «compare», «cognate», «related», entrano come ipotesi alternative con certezza al massimo 2 (`ipotesi_alternative_dal_testo`): *pazzo* aveva solo *barrezzen* (antico alto tedesco, «odiare»), ora ha anche il francese *page* e il latino *patiēns* («sofferente», da *patior*, l'area del patire). A parità di certezza resta accolta l'ipotesi principale del testo. Un legame con πάθος, che Wiktionary non dà, lo aggiunge la redazione con la sua fonte.

**La linea del senso** (regola di Giovanni). `controlla_sensi.py` misura sulle glosse inglesi del pacchetto: due glosse hanno un legame evidente se condividono una parola piena o una contiene l'altra (*seventh*, *seven*). Negli archi accolti il legame è evidente nel 51% dei casi (eredità 62%, prestito 51%, derivazione 54%, composizione 44%), con un etimo a caso nello 0,6%: quando c'è, la linea è quasi certa. Quando manca non prova niente: WordNet (similarità di Wu e Palmer tra le parole delle glosse) non separa gli archi veri senza parole in comune dalle coppie a caso (sotto 0,35 il 40% contro il 52%), e dei 38 archi PIE «parola < parola» senza legame evidente 35 sono passaggi di significato veri (*uovo* < *uccello*, *cavallo* < *veloce*, *regina* < *re*) e 3 errori (*oḱtṓw* < *ǵónu*, *kn̥h₂ónks* < *ǵómbʰos*, *upo* < *stéh₂tis*), tutti della lettura dei composti, corretta alla fonte. Per questo il controllo non toglie archi: `legame_di_senso()` mette nella lista di lavoro, gruppo «Senza linea di senso», gli archi tra due parole ricostruite della stessa lingua senza legame evidente (1.332 sulla copia locale, prima le parole PIE), dove va tracciato il passaggio di significato o corretto l'arco. Il passo successivo è far ipotizzare a Claude il passaggio di significato per questi archi (segnato ≈), misurato prima su un campione.

## Le glosse del Wikizionario e gli omografi (9 novembre 2026)

Giovanni ha segnalato *brew*² come «etimologia assolutamente errata». L'etimologia era giusta (*brew*², dialettale «ciglio di un colle, sporgenza», viene da *brow* «sopracciglio»: inglese medio *brewe*, inglese antico *brū*); sbagliata era la glossa italiana, «fermentazione, infusione», presa dal Wikizionario. Il Wikizionario ha una pagina per parola, con le sezioni per parte del discorso; Wiktionary una voce per etimologia. `importa_glosse_wikizionario()` abbinava per parola e parte del discorso, ed escludeva solo gli omografi con la stessa parte del discorso: *brew*¹ è registrato come verbo, e il sostantivo del Wikizionario («infusione») è andato all'unico *brew* sostantivo, *brew*².

Sulla copia della produzione le glosse del Wikizionario su parole con omografi erano 2.510 (1.450 inglesi, 641 italiane, 238 latine, 100 francesi); in un campione di 30 inglesi 8 erano di un altro omografo (*grab*², un'imbarcazione: «presa»; *back*², una vasca: «schiena»; *fake*², una spira di cavo: «falso»), e lo stesso tra italiane e latine (*lustro*² «purificare»: «vagabondo»). In più 2.901 voci avevano come glossa il segnaposto «definizione mancante; se vuoi, aggiungila tu» (7.148 righe nel pacchetto), e la funzione non toglieva mai una glossa del Wikizionario che non valeva più.

Ora: niente glossa del Wikizionario a una parola con omografi nella sua lingua (vale la traduzione della glossa della voce, che il workflow Dati ora fa anche per loro); il segnaposto si scarta in `filtra_wikizionario.py` e nell'import; le glosse importate che non valgono più se ne vanno (6.024 sulla copia locale), con una guardia se la tabella d'appoggio è vuota. Wikidata escludeva già gli omografi.

## La linea del senso: fattibilità (8 novembre 2026)

Una «linea del senso» mostrerebbe, sotto la linea del tempo di una voce, come cambiano i contesti d'uso di una parola da un'epoca all'altra. Le due fonti proposte:

- **Latino, LatinISE** (Barbara McGillivray, 2012; LINDAT, handle 11234/1-2506, CC BY-SA 4.0 per la versione del 2012; la versione 5 ha autori e date corretti a mano per i testi prima del 600, licenza da controllare sulla sua pagina). È fattibile: i testi sono lemmatizzati e datati con l'anno (la copia di lavoro nel repository GitHub `BarbaraMcG/latinise` ne ha 1.153, dal 450 a.C. al 2005, ma senza una licenza dichiarata: si usa quella di LINDAT). Per ogni lemma latino e per epoca (repubblicana, imperiale, tarda, medievale, neolatina) si contano le parole che lo accompagnano; sul sito andrebbero solo i contesti, con le loro glosse, mai un senso interpretato in automatico. Prima di usarla si misura: le 40 parole latine di SemEval-2020 (task 1, costruito su LatinISE) hanno un grado di cambiamento annotato a mano, e la misura calcolata deve concordare con quello. LINDAT non si raggiunge da una sandbox: lo scaricamento andrebbe nel workflow Dati, come i dump di Kaikki.
- **Italiano, DIACR-Ita** (EVALITA 2020): non serve. Sono 18 parole bersaglio e due periodi del secondo Novecento, da un corpus di articoli de «L'Unità» che si ottiene solo firmando un accordo di licenza (il sito del compito è CC0, i dati no): non si potrebbe né ridistribuire né mostrare. Per l'italiano servirebbe un corpus storico aperto e datato; per ora non ne abbiamo uno.

## Lingue e radici in ordine (8 novembre 2026)

- **Le lingue nel loro albero.** Delle 1.093 lingue della copia di produzione, 778 non avevano famiglia: il parser la dà solo alle lingue curate e a pochi prefissi di codice. `lingue_wiktionary.py` legge i moduli di Wiktionary (`Module:languages/data/…`, `Module:etymology languages/data`, `Module:families/data`): per ogni codice il nome, la famiglia, gli antenati, e per le lingue etimologiche la lingua madre (latino volgare › latino classico); per ogni famiglia la famiglia madre (italo-romanzo › romanzo › italico › indoeuropeo). Per le lingue del pacchetto aggiunge il nome italiano dall'etichetta di Wikidata («lingua basca» → *basco*). `importa_lingue_wiktionary()` completa, solo dove mancano, la famiglia (la cima della catena), il ramo (il più preciso che ha un nome: italico, slavo, baltico…), l'antenato (il primo che è una lingua del dizionario, anche attraverso antenati che non lo sono: catalano › catalano antico › latino) e la varietà, e corregge i nomi letti male dal testo dei modelli («calque of Western Apache», «borrowed from Polari»). Sulla copia di produzione: 768 famiglie, 167 rami, 121 antenati, 633 nomi italiani; restano senza famiglia 9 lingue. I codici finti come «+univ» (il nome di un modello letto come lingua) il parser ora li scarta.
- **L'indice delle radici.** Solo forme ricostruite in cima a una famiglia (9.906), per protolingua; ogni radice ha un'area di significato tra diciotto (corpo, parentela, movimento, percezione…), proposta da Claude con il lotto «aree» di `definisci.py` dalle glosse e dai discendenti. La prima classificazione (8 novembre 2026) l'ha fatta Claude in una sessione, senza l'API, con lo stesso elenco di aree: 9.507 radici in `dati/aree_radici.tsv.gz`; le 399 rimaste senza area sono quasi tutte nomi propri di persona (persiano antico, gallico, protogermanico). Prima di salvarla un controllo ha confrontato, per le radici con un indizio sicuro (suffissi, numeri, parentela, animali, parti del corpo), l'area con quella delle radici vicine, e ha trovato e corretto un tratto di 255 aree scalate di un posto. Il lotto serve per le radici nuove. Senza aree l'indice è alfabetico, con le iniziali.

## I derivati inglesi (28 novembre 2026)

`stima_derivati.py`, nel giro Dati con `IN_FAMIGLIA=en` e `DERIVATI=en`, scrive due elenchi che il parser legge:

- `--scrivi-etimi` (parser: `--in-famiglia en=elenco`): le voci il cui primo etimo è una voce del pacchetto pubblicato (*abolitionist* < *abolition*), e i loro derivati dichiarati. È un livello solo: non entra una voce il cui etimo è entrato nello stesso giro; senza questo vincolo, il 28 novembre, entravano 292 mila voci;
- `--scrivi` (parser: `--derivati en=elenco`): le voci senza nessuna etimologia che sono derivati trasparenti di una voce del dizionario o di una che entra (*aeratable* < *aerate*). `importa.sh` scrive per loro le righe di analisi in `etimi_dizionari.tsv`, saltando quelle già scritte da `apprendi_derivati.py`.

La base è il pacchetto su cui l'ambito è stato scelto, quello della pull request 49 (`BASE_DERIVATI_COMMIT` nel workflow Dati, `BASE_DERIVATI` per `importa.sh`), non quello del ramo: il pacchetto pubblicato contiene già i derivati, che con lui come base non mancherebbero più, uscirebbero dal pacchetto e farebbero da base a un secondo livello. La sessione del 28 novembre lo evitava rimettendo `dati/` al pacchetto della pull request 49 prima di ogni giro.

Le regole si misurano come in `apprendi_derivati.py`, ma solo dove si applicano. Le voci con `{{prefix}}` o `{{suffix}}` su una voce del dizionario (*unhelpful* < *helpful*, 105.971) servono a imparare le regole e restano fuori: il rapporto le conta a parte. Con `--mostra parola,…` (`MOSTRA_DERIVATI` nel workflow) la stima dice perché una parola entra o no: le regole che scattano, la loro misura e i casi fuori dalla famiglia.

## L’incertezza come alternative (16–22 dicembre 2026)

Richiesta di Giovanni del 16 dicembre 2026: «se l’origine è incerta basta mettere le alternative» (*ventilatore* finiva sotto due radici, \*h₂wḗh₁ti e \*h₂weh₁). Il parser non sceglie più tra teorie che la pagina lascia alla pari. Ogni giro si è misurato con un banco di pagine vere, giudicate a mano, che gira nel collaudo del parser (`import/esempio/incertezza_*.jsonl`; `import/collauda.sh`: 156 voci più sette gruppi di catene, ciascuno «come lo vogliono i giudizi»), e con un contatore per regola nel registro del parser.

- **Proposte.** Le ipotesi elencate («proposed derivations include», «two theories», «Etymology proposals») sono alternative con certezza al massimo 2. Resta accolta la proposta che la pagina preferisce («more probable»), o l’elemento comune a tutte (*boterham* < *boter*), con certezza al massimo 2; con «none … convincing» l’origine accolta è ignota. Una proposta unica, anche incerta, è l’accolta con certezza al massimo 2 (\*supnós < \*swep-). La radice dichiarata sceglie solo se coincide con una delle teorie, o è comune a tutte; scartata, resta un’alternativa (`radici_come_alternative()`).
- **Il dubbio sulla parola, non sull’etimo.** Il tetto a 2 vale solo con un segnale di dubbio prima del primo etimo; {{unk}} dopo il primo etimo dubita dell’etimo. Etimi smentiti («erroneously», «not from»), etimologie di un’altra parola o di un esempio, analisi («equivalent to», «by surface analysis») non sono ipotesi concorrenti.
- **Influssi.** «influenced by X» non è un etimo (*Triell*, *faschism*); «from Y or (at least) influenced by X» è un etimo a certezza al massimo 2 (be:чакаляда < pl:czekolada); il «, from …» dopo un influsso è l’etimo dell’influsso (frk:\*kopp < \*kuppaz, non la:cuppa < \*kuppaz). «attested as», «passed into», «while» fermano la catena.
- **Composti e affissi.** Il composto di un etimo lontano non è la composizione della parola (*camion* non è χθών + ἑλκέω); un suffisso ricostruito in catena non è l’etimo di una parola intera (fro:*paisan* non viene da frk:\*-ing), tranne che sulle pagine di affissi, riconosciute anche senza trattino (maqaf, tatweel, parte del discorso: fa:ویه, he:־ה), o quando il testo propone la forma legata come origine (la:*dius*² < itc-pro:\*-diwo- < \*dyḗws). «From the root of X, with the suffix *-Y» è X + *-Y (θάνατος < θνῄσκω).
- **Forme «via».** «from A via B» scrive B < A con certezza al massimo 2; una forma «via» che discende dall’etimo non fa da fase antica (cu:-ъкъ < \*-ъkъ, non il contrario); verso una lingua antenata è un’eredità.
- **Forme intermedie e radici.** A pari voti decide la forma più vicina, non l’alfabeto, e l’accolta scende a certezza 2 con l’altra come alternativa; un tema con la forma di una radice candidata vince sulla radice. Il figlio immediato con un solo etimo vota per la cima; la radice scritta subito dopo la cima decide un pareggio; una cima dichiarata come radice la prende solo se ne è l’erede (iir-pro:\*dʰanH- < \*dʰenh₂-; mai \*ob- < \*delh₁-). Le co-forme ricostruite prendono la radice solo se sono la stessa forma in un’altra notazione (\*bʰudʰros e \*bʰudʰrós), mai un’altra laringale o una (s) facoltativa (`scheletro_notazione()`: \*h₂eǵ- e \*h₃eǵ- restano teorie diverse), mai una radice.
- **L’origine ignota resta ignota** (26 dicembre 2026). Se la pagina di una cima comincia con «Unknown», «Origin unknown», «The root is unknown» e non propone niente, la radice che dichiarano altre parole non le va in cima: la decide solo quella pagina, o una pagina che la scrive subito dopo la cima (*kyle*: «from Proto-Celtic \*koilos, from Proto-Indo-European \*skey-»). I voti delle altre sono quasi sempre di composti e di seconde ipotesi: \*poplos, con 643 parole, stava sotto \*kh₂eyd- «tagliare» per *populicide*; \*dn̥ǵʰwéh₂s «lingua», con 846, sarebbe finita sotto \*ǵʰewH- «chiamare» per l’altra ipotesi di \*ȷ́iȷ́ʰwáH, appena *tong* è passato alle tenaglie e non votava più contro. Delle 10 cime che cambiano, 6 stavano sotto una radice sbagliata (1.900 parole) e 4 sotto una plausibile (25 parole). Il registro del parser le elenca («radice negata da un’origine ignota»). Resta da correggere il celtico \*to- «verso» (109 parole) sotto \*med- «misurare»: la pagina di *tomus* scrive «from Proto-Celtic \*to- + \*messus, from Proto-Indo-European \*med-», e quel «from» è l’etimo del secondo elemento. Tra le 65 cime decise solo da un testo con un «+» in mezzo, lette tutte, gli errori così sono due (l’altro è \*trāns, 3 parole).
- **Interfaccia.** Le forme ricostruite in fila della stessa protolingua stanno in un gradino con la loro funzione; una catena di certezza 1 con alternative dice «origine incerta» e le elenca.

Misure (giro del 22 dicembre 2026, pacchetto 95499c6): radici giuste in tutto 80,4% (78,5% prima delle regole), verso un’altra radice 6,8%. Delle 398 parole che il pacchetto del 21 dicembre toglieva dall’etimologia accolta, il giudizio ne dava 200 giuste (un solo influsso, una teoria scelta tra due alla pari), 188 sbagliate e 16 incerte; dopo le correzioni le perdite rispetto al pacchetto precedente sono 30, quasi tutte archi rovesciati (persiano classico < panjabi antico). Resta da decidere se una radice semitica prenda l’etimo protosemitico del nome (ق ف و < \*ḳapy- sì, ب ر ق < \*baraḳ- no, nei giudizi).

## Le parole ricostruite in due voci (24 dicembre 2026)

Molte parole ricostruite stavano in due voci: il nodo generico, senza glossa, e la stessa parola con un identificativo di Wiktionary. \*kʷetwóres aveva sotto il sanscrito, l’avestico, il persiano, il cornico, il bretone, il prussiano e il tocario; \*kʷetwóres@four il greco, il germanico e l’armeno. Nel pacchetto del 22 dicembre le coppie così erano 301.

**La causa.** `unisci_identificativi()` univa le due voci solo se la pagina era «letta». La pagina di \*kʷetwóres c’è, e si dà l’identificativo *four*, ma non ha un etimo che il filtro sappia leggere: `filtra.py` scrive in `lemmi.jsonl` solo le voci con un etimo, quindi per il parser quella pagina non esisteva. Ora il filtro scrive in `glosse.tsv`, per ogni pagina ricostruita, gli identificativi che la pagina si dà: colonna 10 quelli di `{{ety}}` e `{{etymon}}`, che nominano l’etimologia, colonna 11 quelli di `{{etymid}}` e dei sensi.

**La regola** (`voce_dell_identificativo()`), nell’ordine:

- una radice omografa resta distinta, sempre (\*(s)ker-@cut e @turn): la regola riguarda solo i lemmi senza trattino finale;
- se la pagina dà quell’identificativo a un’altra delle sue etimologie, è un’altra parola: va alla voce di quell’etimologia, se il dizionario ce l’ha (\*lěpъ@beautiful è \*lěpъ:2, l’aggettivo, non la «colla»), altrimenti resta una voce a sé con la glossa e gli etimi della sua sezione (\*bukъ@beech, il faggio, e \*bukъ «eco»);
- se la parola è citata con più identificativi, le voci restano distinte;
- se la pagina non c’è, è la stessa parola, purché gli etimi delle due voci non siano in conflitto (`etimi_in_conflitto()`);
- se la prima etimologia della pagina si dà quell’identificativo, è la stessa parola (\*kʷetwóres@four); se però se ne dà più d’uno, resta distinta (\*-janą@causative e @denominative);
- se la pagina ha una sola etimologia, è la stessa parola; se ne ha più d’una e nessuna si dà quell’identificativo, resta distinta.

La glossa della voce unita è quella a cui sono legate le definizioni di Claude, se c’è, poi quella della pagina (`glossa_della_voce_unita()`; `--definizioni` in `importa.sh`). Il parser scrive ogni decisione, con la sua regola, in `identificativi.tsv`; `rimappa_registri.py` porta sulla voce rimasta le righe di `definizioni`, `glosse_tradotte`, `campi_radici` e `aree_radici`.

**La misura.** Le 301 coppie sono state lette tutte, una per una, con la glossa della pagina, le glosse delle citazioni e gli etimi (`esempio/identificativi_letti.tsv`): 227 sono la stessa parola, 72 sono omografi veri, che unire sarebbe stato un errore (uno su quattro), 2 sono dubbie (\*faldiz@fold, \*-eh₂@collective nouns: senza pagina, e il senso delle parole sotto non basta a dirlo). La regola unisce le 227 e le 2 dubbie e tiene distinti i 72 omografi. Non è una prova indipendente, perché la regola è scritta su queste coppie: la prova vera sono le coppie che i dump portano dopo, e il workflow Dati le elenca come «da leggere» (`controlla_identificativi.py`, annotazione «Identificativi»). Riguardando le 2.261 unioni che il parser faceva già, 51 erano sbagliate: \*hwat «che cosa» con \*hwat «svelto», \*vьsь «tutto» con «villaggio». Ora sono distinte.

Restano come prima le 31 parole con il nodo generico e più di un identificativo (\*armaz@arm «braccio» e @poor «povero»): lì le citazioni generiche non dicono di quale parlano.

## La ś del protoslavo (24 dicembre 2026)

Nella notazione protoslava di Wiktionary «ś» è una consonante: \*vьśь «all, the whole of» (da \*wišas) e \*vьsь «hamlet, village» (da \*weyḱ-) sono due pagine. `nome_pagina()` toglieva l’acuto dovunque, e il pronome finiva nella voce del villaggio, con il russo весь «tutto», l’antico slavo orientale e lo slavo ecclesiastico вьсь e tutti i loro derivati. È lo stesso errore di *ć*, *ќ* e *ѓ*, corretto allo stesso modo: in protoslavo gli accenti si tolgono solo sopra una vocale o una sonante (`SEGNI_SU_VOCALE`), guardando la lettera e non il segno che la precede (\*šȅstь → \*šestь, \*vь̀sь → \*vьsь).

**Le citazioni scritte con la s.** Delle 5.233 pagine protoslave 11 hanno ś, ma chi le cita scrive anche \*sědъ, \*sěpati. `con_la_consonante()` decide quando la parola si cita:

- se c’è solo la pagina con ś, la citazione è sua (\*sědъ → \*śědъ, \*sěpati → \*śěpati);
- se ci sono tutte e due, vale com’è scritta, a meno che l’identificativo o la glossa della citazione non siano della sola pagina con ś (\*vьsь@all; «\*vьsь (“all”)» nella pagina bielorussa усялякі);
- se nessuna delle due ha una pagina e la parola è citata nei due modi (\*vьsьde e \*vьśьde), è una voce sola, con la ś (`unisci_identificativi()`).

Le chiavi scritte con la s stanno in `identificativi.tsv` con la regola `scritta_con_la_s`: `rimappa_registri.py` ne porta le righe sulla chiave nuova come per gli identificativi. Le voci già nel database cambiano lemma con `db/aggiornamenti/2026-12-24-acuto-protoslavo.sql`, prima dell’import, e restano la stessa riga, con il loro indirizzo.

**`{{etymid}}` nelle parole attestate.** Il russo весь² «villaggio» cita l’antico slavo orientale вьсь con `id=village`, ma le due etimologie di вьсь si danno l’identificativo con `{{etymid|orv|village}}`, che il filtro leggeva solo nelle pagine ricostruite: весь² restava sotto вьсь «tutto». Ora vale per tutte le pagine, dopo `{{etymon|…|id=}}`, ed è la pagina a dire quale omografo è suo: `precisa_omografi_parole()` passa all’omografo giusto 357 archi in più, letti tutti (*weep* «piangere» veniva dal medio inglese *wepen* «arma», il francese *monde* da *mundus* «pulito»); uno solo è sbagliato (*leese*², la cui pagina cita un senso che non è il suo), e lo era anche prima. Restano fuori 12 archi, com’erano: in otto l’omografo citato non ha un’etimologia sua, e il filtro non ne scrive l’identificativo (χρῆσις cita χράω² «dichiarare», *sendero* la:*semitarius*²); in due la pagina si dà due identificativi (fro:*gendre*² è «type» e «gender»); gli altri due citano con `{{surf}}` e `{{root}}`.

**La prova dell’import** (26 dicembre 2026) passa tutti i cancelli, in locale e su Neon: definizioni cadute 0, redazione intatta. Il cancello guarda però solo le voci che restano: su Neon le definizioni scendono da 5.583 a 5.530, perché 55 se ne vanno con voci uscite dal pacchetto (`togli_voci_uscite()`: \*ḱḗr ~ \*ḱr̥d-, \*gew-γυῖον, \*μαστιγϳ-…), e il numero è lo stesso nella prova della sola PR 52. Le voci con una definizione che il pacchetto non ha sono 64, le stesse con e senza la ś; tra le definizioni valide se ne aggiunge una (*ligo* «hoe, mattock») e non ne manca nessuna.

## La quantità delle vocali protoslave (25 dicembre 2026)

Chi cita una parola protoslava ne scrive spesso la quantità e il tono (\*dāvàti, \*mǭkà), ma nessuna delle 5.233 pagine li ha nel titolo (\*davati, \*mǫka). `nome_pagina()` toglieva gli accenti e lasciava il macron, il doppio acuto e la breve: 112 voci erano scritte con il segno, e 94 di loro stavano accanto alla stessa parola senza (\*dāvati e \*davati). Ora in protoslavo si tolgono anche macron e doppio acuto (`QUANTITA_PROTOSLAVA`), come gli accenti solo sopra una vocale: la ś resta. La breve non è una quantità: chi scrive \*licemĕrъ, \*netrĕbьnъ, \*nevĕsta, \*namĕtъ intende ě, e la parola va a \*liceměrъ (`BREVE_PER_PIPA`), non a \*licemerъ.

**Gli omografi.** Le 112 voci sono state lette tutte, con la glossa della pagina, le citazioni e le parole sotto (`esempio/quantita_lette.tsv`): 90 sono la stessa parola della voce senza il segno, 18 non avevano un doppione, 3 sono un’altra parola e 1 è dubbia (\*rūti: non ha una pagina). Le 3 non si uniscono:

- se la pagina ha più etimologie, vale quella che nella testata ha la stessa quantità della citazione (`con_la_quantita()`), a meno che la citazione non dica un numero o un identificativo: \*mǭka «farina» è la seconda di \*mǫka («\*mǭkà»), la prima è «tormento» (\*mǫ̀ka); \*pāxati «arare» è la seconda di \*paxati, la prima è «spazzare». Un nodo dell’albero dei discendenti con la quantità sceglie allo stesso modo;
- un affisso con la quantità che non ha una pagina resta com’è scritto: \*-ǭ è lo strumentale femminile (polacco antico *-ą*), \*-ǫ la prima persona dei verbi.

Le chiavi scritte con il segno stanno in `identificativi.tsv` con la regola `scritta_con_la_quantita`, e `rimappa_registri.py` ne porta le righe sulla chiave nuova, come per la ś. Le voci già nel database che non avevano il doppione, e i due omografi, cambiano lemma con `db/aggiornamenti/2026-12-25-quantita-protoslavo.sql`, prima dell’import, e restano la stessa riga con il loro indirizzo; delle coppie resta la voce senza il segno, che prende l’indirizzo senza numero se lo teneva l’altra (\*vīno → `sla-pro/vino`).

**L’ipotesi segue la voce.** Nella prova dell’import \*polziti e \*astrǫbъ, rinominate così, restavano senza etimologia, e con loro cinque parole con la ś (\*śěrъ, \*vьśegъda…): l’ipotesi teneva la chiave vecchia, la nuova non entrava perché una voce ne ha una sola per etichetta, e poi la pulizia toglieva la vecchia. Succedeva anche alle proposte che cambiano numero da un pacchetto all’altro (`#wikt-radice` → `#wikt-radice-alt1`: 114 alternative e altre due etimologie). Ora `importa_wiktionary()` dà alla riga importata la chiave nuova e poi il contenuto nuovo; tra due ipotesi del pacchetto per lo stesso posto entra l’accolta (l’arabo قلب prendeva l’alternativa), poi quella della voce stessa.

**La misura** (giro Dati del 26 dicembre, contro il pacchetto della ś con le altre regole uguali). Le voci passano da 1.625.317 a 1.625.226: 91 in meno, tutte protoslave, come atteso (le 90 coppie e la dubbia); altre 20 cambiano solo chiave, e \*-ǭ resta. Sotto le voci con il segno stavano 1.816 parole. A 256 voci cambia solo la chiave dell’etimo, a due solo la propria (\*astrǫbъ e \*polziti); 18 cambiano in un altro modo, lette tutte:

- per sette voci si legge ora la pagina, che prima non si trovava, con la sua etimologia: \*pokazati = \*po- + \*kazati, \*viňaga «uva» = \*vino + \*aga, \*mǫka «farina» < \*mh₂ǵyéti, che a sua volta prende la sua radice, \*meh₂ǵ- «impastare»;
- la dubbia, \*ruti, prende l’etimo di \*rūti, \*(H)rewH-, la radice di *рыть* «scavare»; prima era legata a \*řuti «ruggire» come variante;
- cinque parole antiche citavano la stessa parola in due grafie e avevano un’alternativa uguale all’accolta (*давити* < \*dāviti o \*daviti): l’alternativa sparisce, e in quattro la certezza torna da 2 a 3;
- tre parole senza etimologia la ricevono dall’albero dei discendenti (lo slovacco *páchať*, il polacco antico *krobia*, lo slovacco antico *múka*);
- una forma indoeuropea (\*pleh₂-no-s) passa dalla radice precisa al nodo generico, ma non per questa regola: `co_forme_sulla_radice()` legge le dichiarazioni in un ordine che cambia da un giro all’altro (nel giro di prima succedeva il contrario, e anche a \*ml̥wHeh₂).

Risalendo le catene, 1.006 parole raggiungono una radice indoeuropea che prima non avevano, perché si fermavano al doppione (161 sotto \*vę̄zati, 156 sotto \*kāzati, 123 sotto \*dāvati), e 455 ne raggiungono un’altra: 336 salgono da \*mh₂ǵyéti alla sua radice, 16 parole del vello (*руно*) lasciano «ruggire», le altre seguono la pagina al posto della citazione. Dieci perdono quella giusta: *пояс* «cintura» e i suoi derivati salgono ora per \*pojasъ = \*po- + \*jasъ, come dice la pagina, e \*jasъ, che una pagina non ce l’ha, resta senza etimo (quella di \*pojasъ glielo dà, annidato nel modello, e il parser non lo legge). Le radici dichiarate e raggiunte restano l’80,5%.

**La prova dell’import** del pacchetto finale (26 dicembre 2026) passa tutti i cancelli, in locale e su Neon: definizioni cadute 0, redazione intatta; in locale nessuna voce resta senza l’etimologia accolta che il pacchetto le dà. Con le voci uscite dal pacchetto se ne vanno ancora 55 definizioni, ma 28 parole che il dizionario ha sotto un’altra chiave («X ~ Y», \*homei senza l’identificativo), lette una per una, tengono la loro sulla voce di oggi: su Neon le definizioni passano da 5.583 a 5.562, senza sarebbero 5.534. Nel registro ne restano 32 senza la loro voce: 23 di parole che non ci sono più (\*buk-, \*gew-γυῖον), 8 di parole che ne hanno già una (\*men- «think») e \*loukēō «splendere», che non è \*loukeō «illuminare».

## Le aree rimaste sotto la chiave di prima (28 dicembre 2026)

Nell’indice delle radici \*ryba, \*podoba e \*olovo non avevano più un’area. L’area c’era, ma sotto la chiave che la voce aveva quando Claude l’ha proposta (\*rỳba, \*podòba), e `importa_aree()` abbina la chiave esatta. Quando il parser ha cominciato a togliere gli accenti dal titolo delle parole protoslave (`SEGNI_SU_VOCALE`) e a scrivere il semitico con ʔ e ʕ (`NOTAZIONE_SEMITICA`), le righe scritte prima sono rimaste indietro: `rimappa_registri.py` portava solo le chiavi elencate in `identificativi.tsv`, dove quelle con l’accento non sono mai state.

Delle 9.494 righe di `aree_radici` 381 non avevano più la loro voce, e 193 la ritrovano se si scrive il lemma come lo scrive oggi `nome_pagina()`: 15 su voci che hanno già una riga, 178 su 177 voci senza (173 protoslave e 4 semitiche), di cui 21 capostipiti dell’indice, con famiglie di 759 parole in tutto. Negli altri tre registri nessuna riga è rimasta indietro così.

**La regola.** Una riga orfana, la cui chiave non è una voce e non sta in `identificativi.tsv`, prova la chiave di oggi (`chiave_di_oggi()`: il lemma di `nome_pagina()`, lo stesso numero, lo stesso identificativo). Passa alla voce solo se quella voce c’è, non ha già una riga sua ed è chiaro che è lei (`voce_di_oggi()`):

- con un identificativo, è la voce che ha lo stesso (\*pàsti@to fall → \*pasti@to fall); se non c’è più, la riga resta dov’è (\*gъbnǫ̀ti@bend);
- senza, è la voce sola di quella parola. Se la parola ha più voci, o se la chiave ha un numero d’omografo, che da un pacchetto all’altro può scorrere, lo dice la glossa da cui la riga è nata: deve avere una linea di senso con una voce sola (\*vȏrgъ «enemy, foe» → \*vorgъ «foe, enemy», non \*vorgъ@ravine). Mai una voce con un identificativo che la riga non ha: \*ʿayn- «eye» è il nodo generico \*ʕayn-, non \*ʕayn-@eye;
- due righe orfane della stessa voce che non dicono la stessa cosa restano dove sono.

Vale per i quattro registri, a ogni giro Dati: se domani `nome_pagina()` toglie un altro segno, le righe seguono la voce da sole. Il registro del giro (annotazione «Registri») conta le righe portate ed elenca i campi e le aree portati, da rileggere con la glossa di oggi, e le righe «da leggere», che non si sa a chi dare.

**La misura.** Sui registri di `main` la voce giusta si conosce per le chiavi con la quantità, che il giro del 26 dicembre ha portato con l’elenco del parser. La regola da sola, senza quell’elenco, ne porta 99 righe, tutte sulla stessa voce, anche tra omografe: le tre della farina vanno a \*mǫka:2, non al tormento. Una definizione (\*kroma «slice», oggi «edge, boundary») era nata da un’altra glossa, e la segnala come «da riscrivere».

**La lettura.** La regola porta 174 righe; le altre quattro si sono portate a mano. \*bolěti e \*tьma hanno un omografo (\*bolěti@suffer, \*tьma@myriad) e la loro riga non aveva una glossa; \*morčьnъ «dark» ne aveva due, «sentimenti» (\*mòrčьnъ) e «luce» (\*mȍrčьnъ), e vale la seconda. Poi si sono lette tutte le 177 voci, con la glossa di oggi, i sensi, l’etimo e le parole sotto. 28 aree non andavano:

- sentimenti: \*mьrzěti «to loathe, to abhor» e \*groza «terror» (erano elementi), \*gaditi «to creep out, to disgust» e \*xoliti «to take care of» (corpo);
- qualità: \*bolgъ «good» e \*naglъ «very quick, sudden» (sentimenti), \*pravъ «right, straight» e \*praviti «to straighten» (società), \*gladiti «to make smooth or even» (casa), \*glazъ «ball» (corpo), \*krǫtъ «winding, steep» (movimento);
- natura: \*agoda «berry», \*kory «root» e \*xujь «stiff part of a plant» (corpo), \*loviti «to hunt» (azione; \*lovъ era già lì), \*porzъ «young domestic animal» (misura), \*stьblo «stem, stalk, trunk» (casa);
- azione: \*grabiti «to grab» (società), \*krojiti «to cut» (casa), \*pьrati «to beat» (elementi), \*sęgati «to reach for» (misura);
- casa: \*kolo «wheel» (qualità; \*kʷékʷlos era già lì), \*prǫtъ «rod, bar» (azione); movimento: \*majati «to wave, to sway» (parola), \*viti «to bend, to twist» (casa); corpo: \*pęta «heel» (luce); misura: \*pustъ «empty» (elementi); mente: \*čutъkъ «attentive» (sentimenti).

Venticinque delle 28 erano tra le 153 righe nate senza glossa su voci che oggi ne hanno una: la voce con l’accento era un nodo che le pagine citavano senza dirne il significato, e l’area veniva dai soli discendenti. Una su sei era sbagliata. Accanto alle 177 righe ora c’è la glossa con cui sono state lette. Solo \*žalь non segue la sua: è «burial monument», il primo senso della pagina, ma le 83 parole sotto vengono dal secondo, «regret, sorrow, pity, grief», e resta tra i sentimenti.

**Che cosa resta.** Le 15 righe su voci che hanno già la loro, che l’import non legge, e 188 orfane che non tornano a una voce: di 149 la parola non c’è più, di 39 c’è, ma con un altro identificativo o senza (\*gъbnǫ̀ti@bend, oggi \*gъbnǫti; \*burźus, oggi \*burźus@fast), e per 35 di loro la voce di oggi non ha un’area. Altre 403 righe sono nate senza glossa su voci che oggi ne hanno una (136 indoeuropee, 82 protoslave): con la stessa misura una sessantina avrebbe l’area sbagliata. E l’indice è ancora senza area per due terzi, ma perché nessuno gliel’ha mai proposta: 14.673 capostipiti ricostruiti su 22.083, 2.566 dei 6.889 con almeno dieci parole (\*polti, \*kъňiga). Le aree sono dell’8 novembre, quando le radici dell’indice erano 9.906: per le altre serve un lotto «aree» di `definisci.py`.

**La prova dell’import** (28 dicembre 2026), in locale su una copia con il pacchetto di partenza: 177 aree nuove, nessuna tolta né cambiata, tutte e 177 quelle del registro; definizioni 5.312 prima e dopo, voci e indirizzi uguali, redazione intatta, tutti i cancelli passano. Nell’indice prendono un’area 17 capostipiti protoslavi e 4 semitici. Tre etimologie risultano cambiate (*clivellar*, *piloter*, θώρηξ), ma non per le aree: rifatto sopra sé stesso, l’import toglie l’arco del pacchetto che chiude un ciclo con un’etimologia dei dizionari (`archi_tolti_per_cicli`). Su Neon, su un ramo fatto dalla produzione: 344 aree nuove, nessuna tolta né cambiata. Il giro del 26 dicembre, dalla stessa produzione e senza questo lavoro, ne dava 167, e tra i due registri cambia solo quella riga. Nessuna definizione cade: il totale passa da 5.583 a 5.562 come nell’altro giro, perché quelle che mancano erano di voci che non ci sono più.

## Quattro errori alla fonte (24 dicembre 2026)

Trovati nello stesso controllo. Tre avevano una causa generale, corretta nel filtro o nel parser; il quarto è di Wiktionary.

**Il participio di una pagina che è anche un altro lemma** (*vinto* < *victus* «vitto»). *victus* è un nome, da *vīvō*, e il participio di *vincō*: `carica_chiusura()` scartava i participi delle pagine che sono anche lemmi, e chi citava il participio finiva sotto il nome. Ora, se nella stessa frase dopo la citazione il testo dice «participle of V» e V è proprio il verbo di cui Wiktionary dice che la pagina è il participio, vale quello (`verbo_del_participio()`):

- se la sezione del lemma scelto nomina già V tra i suoi etimi, non cambia niente;
- se un’altra sezione della pagina, che è un lemma, si dichiara quel participio, l’arco va a quella;
- altrimenti va al verbo, con il participio come forma citata, come *noctem* per *nox*: *vinto*, *invictus* < *vincō*; *letto*², il participio di *leggere*, < *legō*, non *lectus* «letto»; *infect* < *īnficiō*, non *infectus* «not done».

Nella stessa famiglia di errori, i lemmi latini la cui etimologia è scritta solo a parole, «Perfect passive participle of compleō», restavano senza etimologia: ora si leggono come «Past participle of» (`TESTO_DI`; *completus*, *calens*); non quelli che danno due verbi («participle of attendō or attineō», *attentus*).

**La prima ipotesi scritta con un collegamento** (κίδναμαι < \*ḱís «questo»). La pagina dice «Perhaps a variant of σκεδάννυμι … Or possibly from κιδνόν»: la prima parola è un collegamento semplice, che Kaikki non tiene tra i modelli ma nell’elenco dei collegamenti dell’etimologia, e restava solo la seconda ipotesi, accolta. `prima_ipotesi_collegata()` legge la parola che segue subito l’introduzione («From», «Perhaps a variant of»), se è nella lingua della voce e se subito dopo il testo passa a un’altra ipotesi. Delle 214 voci che avevano accolta solo un’ipotesi secondaria ne legge 37, tutte fedeli al testo a una lettura una per una (*colmare* < *colmo*, *clouer* < *clou*, *barriga* < *barrica*); le altre non hanno una prima ipotesi leggibile («Related to», un sostrato, un’altra lingua) e restano com’erano. In cinque delle 37 (*snide*, *iacă*, *pătrare*, *depărta*, *înșira*) la seconda ipotesi è scritta in un modo che il parser non riconosce («Another theory suggests Latin ecce»), e non resta nemmeno come alternativa.

**La glossa di un omografo** (*foedus* «filthy»). Le pagine romanze citano *foedus* «filthy» senza dire quale dei due, la citazione va al primo, il nome («treaty», da \*bʰeydʰ-), e la glossa pubblicata restava anche quando la pagina ne dava un’altra. `glossa_di_un_omografo()`: una glossa che non sta tra i sensi della voce ma tra quelli di un suo omografo non si tiene. Erano 89 su 62.689 voci con omografi, tutte da correggere (*limus* «obliquo» aveva «fango», *comedo* «mangiare» aveva «ghiottone»). Le citazioni restano dove sono: *feo* e *feio* «brutto» stanno ancora sotto *foedus* «trattato». La regola che le avrebbe spostate, «l’omografo che arriva alla radice dichiarata dalla voce», non si usa. Sul pacchetto del 22 dicembre sposterebbe 113 archi, letti tutti: 73 giusti (*lie*² < *lien* «dire una bugia», *feo* < *foedus* «brutto»), 32 sbagliati (*volleyball* < *ball* «ballo», lo yiddish עצם dall’ebraico עצם «chiudere gli occhi»), 8 dubbi. Dove l’arco va già a un omografo diverso dal primo gli dà ragione 117 volte su 134, l’87%: sotto la soglia di nove su dieci in tutti e due i modi.

**pirmais** «primo» sotto \*pró: qui è Wiktionary. La pagina lettone scrive `{{inh|lv|ine-pro|*pró|*pr̥mós}}`: la parola mostrata è \*pr̥mós, il collegamento va alla pagina \*pró, perché \*pr̥mós non ha una pagina. Il parser segue il collegamento e conserva \*pr̥mós come forma citata, come per le radici. Gli archi accolti che citano così una forma diversa su una parola indeclinabile sono 42, e solo una decina sono parole derivate come questa; gli altri sono varianti della stessa parola (\*h₁epi e \*h₁opi). Troppo pochi e troppo misti per una regola: li corregge la redazione.
