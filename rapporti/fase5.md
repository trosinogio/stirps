# Fase 5: riordinare con la probabilità delle figlie (blocco 6a), e l’indoeuropeo (blocco 6)

## In breve (24 dicembre 2026)

**Un criterio nuovo per scegliere tra le candidate**, senza allenare niente di nuovo, alza tutti i sistemi. Prova ufficiale
di WikiHan (1.033 serie), 20 gruppi; il latino sulle sue 244 parole, 10 gruppi:

| sistema | modelli | con la quota di figlie ridate | **con la probabilità delle figlie** | differenza |
|---|---|---|---|---|
| WikiHan, GRU + riflessi (la ricetta di Lu, Wang, Mortensen) | 2 | 57,36% | **59,21% ± 0,69** | +1,85 |
| **WikiHan, il DPD riordinato dai suoi riflessi** | 1 | 59,82% | **61,10% ± 0,60** | **+1,28** |
| **WikiHan, Transformer + GRU + DPD + riflessi** | 4 | 60,26% | **61,51% ± 0,57** | +1,25 |
| WikiHan, 5 Transformer + 5 GRU + riflessi | 11 | 60,55% | 61,26% ± 0,37 | +0,71 |
| **latino, l’insieme di sette + riflessi** | 8 | 38,20% | **40,57% ± 1,74** | **+2,38** |

I numeri pubblicati più alti su WikiHan sono il 57,63% ± 0,77 con gli stessi dati e il 58,58% ± 0,70 con dati aumentati. Il
modello solo sta 3,47 e 2,52 punti sopra (p = 3·10⁻⁹ e 1·10⁻¹⁴).

**L’indoeuropeo passa dal 7,3% al 22,5%** (527 parole in almeno due rami, a rotazione, 5 gruppi): la stessa ricetta, un modello
per tipo riordinato dai riflessi, con il banco nuovo. Il guadagno supera tutte e due le prove fissate prima dei risultati, e la
ricetta supera anche ByT5-base, il metodo dell’ultimo lavoro pubblicato, rifatto sulle stesse parole: 22,5% contro 14,8%.

## Il blocco 6a

24 dicembre 2026, regole nel commit `fab1219`, scritte prima di guardare la prova. Nessun allenamento e nessuna GPU: i file
dei blocchi 4 e 5 hanno già, per ogni candidata, la log-probabilità delle figlie vere secondo il modello dei riflessi.

**L’idea.** Lu, Wang, Mortensen riordinano le candidate contando quante figlie il modello dei riflessi ridà esatte. Una figlia
sbagliata di un segmento vale come una sbagliata del tutto, e con poche figlie il conto ha pochi valori. Il criterio nuovo
somma al punteggio del fascio quanto il modello dei riflessi si aspetta le figlie *vere*: la loro log-probabilità, divisa
per i loro segmenti. È il «canale rumoroso» della traduzione automatica: la protoforma giusta è quella che spiega meglio le
parole che abbiamo.

**I due confronti che decidono** passano tutti e due, e il criterio diventa quello dell’indoeuropeo:

- *WikiHan, un modello solo:* +1,28 punti sugli stessi 20 gruppi, t appaiato 7,16, p = 8·10⁻⁷; la distanza di edit media scende
  da 0,661 a 0,637;
- *il latino,* il sistema scelto nel blocco 4: +2,38 punti sugli stessi 10 gruppi, t appaiato 3,46, p = 0,007; la distanza da
  1,156 a 1,106. Sul punto di partenza (33,61%) sono +6,97 punti; riestraendo le famiglie di parole, da +3,6 a +10,3.

**Che cosa dicono** (descrittivo):

1. **Il guadagno è più grande con pochi modelli.** I 2 modelli di Lu et al., rifatti, passano dal 57,36% al 59,21% e superano
   anche il loro numero con i dati aumentati (+0,63, p = 0,007). All’insieme di 11 il criterio nuovo aggiunge solo 0,71 punti,
   e i 4 modelli del blocco 4 ora valgono quanto lui o poco più (61,51% e 61,26%).
2. **Pesa di più nella scelta.** Per il DPD in media corregge 58 serie e ne rompe 34, contro 26 e 15 di prima; la forma giusta
   è tra le 10 candidate nel 90,5% delle serie, quindi il margine è ancora grande.
3. **Il guadagno viene dai riflessi:** rimescolandoli tra le candidate della stessa serie il DPD scende al 25,9%, il latino al
   23,7%.

**Il controllo:** `analisi/verifica.py` rifà il criterio da zero, dai file grezzi. 1.401 risultati, nessuna differenza; in
tutti i 90 gruppi lo stesso numero di candidate, lo stesso peso e le stesse previsioni.

## Il blocco 6: l’indoeuropeo

24 dicembre 2026, codice `20cb425`, regole nel commit `b4cd500`, scritte prima di qualunque risultato. Un pod RunPod
«community» con una RTX 3090, 12 allenamenti insieme: 150 allenamenti, 55 insiemi e 55 riclassificazioni in due ore e 53
minuti, nessun fallimento; poi ByT5-base, 10 allenamenti in un’ora e 23 minuti.

| sistema | modelli | gruppi | sviluppo ACC | prova ACC | prova TED | a meno di accento e quale laringale |
|---|---|---|---|---|---|---|
| punto di partenza (`gru_lu`, solo parole con almeno due figlie) | 1 | 5 | 8,25% | 7,32% ± 0,22 | 2,902 | 11,4% |
| lo stesso GRU con tutti i dati (`pie_gru`) | 1 | 5 | 14,05% | 12,18% ± 0,80 | 2,524 | 18,5% |
| senza le serie d’aiuto (`pie_gru_senza`) | 1 | 5 | 13,35% | 11,35% ± 0,86 | 2,623 | 16,8% |
| il secondo GRU (`pie_gru2`) | 1 | 5 | 14,96% | 11,39% ± 0,81 | 2,542 | 16,7% |
| Transformer (`pie_trans`) | 1 | 5 | 18,80% | 13,02% ± 0,98 | 2,521 | 18,9% |
| i tre tipi insieme, fascio di 10 | 3 | 5 | 19,50% | 18,14% ± 1,26 | 2,198 | 25,1% |
| **gli stessi riordinati dai riflessi, la proposta** | 4 | 5 | 26,87% | **22,50% ± 0,89** | **1,910** | 31,7% |
| ByT5-base, già allenato su testi del web (`byt5`) | 1 | 2 | 18,50% | 14,80% ± 1,07 | 2,477 | 20,2% |
| quindici modelli e i riflessi (descrittivo) | 16 | 1 | 29,76% | 24,48% | 1,837 | 34,4% |

### Le domande fissate

1. **La proposta contro il punto di partenza: +15,18 punti.** Tra i gruppi t appaiato 41,6, p = 2·10⁻⁶; riestraendo le famiglie
   di parole, da +12,4 a +18,0. Conta.
2. **La proposta contro ByT5: +7,70 punti** (t di Welch 9,0, p = 0,024, con due soli semi di ByT5; famiglie da +5,2 a +10,2).
   Conta. Il confronto è tra ricette, non tra modelli: da solo, ByT5 (14,8%) fa un po’ meglio di ognuno dei nostri tre tipi
   (dall’11,4% al 13,0%), e sono l’insieme e i riflessi a portare la proposta davanti.
3. **I dati nuovi, da soli, valgono +4,86 punti** (t 12,3, p = 3·10⁻⁴; famiglie da +3,0 a +6,7). Conta.
4. **Le serie d’aiuto no:** +0,83 punti, da −0,6 a +2,3 (p = 0,13). Con questi dati non si vede un effetto.
5. **I riflessi valgono +4,36 punti** (t 8,1, p = 0,001; famiglie da +2,4 a +6,4). Conta. Con il criterio vecchio, la quota di
   figlie ridate, sarebbero stati 1,4: la probabilità delle figlie conta ancora di più dove le figlie esatte sono rare (il
   modello dei riflessi ne ridà il 18%, contro il 68% di WikiHan).

### Che cosa dicono (descrittivo)

1. **La radice è giusta molto più spesso della parola.** Tra le 244 parole con una radice nota di almeno due consonanti la
   forma intera è esatta nel 26% dei casi, la radice nel 76% (senza badare alle laringali e alla vocale; con la radice di
   un’altra parola lo 0,5%).
2. **Molti errori sono piccoli.** Ammettendo una differenza alla volta il conto sale dal 22,5% al 27,1% (accento), 31,7% (quale
   laringale), 39,9% (laringale presente o no), 41,8% (palatale o velare), 46,2% (grado *e/o*). Più di metà del guadagno sono le
   laringali. *méh₂tōr per *méh₂tēr, *déywos per *deywós, *stḗr per *h₂stḗr.
3. **La forma giusta è tra le prime dieci** nel 43% delle serie, ed è la prima nel 18% prima dei riflessi, nel 22,5% dopo.
4. **Più rami non aiutano.** I modelli da soli, con più rami, vanno peggio (il GRU: 15% con due rami, 7% con cinque o più, da
   +2,5 a +13,4 punti di differenza); con i riflessi il calo sparisce (22% con due, 20% con cinque o più), ma non c’è il
   guadagno che si vede sul latino (dal 35% con due figlie al 60% con cinque). In addestramento le serie con più di quattro
   figlie sono 230 su quasi 22.000. **Una parte della spiegazione è nei dati:** quasi metà delle figlie non continua con
   regolarità la protoforma (`dati/letture_pie.tsv`, letture fatte senza conoscere i risultati). Un ramo in più con una figlia
   regolare vale +4,6 punti alla proposta (da +2,2 a +7,4), un ramo in più senza figlie regolari ne toglie 5,6 (da −8,3 a
   −2,9). Con le figlie tutte regolari la proposta è esatta nel 36,9% delle parole, con più di metà non regolari nel 10,3%
   (`analisi/letture.py`).
5. **Le parole con un ramo solo** arrivano al 13,0% con i tre tipi insieme. **Con le protolingue intermedie in ingresso**, che è
   l’uso vero in Stirps ma non è una misura onesta, gli stessi tre arrivano al 28,5%.
6. **Le parole della stessa famiglia sono ricostruite ognuna per sé:** su 123 coppie di parole con la stessa radice il sistema
   propone la stessa radice nel 64% dei casi. Quando coincidono, è giusta nel 98%: un segnale da usare per scegliere.
7. **La sicurezza dice quasi il vero, ma è alta di rado:**

| sicurezza dichiarata | parole | attesa | giuste | con accento e laringale liberi |
|---|---|---|---|---|
| 0–10% | 29,4% | 4,9% | 6,1% | 12,5% |
| 10–30% | 39,0% | 19,0% | 18,6% | 28,2% |
| 30–50% | 18,3% | 38,8% | 29,2% | 41,4% |
| 50–70% | 10,7% | 58,9% | 59,4% | 69,0% |
| 70–90% | 2,5% | 75,5% | 70,1% | 82,1% |

**Il numero pubblicato non si confronta.** Kalinowski e Malykh (2026) dichiarano il 21,6% con ByT5-base su un banco loro, che non
abbiamo: 361 serie diverse, con regole diverse. Il confronto vero è il loro metodo sulle nostre pieghe, dove fa il 14,8%. E
ByT5 ha un vantaggio che non si toglie: i testi del web su cui è nato possono contenere le stesse pagine di Wiktionary. Anche
per lui più rami non aiutano (16,5% con due, 13,5% con tre, 13,0% con quattro o più), e con un ramo solo fa il 9,7%.

### I controlli

- `analisi/verifica_pie.py`, che non usa il codice del progetto, rifà tutto dai file grezzi: le stesse misure, gli stessi
  candidate e pesi in tutte le pieghe, nessuna previsione diversa, gli stessi confronti con un altro bootstrap.
- La misura «a meno di accento e quale laringale» del codice contava anche ḱ per k e ǵ per g: corretta a blocco in corso
  (`indoeuropeo.quasi`). È descrittiva, e nessuna scelta dipende da lei.
- Un file descrittivo manca (le parole con un ramo solo, riordinate dai riflessi, in uno dei 25 gruppi della proposta), e il
  comando che chiude il blocco si fermava lì: ora salta la parte che non è completa (`neurale.concludi`). Le prove ci sono
  tutte.
