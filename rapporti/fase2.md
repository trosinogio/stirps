# Fase 2: i modelli di riferimento sulla GPU (blocchi 1 e 2)

21 dicembre 2026. Codice `ac7c9fb`; un pod RunPod con una RTX 4090 e 128 vCPU, 12 allenamenti insieme (la prova di
velocità: 31 l’ora, contro 11,5 con 2). Risultati grezzi sul ramo `risultati-gpu` (misure, previsioni, registri).
Il blocco 1 (40 allenamenti) è durato 78 minuti, il blocco 2 (100, sui banchi più piccoli) 127; nessun fallimento.

## Blocco 1: WikiHan, 20 semi per modello

Prova ufficiale (1.033 serie), media ± deviazione standard sui 20 semi:

| modello | ACC | TED | TER | FER | pubblicato (20 allenamenti) | differenza | p (t di Welch) |
|---|---|---|---|---|---|---|---|
| Transformer (`conf/transformer_kim.json`) | 54,01% ± 1,11 | 0,759 | 0,178 | 0,070 | 54,62% ± 1,22, TED 0,745 | −0,61 | 0,11 |
| GRU (`conf/gru_lu.json`), avido | 54,53% ± 1,27 | 0,761 | 0,178 | 0,071 | 54,88% ± 1,07 con il fascio, TED 0,751 | −0,35 | 0,35 |

I due modelli, rifatti da zero dalla descrizione degli articoli, ridanno i numeri pubblicati: le differenze stanno
dentro la variabilità tra i semi (da 52,1% a 56,1% il Transformer, da 51,8% a 56,1% il GRU), e tutti e due passano il
cancello (soglie 53,40% e 53,81%). Il GRU pubblicato usa la ricerca a fascio, il nostro la decodifica avida: il fascio
arriva con il blocco 3. Il loro sistema migliore resta più su: 57,26% ± 0,83 (riclassificazione con la previsione dei
riflessi, Lu, Wang, Mortensen 2024).

**Una stima a costo zero, che ha deciso il blocco 3.** Ogni allenamento salva le sue previsioni. Con il voto a
maggioranza tra i modelli (o con la forma più vicina a tutte le altre per distanza di edit) la prova sale:

| insieme | ACC | TED |
|---|---|---|
| 20 Transformer | 57,5–57,8% | 0,697 |
| 20 GRU | 58,37% | 0,69–0,70 |
| tutti i 40 | 58,76% | 0,681 |
| 10 GRU presi a caso (40 estrazioni) | 58,1% ± 0,6 | 0,700 |

Non è un risultato da confrontare con lo stato dell’arte: un insieme solo (niente 20 ripetizioni, niente test), 40
modelli contro uno, il metodo non scelto sullo sviluppo. Dice però che c’è margine: nell’80% delle serie di prova la
forma giusta è tra le previsioni dei 40 modelli. Il blocco 3 fa gli insiemi veri (la media delle probabilità a ogni
passo, con il fascio), 20 ripetizioni indipendenti e la scelta sullo sviluppo fissata prima.

## Blocco 2: i banchi di Stirps, 5 semi per modello

Gli iperparametri di WikiHan, senza ritocchi; prova, media ± deviazione standard sui 5 semi. Accanto, il migliore dei
modelli di base (`rapporti/basi.md`: copiare una lingua figlia, o il medoide).

| banco | divisione | GRU ACC | GRU TED | Transformer ACC | Transformer TED | base ACC |
|---|---|---|---|---|---|---|
| latino | famiglia | 33,61% ± 1,12 | 1,336 | 22,46% ± 1,62 | 1,968 | 6,6% |
| latino | casuale | 42,75% ± 1,69 | 1,217 | 32,23% ± 1,77 | 1,674 | 8,1% |
| latino_ipa | famiglia | 16,37% ± 1,75 | 1,933 | 9,23% ± 0,46 | 2,629 | 0,0% |
| latino_ipa | casuale | 24,53% ± 1,60 | 1,849 | 19,12% ± 2,34 | 2,311 | 1,9% |
| germanico | famiglia | 48,50% ± 1,66 | 1,050 | 41,81% ± 1,43 | 1,328 | 2,0% |
| germanico | casuale | 54,76% ± 2,41 | 0,907 | 49,60% ± 1,80 | 1,195 | 2,8% |
| slavo | famiglia | 66,78% ± 1,44 | 0,564 | 62,09% ± 2,46 | 0,722 | 16,4% |
| slavo | casuale | 66,86% ± 0,62 | 0,584 | 63,35% ± 0,72 | 0,663 | 16,2% |
| indoeuropeo | famiglia | 5,13% ± 3,27 | 3,374 | 2,82% ± 1,07 | 3,979 | 0,0% |
| indoeuropeo | casuale | 5,23% ± 1,30 | 3,225 | 3,86% ± 1,90 | 3,964 | 0,0% |

Che cosa dicono:

1. **Il GRU batte il Transformer su tutti i banchi**, di 1,4–11 punti, mentre su WikiHan si equivalgono. Gli
   iperparametri del Transformer sono quelli di Kim et al. per il cinese; i nostri banchi sono più piccoli (750–3.431
   serie di addestramento, contro 3.615). Il blocco 4 cerca gli iperparametri sullo sviluppo di ciascun banco.
2. **La divisione per famiglia costa 6–10 punti sul latino e sul germanico, quasi niente sullo slavo.** Con la divisione
   casuale le parenti delle parole di prova stanno nell’addestramento (*cantare* e *cantus*), e il numero si gonfia: la
   misura onesta è quella per famiglia.
3. **Latino: i verbi non sono il problema.** Il latino è alla prima persona (*judico*), le romanze all’infinito
   (*giudicare*), ma il GRU ricostruisce il 43,9% dei verbi e il 30,5% delle altre parole (divisione per famiglia, 57
   verbi su 244 serie; con la casuale 51,5% e 40,2%): il passaggio è regolare e si impara. La prima persona resta,
   com’è il lemma di Wiktionary. Gli errori sono ambiguità che le figlie non risolvono: il genere e la declinazione del
   lemma (*pratum* → *pratus*, *clarus* → *clarum*, *podium* → *podius*), le vocali confuse nelle romanze (*lupa* →
   *loba*, *dolor* → *dulor*, *pirus* → *perus*), le forme del latino volgare e i prestiti germanici (*warnio* →
   *guarnio*), molte serie con due figlie sole (spagnolo e portoghese).
4. **Il latino in IPA va peggio che nella grafia** (16% contro 34% per famiglia): il banco è più piccolo (1.710 serie
   contro 2.308) e le trascrizioni di Wiktionary sono meno uniformi tra le lingue. Da capire prima di usarlo.
5. **L’indoeuropeo resta al 5%** (TED 3,2–3,4): 750 serie di addestramento per 14 lingue non bastano a un modello che
   impara solo da lì. È il caso per cui servono l’addestramento su più famiglie e le altre tecniche della fase 3.
6. **Lo slavo arriva al 67%**: il protoslavo di Wiktionary è molto regolare rispetto alle sue figlie.

Tra i nostri banchi e i banchi romanzi pubblicati (Meloni et al. 2021) i numeri non si confrontano: dati, lingue e
divisioni sono diversi.

## Prossimi passi

- **Blocco 3** (`lavori/blocco3.txt`): insiemi e fascio su WikiHan, con la regola di scelta scritta nel README prima
  dei risultati. Fatto il 22 dicembre 2026: `rapporti/fase3.md`.
- **Blocco 4:** gli iperparametri per i banchi di Stirps, scelti sullo sviluppo (soprattutto per il Transformer), poi
  20 semi. Cambiato il 23 dicembre 2026: gli iperparametri pubblicati per le lingue romanze e il DPD (README).
- Dopo: la riclassificazione con la previsione dei riflessi (le candidate del fascio sono già salvate), i tratti
  fonologici, l’addestramento su più famiglie verso l’indoeuropeo.
