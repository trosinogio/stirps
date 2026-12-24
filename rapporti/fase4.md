# Fase 4: un modello solo su WikiHan, e il latino (blocco 4)

Dopo questo blocco un criterio nuovo per riordinare le candidate ha alzato tutti questi numeri: il modello solo al 61,10%, i 4
modelli al 61,51%, il latino al 40,57% (`rapporti/fase5.md`).

## In breve (24 dicembre 2026)

**WikiHan con pochi modelli.** Prova ufficiale, 1.033 serie; media ± deviazione standard (i nostri su 20 gruppi):

| sistema | modelli | ACC | TED |
|---|---|---|---|
| *pubblicato:* Transformer DPD-ΠM (Lu, Xie, Mortensen, ACL 2024), il più alto con gli stessi dati | 1 | 57,63% ± 0,77 | 0,697 |
| *pubblicato:* GRU a fascio + riflessi con dati aumentati (Lu, Wang, Mortensen 2024), il più alto trovato | 2 | 58,58% ± 0,70 | 0,682 |
| lo stesso DPD-ΠM rifatto da noi, decodifica avida | 1 | 58,75% ± 0,62 | 0,680 |
| **il nostro DPD con il fascio, riordinato dalla sua stessa rete dei riflessi** | 1 | **59,82% ± 0,72** | **0,661** |
| **1 Transformer + 1 GRU + 1 DPD + riflessi** | 4 | **60,26% ± 0,54** | **0,653** |
| 5 Transformer + 5 GRU + riflessi (blocco 5) | 11 | 60,55% ± 0,55 | 0,648 |

Il 59,82% sta sopra tutti i numeri pubblicati che abbiamo trovato, con una rete sola: +2,19 punti sul 57,63% e +1,24 sul
58,58% (t di Welch 5,52, p = 3·10⁻⁶). Prima, per superarli tutti e due in modo netto, servivano 11 modelli.

**Il latino dalle lingue romanze.** Il banco nostro, divisione per famiglia, 244 parole di prova: l’insieme di sette
modelli di tipo diverso, riordinato dai riflessi, fa il **38,20% ± 1,56** contro il 33,61% ± 1,78 del punto di partenza.
Sono +4,59 punti, e passano tutte e due le prove fissate prima. Il guadagno viene dall’insieme e dai riflessi: il DPD,
che sul banco romanzo pubblicato vale 4 punti, qui non aggiunge niente. Molti errori sono la forma regolare del latino
tardo (*cerculus* per *circulus*): contando anche quelle, il 52%.

## Il blocco

23 dicembre 2026, codice `6285140`, con le regole scritte nel README prima dei risultati. Un pod RunPod «community» con una
RTX 3090 e 8 vCPU, 8 allenamenti insieme: 105 allenamenti, 158 insiemi e 128 riclassificazioni in 12 ore, nessun
fallimento, 3,15 dollari (25 centesimi per due pod partiti male e scartati).

## WikiHan: un modello solo

Il DPD è una rete che impara insieme le due direzioni: dalle figlie alla protoforma (1,0 milioni di parametri) e dalla
protoforma a ogni figlia (altrettanti), con un ponte tra le due (0,7 milioni) che serve solo nell’allenamento. Con la
coerenza (ΠM) deve dare la stessa risposta su due versioni disturbate della stessa serie. La nostra proposta usa anche la
seconda metà della rete quando si ricostruisce: il fascio propone 10 protoforme, e la rete dei riflessi le riordina secondo
quante figlie ne ridà.

**Il cancello è passato:** con la decodifica avida, come la loro, il 58,75% ± 0,62 su 20 semi; la soglia era il 56,41%.

| sistema | gruppi | sviluppo ACC | prova ACC | prova TED |
|---|---|---|---|---|
| DPD-ΠM, avido | 20 | 59,53% | 58,75% ± 0,62 | 0,680 |
| fascio di 10 | 20 | 59,56% | 58,74% ± 0,68 | 0,679 |
| **fascio di 10 + i suoi riflessi** (b = 3, w = 0,975) | 20 | 59,93% (59,79% a metà incrociate) | **59,82% ± 0,72** | **0,661** |
| 5 DPD, fascio di 10 (descrittivo) | 4 | 60,25% | 60,04% ± 0,25 | 0,658 |
| 5 DPD + i riflessi di uno (descrittivo) | 4 | 60,88% | 60,41% ± 0,60 | 0,653 |

- **Contro il 57,63%** (un modello, gli stessi dati): +2,19 punti, t di Welch 5,24, p = 2·10⁻⁴ con la deviazione standard
  prudente fissata nelle regole (1,22). Quella vera è 0,77: non sta nell’articolo, ma il loro repository ha i risultati dei
  10 allenamenti (dal 56,82% al 59,34%). Con quella, p = 8·10⁻⁷.
- **Contro il 58,58% ± 0,70** (due modelli, dati aumentati): +1,24 punti, t di Welch 5,52, p = 3·10⁻⁶.
- **La riclassificazione** aggiunge 1,08 punti sugli stessi 20 modelli (t appaiato 9,79, p = 7·10⁻⁹). In media corregge 26
  serie e ne rompe 15; la forma giusta è tra le 10 candidate nel 90,5% delle serie.

**Perché il nostro DPD fa meglio del loro non lo sappiamo** (+1,12 punti già con la decodifica avida, p = 0,001 con la
loro deviazione vera). I dati sono identici, serie per serie, gli iperparametri sono i loro, e l’epoca si sceglie allo
stesso modo. Un sospetto c’era: nella loro valutazione il decodificatore del Transformer guarda anche i posti vuoti dei
lotti, che in allenamento sono mascherati. Lo abbiamo misurato sui nostri 20 modelli, leggendoli come fanno loro
(`analisi/senza_maschera.py`): la prova scende di 0,1 punti (58,61%, p = 0,17), lo sviluppo di 0,6. Non spiega la
differenza, anche se può aver spostato la scelta dell’epoca, che da loro si fa con la stessa lettura. Restano due
differenze che non abbiamo provato: da noi ogni figlia comincia con il segno della sua lingua, da loro la lingua sta
solo nell’embedding; e la loro prima epoca ha passo zero.

## WikiHan: il DPD dentro l’insieme

| sistema (fascio 10, con i riflessi) | modelli | gruppi | sviluppo ACC | prova ACC | prova TED |
|---|---|---|---|---|---|
| 1 Transformer + 1 GRU (blocco 5) | 3 | 20 | 58,62% | 59,03% ± 0,80 | 0,671 |
| **gli stessi più un DPD** | 4 | 20 | 59,95% | **60,26% ± 0,54** | **0,653** |
| 5 Transformer + 5 GRU (blocco 5) | 11 | 20 | 59,78% | 60,55% ± 0,55 | 0,648 |
| gli stessi più cinque DPD (descrittivo) | 16 | 4 | 60,88% | 60,67% ± 0,41 | 0,644 |

- **Un DPD in più aggiunge 1,23 punti** sugli stessi 20 gruppi (t appaiato 6,77, p = 2·10⁻⁶): era la domanda fissata.
- **Quattro modelli valgono quasi quanto undici:** 60,26% contro 60,55%, una differenza non significativa (p = 0,10), con
  6,4 milioni di parametri contro 16,6 (descrittivo).
- **Aggiungerne ancora rende poco:** cinque DPD in più nell’insieme da 11 danno 0,36 punti sugli stessi 4 gruppi, una
  differenza che può essere un caso (p = 0,31).

## Il latino

Ogni serie ha le parole romene, francesi, italiane, spagnole e portoghesi nella loro grafia; la protoforma è il lemma latino
di Wiktionary. 1.830 serie di addestramento, 234 di sviluppo e 244 di prova, senza parenti tra una parte e l’altra. Nessuna
ricerca di iperparametri: quelli pubblicati per le lingue romanze, con le epoche allungate perché il banco è più piccolo.

### La gara

Diciannove sistemi, 10 gruppi ciascuno, fascio di 10. Lo sviluppo dei riclassificati è quello a metà incrociate:

| sistema | modelli: senza → con riflessi | sviluppo ACC: senza → con | prova ACC: senza → con | prova TED: senza → con |
|---|---|---|---|---|
| GRU (`lat_gru_lu`) | 1 | 30,68% | 34,06% ± 2,05 | 1,347 |
| GRU con la coerenza (`lat_gru_pi`) | 1 | 28,93% | 30,33% ± 2,63 | 1,467 |
| Transformer con la coerenza (`lat_trans_pi`) | 1 | 30,21% | 27,17% ± 1,86 | 1,484 |
| GRU DPD, con i suoi riflessi | 1 → 1 | 30,21% → 30,09% | 31,93% → 32,30% ± 2,13 | 1,362 → 1,341 |
| GRU DPD con la coerenza, con i suoi riflessi | 1 → 1 | 29,36% → 30,09% | 30,78% → 32,34% ± 2,37 | 1,450 → 1,394 |
| Transformer DPD, con i suoi riflessi | 1 → 1 | 31,97% → 32,35% | 28,44% → 30,66% ± 2,18 | 1,454 → 1,390 |
| Transformer DPD con la coerenza, con i suoi riflessi | 1 → 1 | 31,07% → 32,48% | 30,66% → 34,55% ± 1,56 | 1,347 → 1,274 |
| i tre modelli senza DPD | 3 → 4 | 35,21% → 36,07% | 35,53% → 38,07% ± 2,03 | 1,235 → 1,192 |
| gli stessi tre con il DPD | 3 → 4 | 34,53% → 35,34% | 34,75% → 37,05% ± 1,47 | 1,224 → 1,196 |
| i quattro GRU | 4 → 5 | 33,42% → 34,36% | 35,86% → 38,03% ± 1,34 | 1,220 → 1,204 |
| **tutti e sette** | 7 → **8** | 36,71% → **37,26%** | 36,76% → **38,20% ± 1,56** | 1,165 → **1,156** |

- **La scelta sullo sviluppo:** tutti e sette con i riflessi, il 37,26%; il secondo è lo stesso insieme senza (36,71%).
- **Contro il punto di partenza** (`gru_lu`, 33,61% ± 1,78 su 10 semi, TED 1,345): **+4,59 punti**. Tra gli allenamenti, t di
  Welch 6,14, p = 9·10⁻⁶; riestraendo le famiglie di parole, l’intervallo al 95% va da +1,4 a +7,8 (p = 0,007). Passa tutte
  e due le prove: il miglioramento conta.
- **Il DPD non aggiunge niente all’insieme:** i tre modelli con il DPD contro gli stessi tre senza, −0,78 punti (t appaiato
  −0,84, p = 0,42).
- **I riflessi sì:** sull’insieme di sette +1,43 punti (t appaiato 3,66, p = 0,005).

### Che cosa dicono (descrittivo)

1. **Nessun tipo nuovo, da solo, batte il punto di partenza.** Il GRU con gli iperparametri pubblicati per le lingue romanze
   fa lo stesso (33,73% contro 33,61%, decodifica avida), gli altri meno. Il guadagno si fa mettendoli insieme. Bastano i tre
   senza DPD con i riflessi, quattro modelli, per arrivare al 38,07%.
2. **Il DPD fa cose diverse secondo la base** (decodifica avida): toglie 2,5 punti al GRU (33,73% → 31,19%, p = 0,006) e ne
   dà 3,2 al Transformer con la coerenza (26,80% → 30,04%, p = 3·10⁻⁵). Sul banco romanzo pubblicato porta il GRU dal
   51,92% al 56,20%. Il perché non è dimostrato. Il nostro banco ha meno di un terzo delle serie, nella grafia e non nei
   fonemi, e il nostro modello dei riflessi ridà solo il 32% delle forme delle figlie contro il 68% di WikiHan: il segnale
   che il ponte passa alla ricostruzione è più debole.
3. **La coerenza peggiora il GRU** di 6 punti sulla prova e 2,7 sullo sviluppo (33,73% → 27,70%). Pensavamo che la colpa
   fosse delle serie corte, a cui la coerenza a volte toglie una figlia: i numeri dicono il contrario, con 2 figlie perde 2,8
   punti e con 4 o 5 ne perde 9,4. La causa non si sa.
4. **Il banco è piccolo, e si vede:** l’intervallo sulle famiglie è largo sei punti, e sviluppo e prova danno classifiche
   diverse. Il Transformer DPD è il migliore da solo sullo sviluppo e tra i peggiori sulla prova.

### Molti errori sono latino tardo

Le lingue romanze non vengono dal lemma classico, ma dal latino parlato. Il modello ricostruisce quello: *cerculus* per
*circulus*, *crespus* per *crispus*, *cresta* per *crista*, *degno* per *digno*, *argentus* per *argentum*. Contando per
buone anche le forme che stanno nel solo verso del mutamento (i > e, u > o, ae e oe > e, la h che cade, -um > -us;
`analisi/latino_tardo.py`):

| sistema | sviluppo: esatte → con le forme tarde | prova: esatte → con le forme tarde |
|---|---|---|
| punto di partenza (`gru_lu`) | 30,7% → 39,3% | 33,6% → 44,8% |
| tutti e sette + riflessi | 37,3% → 47,0% | 38,2% → **52,2%** |

Nel sistema scelto è il 16% degli errori sullo sviluppo e il 23% sulla prova. È il limite del metodo comparativo, non solo
del modello: quello che tutte le figlie hanno perso non si ricostruisce dalle figlie. La misura è descrittiva, fuori dalle
regole, e non sostituisce l’esattezza.

## Quando il modello è sicuro, ha ragione?

Per proporre ricostruzioni nuove serve sapere quanto fidarsi di ciascuna. Quattro segni (la probabilità della forma scelta,
il distacco dalle altre candidate, la quota di figlie che ridà, la probabilità delle figlie vere) danno una sicurezza,
tarata sullo sviluppo e misurata qui sulla prova (`analisi/affidabilita.py`, descrittivo):

| sicurezza dichiarata | WikiHan (DPD + i suoi riflessi): parole, giuste | latino (sette + riflessi): parole, giuste, con le forme tarde |
|---|---|---|
| 0–10% | 0,5%, 9% | 10,7%, 10%, 15% |
| 10–30% | 5,6%, 26% | 27,6%, 25%, 34% |
| 30–50% | 20,5%, 40% | 27,7%, 40%, 57% |
| 50–70% | 39,7%, 58% | 22,9%, 54%, 74% |
| 70–90% | 32,1%, 80% | 10,4%, 65%, 79% |
| 90–100% | 1,7%, 94% | 0,7%, 56%, 56% |

- **Su WikiHan la sicurezza dice il vero:** dove il modello dichiara in media il 79%, ha ragione nell’80% dei casi. Per
  il 37% delle parole, le più sicure, ha ragione almeno 8 volte su 10.
- **Sul latino è ottimista in alto:** dichiara il 79% e ha ragione nel 65%; con le forme tarde nel 79%. L’ultima riga
  sono due parole per gruppo, troppo poche per dire qualcosa.

## I controlli

- **Uno script a parte** (`analisi/verifica.py`), che non usa il codice del progetto, rifà tutto dai file grezzi: 1.311
  risultati (tutti i blocchi su questi due banchi), nessuna differenza di ACC o TED; gli stessi b e w in tutti i 188
  gruppi riclassificati, e le stesse previsioni.
- **I riflessi rimescolati** tra le candidate della stessa serie, con gli stessi b e w: ogni sistema scende sotto il suo
  fascio (il DPD di WikiHan al 51,9%, la quaterna al 53,6%, i sette del latino al 33,2%). Il guadagno viene dai riflessi.
- **L’intervallo sulle famiglie del latino** rifatto con un altro programma e un altro seme: da +1,3 a +7,8.

## Prossimi passi

- **I banchi piccoli si provano a rotazione.** Con 244 parole di prova si vedono solo differenze di qualche punto; con le 78
  dell’indoeuropeo quasi niente. Dividendo le famiglie in cinque parti, ognuna a turno la prova, contano tutte le parole:
  2.308 per il latino e 902 per l’indoeuropeo.
- **L’indoeuropeo** (oggi al 5%, un GRU solo). La ricetta che ha funzionato su tutti e due i banchi, cioè modelli di tipo
  diverso insieme e i riflessi per scegliere; poi quello che manca davvero, i dati: 750 serie di addestramento. Si possono
  usare anche le serie latine, germaniche e slave (7.331 di addestramento), e le protolingue intermedie come figlie dove
  Wiktionary le dà. Le parenti delle parole di prova vanno prima tolte dagli altri banchi: 43 famiglie della prova
  indoeuropea stanno anche nel banco germanico, 25 nello slavo, 19 nel latino.
- **Una sicurezza per ogni forma proposta,** come qui, tarata sul banco indoeuropeo: senza, le ricostruzioni nuove non si
  possono guardare una per una con un ordine.
- **Una riclassificazione più fine,** che usi la probabilità delle figlie vere e non solo quante ne ridà esatte: è già
  salvata per ogni candidata, e si prova senza GPU, con regole nuove scritte prima.
