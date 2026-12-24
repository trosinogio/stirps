# Fase 3: oltre lo stato dell’arte (blocchi 3, 3b e 5 su WikiHan: insiemi, fascio, riclassificazione)

## In breve (23 dicembre 2026)

Il blocco 4 (`rapporti/fase4.md`) è venuto dopo: con un modello solo arriva al 59,82%, e trova la deviazione standard del
DPD-ΠM pubblicato (0,77), che qui sotto è ancora supposta.

La prova ufficiale di WikiHan, 1.033 serie; media ± deviazione standard (i nostri su 20 gruppi indipendenti, i
pubblicati su 20 allenamenti, il DPD-ΠM su 10):

| sistema | modelli (parametri) | ACC | TED |
|---|---|---|---|
| *pubblicato:* GRU a fascio + riflessi (Lu, Wang, Mortensen 2024), il riferimento fissato prima dei blocchi | 2 | 57,26% ± 0,83 | 0,703 |
| *pubblicato:* Transformer DPD-ΠM (Lu, Xie, Mortensen, ACL 2024), il più alto con gli stessi dati | 1 (2,7 milioni) | 57,63% (± non dato) | 0,697 |
| *pubblicato:* GRU a fascio + riflessi con dati aumentati (Lu, Wang, Mortensen 2024), il più alto trovato | 2 | 58,58% ± 0,70 | 0,682 |
| GRU a fascio + riflessi, rifatto da noi (blocco 5) | 2 (1,7 milioni) | 57,36% ± 0,79 | 0,699 |
| 5 Transformer + 5 GRU (blocco 3) | 10 (16,0 milioni) | 58,93% ± 0,59 | 0,678 |
| 1 Transformer + 1 GRU + riflessi (blocco 5) | 3 (3,8 milioni) | 59,03% ± 0,80 | 0,671 |
| **5 Transformer + 5 GRU + riflessi (blocco 5)** | 11 (16,6 milioni) | **60,55% ± 0,55** | **0,648** |

**Il 60,55% sta sopra tutti i numeri pubblicati che abbiamo trovato:**

- +3,29 punti sul 57,26%, il confronto fissato prima dei risultati (t di Welch 14,78, p = 4·10⁻¹⁶);
- +2,92 sul 57,63%, che non ha una deviazione standard pubblicata. Supponendola di 1,22 punti, la più alta tra i sistemi
  dello stesso banco, p = 2·10⁻⁵; la differenza smetterebbe di essere significativa solo sopra i 4 punti;
- +1,97 sul 58,58%, che usa anche dati di addestramento in più (t di Welch 9,90, p = 8·10⁻¹²).

Gli ultimi due confronti sono venuti dopo i risultati. Il riferimento dei blocchi era il migliore con gli stessi dati nel
repository di Lu, Wang, Mortensen, l’unica fonte che avevamo, non il numero più alto pubblicato: ce ne siamo accorti il 23
dicembre, leggendo le tabelle degli articoli (README, «I numeri da battere»).

**Dove non siamo primi: con pochi modelli.** Da soli i nostri modelli fanno il 54,4–54,9%, sotto il DPD-ΠM, che è un
modello solo; con 2 ridiamo il 57,26%. La coppia con i riflessi, 3 modelli, sta 1,40 punti sopra il 57,63% (p = 0,006, con
la stessa ipotesi sulla deviazione) e 0,45 sopra il 58,58%, una differenza non significativa (p = 0,07).

## Il blocco 3: insiemi e fascio

22 dicembre 2026. Codice `4ed19a6`; un pod RunPod con una RTX 4090 e 16 vCPU, 4 allenamenti insieme (la prova di
velocità: 37,8 l’ora al massimo; in pratica 30, perché anche gli insiemi prendono il loro turno sulla scheda). 200
allenamenti e 260 insiemi in 6 ore e 35 minuti, nessun fallimento, circa 6 dollari. Il pod non aveva credenziali: ha
consegnato i risultati in un archivio sul suo indirizzo HTTP, ritirato da fuori ogni mezz’ora e spinto sul ramo
`risultati-gpu` (`scripts/avvio_pod.sh`, `scripts/segui_pod.sh`), che alla fine l’ha messo in pausa.

### Il risultato

La regola fissata nel README prima dei risultati (tra tutti i sistemi, la media più alta dell’ACC di sviluppo sui 20
gruppi) sceglie l’insieme di 5 Transformer e 5 GRU con il fascio. Prova ufficiale di WikiHan (1.033 serie):

| sistema | ACC | TED |
|---|---|---|
| **5 Transformer + 5 GRU, fascio 5** (20 gruppi indipendenti) | **58,93% ± 0,59** | **0,678** |
| il riferimento: GRU a fascio riclassificato con la previsione dei riflessi (Lu, Wang, Mortensen 2024; 20 allenamenti) | 57,26% ± 0,83 | 0,703 |

+1,67 punti, t di Welch 7,33, p = 1,6·10⁻⁸; anche la TED scende. Il sistema scelto sullo sviluppo è anche il migliore
sulla prova.

**Il confronto non è alla pari nel numero di modelli:** il nostro sistema decodifica con 10 modelli, quello di Lu et
al. con 2 (un GRU che propone le candidate e un Transformer che le riordina). Con lo stesso numero di modelli, un
Transformer e un GRU, il blocco 3b (qui sotto) non supera il riferimento: 56,89% ± 1,05, una differenza non
significativa (p = 0,09). Il guadagno viene dal numero di modelli: il risultato vale con 10.

### Tutti i sistemi

Media ± deviazione standard sui gruppi (sui semi per i modelli da soli: 120 con la decodifica avida, blocchi 1 e 3;
100 con il fascio, blocco 3):

| sistema | fascio | gruppi | sviluppo ACC | prova ACC | prova TED |
|---|---|---|---|---|---|
| Transformer da solo | 1 | 120 | 56,72% ± 1,03 | 54,41% ± 1,06 | 0,753 |
| Transformer da solo | 5 | 100 | 56,69% ± 1,12 | 54,61% ± 1,10 | 0,749 |
| GRU da solo | 1 | 120 | 56,17% ± 1,17 | 54,70% ± 1,13 | 0,756 |
| GRU da solo | 5 | 100 | 55,87% ± 1,20 | 54,86% ± 1,14 | 0,750 |
| 5 Transformer | 1 | 20 | 58,77% ± 0,82 | 57,57% ± 0,77 | 0,702 |
| 5 Transformer | 5 | 20 | 58,96% ± 0,98 | 57,88% ± 0,80 | 0,694 |
| 5 GRU | 1 | 20 | 57,80% ± 0,99 | 57,67% ± 0,74 | 0,703 |
| 5 GRU | 5 | 20 | 57,84% ± 1,05 | 57,89% ± 0,67 | 0,696 |
| 5 Transformer + 5 GRU | 1 | 20 | 58,93% ± 0,73 | 58,65% ± 0,51 | 0,688 |
| **5 Transformer + 5 GRU** | **5** | **20** | **59,01% ± 0,60** | **58,93% ± 0,59** | **0,678** |

Che cosa dicono:

1. **Il GRU con il fascio ridà il numero pubblicato:** 54,86% ± 1,14 su 100 semi, contro il 54,88% ± 1,07 di Lu et
   al. con gli stessi iperparametri. Il fascio aggiunge 0,2 punti a un modello da solo e 0,2–0,3 a un insieme.
2. **Quello che conta è l’insieme:** 5 modelli danno 3 punti in più, 10 modelli di due architetture 4. Il blocco 3b
   (qui sotto) dice che conta più mescolare le due architetture che aggiungere modelli dello stesso tipo.
3. **Sullo sviluppo la scelta si decide di poco:** i 5 Transformer con il fascio stanno a 0,05 punti dal sistema
   scelto, e sulla prova darebbero il 57,88%. La regola fissata prima evita di scegliere guardando la prova.
4. **C’è margine per la riclassificazione.** Tra le 5 candidate del fascio del sistema scelto, la forma giusta è la
   prima nel 58,9% delle serie di prova, tra le prime 2 nel 74,7%, tra le prime 3 nell’80,5%, tra le 5 nell’85,6%
   (± 0,3–0,6 sui gruppi). Le candidate sono salvate (`candidate_test.tsv.gz`, con la log-probabilità). A Lu et al.
   la riclassificazione ha dato 2,4 punti sul GRU a fascio.
5. **Gli errori che restano:** nel 6,7% dei casi sbaglia solo il tono, nel 34,3% un altro segmento è sostituito, nel
   12,5% c’è un segmento in più o in meno, nel 46,5% di più. (Corretto il 23 dicembre: la prima versione contava i
   segmenti in più o in meno sotto «di più», che risultava il 59,0%.)

## Il blocco 3b: il confronto alla pari

Lo stesso 22 dicembre, codice `5fa18bf`, con le regole scritte nel README prima dei risultati. Dai pesi del blocco 3,
che stavano sul volume del pod in pausa, senza allenamenti nuovi: 120 insiemi in 14 minuti di GPU, nessun fallimento,
circa 25 centesimi (dopo quattro ore d’attesa che sulla macchina del pod si liberasse una GPU).

| sistema | fascio | gruppi | sviluppo ACC | prova ACC | prova TED |
|---|---|---|---|---|---|
| 1 Transformer + 1 GRU | 1 | 100 | 57,67% ± 1,04 | 56,68% ± 1,03 | 0,719 |
| **1 Transformer + 1 GRU** | **5** | **100** | **57,78% ± 1,06** | **56,89% ± 1,05** | **0,712** |
| 10 Transformer | 1 | 10 | 58,96% ± 0,77 | 58,22% ± 1,06 | 0,692 |
| 10 Transformer | 5 | 10 | 59,11% ± 1,09 | 58,30% ± 0,98 | 0,686 |
| 10 GRU | 1 | 10 | 58,43% ± 0,89 | 57,77% ± 0,61 | 0,703 |
| 10 GRU | 5 | 10 | 58,55% ± 1,09 | 57,99% ± 0,70 | 0,696 |
| 5 Transformer + 5 GRU (blocco 3) | 5 | 20 | 59,01% ± 0,60 | 58,93% ± 0,59 | 0,678 |

1. **A pari numero di modelli non superiamo il riferimento.** La regola sceglie sullo sviluppo la coppia a fascio
   (57,78% contro 57,67%): sulla prova 56,89% ± 1,05 su 100 coppie indipendenti (ogni modello sta in una coppia
   sola), contro il 57,26% ± 0,83 di Lu et al.: −0,37 punti, t di Welch −1,73, p = 0,09, e la TED un po’ più alta
   (0,712 contro 0,703). Unire un Transformer e un GRU dà 2 punti sopra un modello da solo; a Lu et al. la
   riclassificazione ne ha dati 2,4.
2. **Numero o diversità** (fascio 5, solo descrittivo: i gruppi usano gli stessi modelli, semi 20–119, e tra un
   sistema e l’altro non sono campioni indipendenti). A 10 modelli, i 5+5 (58,93%) stanno sopra i 10 Transformer
   (58,30%) e i 10 GRU (57,99%). Da 5 a 10 modelli dello stesso tipo si guadagnano 0,4 punti con il Transformer e 0,1
   con il GRU; da 5 dello stesso tipo a 5+5, un punto. Conta più mescolare le due architetture che raddoppiare la
   stessa.
3. **Perché le gare si fissano prima.** Senza le gare, la regola avrebbe preso i 10 Transformer a fascio, i primi
   sullo sviluppo (59,11% contro 59,01%), che sulla prova fanno il 58,30%: ancora sopra il 57,26%, ma 0,6 punti sotto
   il sistema scelto.

## Il blocco 5: la riclassificazione con la previsione dei riflessi

23 dicembre 2026, codice `d881e36`, con le regole scritte nel README prima dei risultati. 20 allenamenti del modello dei
riflessi (14 minuti l’uno, 4 insieme), 60 fasci di 10 e 60 riclassificazioni in un’ora e mezza di GPU, 1,43 dollari. Tre
allenamenti sono morti all’avvio per la cache di LingPy, scritta e letta da più processi insieme su un pod appena
acceso: la coda li ha rifatti da sola, e ora la cache si prepara prima (`012d633`).

**Il modello dei riflessi** ridà esatte il 67,79% ± 0,37 delle forme delle figlie sulla prova (20 semi); quello di Lu et
al. il 67,64%.

| base (fascio 10, 20 gruppi) | b | w | sviluppo ACC: senza → con | prova ACC: senza → con | prova TED: senza → con |
|---|---|---|---|---|---|
| GRU (Lu et al. rifatti) | 4 | 1,725 | 56,00% → 57,00% | 54,94% → 57,36% ± 0,79 | 0,747 → 0,699 |
| 1 Transformer + 1 GRU | 4 | 1,095 | 57,96% → 58,62% | 56,94% → 59,03% ± 0,80 | 0,710 → 0,671 |
| **5 Transformer + 5 GRU** | 3 | 0,765 | 59,01% → **59,78%** | 58,93% → **60,55% ± 0,55** | 0,678 → **0,648** |

Le tre domande fissate prima:

- **(a) Il cancello è passato.** Lu et al. rifatti danno il 57,36% ± 0,79, contro il 57,26% ± 0,83 pubblicato (la soglia
  era il 56,43%). Con i loro b e w, 7 e 1,26, al posto dei nostri, il 57,28%.
- **(b) La gara:** sullo sviluppo vince l’insieme di 5 + 5 con i riflessi. Sulla prova fa il 60,55% ± 0,55: +3,29 punti sul
  57,26%, t di Welch 14,78, p = 4·10⁻¹⁶. Il peggiore dei 20 gruppi fa il 59,54%.
- **(c) La riclassificazione aggiunge qualcosa all’insieme:** +1,62 punti sugli stessi 20 gruppi (t appaiato 9,12,
  p = 2·10⁻⁸); sul GRU da solo +2,42 (t appaiato 14,81, p = 7·10⁻¹²).

Che cosa dicono, fuori dalle domande (solo descrittivo):

1. **Un modello dei riflessi vale quanto otto ricostruttori in più.** La coppia con i riflessi, 3 modelli, fa il 59,03%; i
   10 modelli senza riflessi il 58,93% (differenza 0,10, p = 0,67).
2. **I due guadagni si sommano, ma non per intero:** +2,42 sul GRU, +2,09 sulla coppia, +1,62 sull’insieme. Più la base è
   buona, meno pesano i riflessi nella scelta fatta sullo sviluppo (w da 1,73 a 0,77).
3. **Resta molto margine.** Per l’insieme la forma giusta è tra le prime 3 candidate nell’80,5% delle serie di prova, e
   tra le prime 10 nel 90,2%: dei 21,6 punti tra la prima e le prime 3 la riclassificazione ne prende 1,6. In media, per
   gruppo, corregge 28 serie e ne rompe 11.
4. **Gli errori che restano** sono dello stesso tipo: solo il tono 6,8%, un altro segmento sostituito 34,7%, un segmento
   in più o in meno 13,1%, di più 45,5%.
5. **Il guadagno sulla prova è più grande che sullo sviluppo** (per l’insieme +1,62 contro +0,77), il contrario di quello
   che le regole temevano. Una spiegazione probabile, non dimostrata: i ricostruttori si scelgono all’epoca migliore
   sullo sviluppo, quindi lì partono gonfiati (il GRU 56,0% contro il 54,9% della prova), e la riclassificazione rompe
   una parte di quei colpi di fortuna (per l’insieme rompe l’1,5% delle serie di sviluppo e l’1,1% di quelle di prova).

**I controlli**, con uno script a parte che non usa il codice del progetto: le stesse previsioni e le stesse esattezze in
tutti i 60 gruppi. Con i riflessi rimescolati tra le candidate di ogni serie l’esattezza crolla (l’insieme dal 60,55% al
52,3%, il GRU dal 57,36% al 39,7%): il guadagno viene dai riflessi. Il fascio di 10 dà sempre la stessa prima candidata
di quello di 5 (0 differenze su 20.660 serie per sistema), ma in circa il 30% delle serie le prime 5 cambiano.

## Prossimi passi

- **Blocco 4, il DPD e il latino** (fatto il 23 dicembre 2026: `rapporti/fase4.md`). Il DPD (Lu, Xie, Mortensen,
  ACL 2024) è una rete sola che impara insieme la protoforma e, da quella, le figlie. Su WikiHan, con la coerenza tra due
  versioni disturbate dell’ingresso (ΠM), vale 3 punti più del Transformer da solo; sul latino dalle lingue romanze il GRU
  passa dal 51,92% al 56,20%, più di quanto dà la riclassificazione (53,95%). Prima su WikiHan, dove deve ridare il numero
  pubblicato; poi sul nostro latino, con gli iperparametri pubblicati per le lingue romanze, da solo e negli insiemi con i
  riflessi, che su WikiHan valgono quasi 6 punti sopra un modello da solo.
- **Dati aumentati:** il nostro modello dei riflessi può riempire le figlie mancanti dell’addestramento; con un’idea simile
  Lu, Wang, Mortensen passano dal 57,14% al 58,58%.
- **Una riclassificazione più fine, senza GPU:** la log-probabilità delle forme vere secondo il modello dei riflessi è già
  salvata per ogni candidata; un punteggio che la usa si prova sullo sviluppo, con regole nuove scritte prima.
