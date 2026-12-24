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

L’indoeuropeo, con il banco nuovo a rotazione, è pronto e non ancora misurato: le regole sono nel README.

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
