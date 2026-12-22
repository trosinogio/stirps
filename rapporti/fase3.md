# Fase 3: oltre lo stato dell’arte (blocco 3, insiemi e fascio su WikiHan)

22 dicembre 2026. Codice `4ed19a6`; un pod RunPod con una RTX 4090 e 16 vCPU, 4 allenamenti insieme (la prova di
velocità: 37,8 l’ora al massimo; in pratica 30, perché anche gli insiemi prendono il loro turno sulla scheda). 200
allenamenti e 260 insiemi in 6 ore e 35 minuti, nessun fallimento, circa 6 dollari. Il pod non aveva credenziali: ha
consegnato i risultati in un archivio sul suo indirizzo HTTP, ritirato da fuori ogni mezz’ora e spinto sul ramo
`risultati-gpu` (`scripts/avvio_pod.sh`, `scripts/segui_pod.sh`), che alla fine l’ha messo in pausa.

## Il risultato

La regola fissata nel README prima dei risultati (tra tutti i sistemi, la media più alta dell’ACC di sviluppo sui 20
gruppi) sceglie l’insieme di 5 Transformer e 5 GRU con il fascio. Prova ufficiale di WikiHan (1.033 serie):

| sistema | ACC | TED |
|---|---|---|
| **5 Transformer + 5 GRU, fascio 5** (20 gruppi indipendenti) | **58,93% ± 0,59** | **0,678** |
| stato dell’arte: GRU a fascio riclassificato con la previsione dei riflessi (Lu, Wang, Mortensen 2024; 20 allenamenti) | 57,26% ± 0,83 | 0,703 |

+1,67 punti, t di Welch 7,33, p = 1,6·10⁻⁸; anche la TED scende. Il sistema scelto sullo sviluppo è anche il migliore
sulla prova.

**Il confronto non è alla pari nel numero di modelli:** il nostro sistema decodifica con 10 modelli, quello di Lu et
al. con 2 (un GRU che propone le candidate e un Transformer che le riordina). Il confronto con lo stesso numero di
modelli, un Transformer e un GRU, non è nel blocco 3: è la prima cosa da misurare (blocco 3b, qui sotto).

## Tutti i sistemi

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
2. **Quello che conta è l’insieme:** 5 modelli danno 3 punti in più, 10 modelli di due architetture 4. Non sappiamo
   ancora se il guadagno dei 10 venga dal numero o dalla diversità: insiemi di 10 modelli dello stesso tipo non sono
   nel blocco.
3. **Sullo sviluppo la scelta si decide di poco:** i 5 Transformer con il fascio stanno a 0,05 punti dal sistema
   scelto, e sulla prova darebbero il 57,88%. La regola fissata prima evita di scegliere guardando la prova.
4. **C’è margine per la riclassificazione.** Tra le 5 candidate del fascio del sistema scelto, la forma giusta è la
   prima nel 58,9% delle serie di prova, tra le prime 2 nel 74,7%, tra le prime 3 nell’80,5%, tra le 5 nell’85,6%
   (± 0,3–0,6 sui gruppi). Le candidate sono salvate (`candidate_test.tsv.gz`, con la log-probabilità). A Lu et al.
   la riclassificazione ha dato 2,4 punti sul GRU a fascio.
5. **Gli errori che restano:** nel 6,7% dei casi sbaglia solo il tono, nel 34,3% un solo segmento, nel 59,0% di più.

## Prossimi passi

- **Blocco 3b, il confronto alla pari:** un Transformer e un GRU insieme (100 coppie, semi 20–119), e insiemi di 10
  modelli dello stesso tipo (10 gruppi per architettura), avidi e a fascio, dai pesi già allenati, che stanno sul
  volume del pod in pausa: circa 20 minuti di GPU, una trentina di centesimi. Se 2 modelli battono già il 57,26%, il
  risultato vale a pari costo; se no, il guadagno viene dal numero di modelli, e va detto così.
- **Blocco 5, la riclassificazione** delle candidate salvate con un modello che dalla protoforma prevede i riflessi
  (come Lu et al.), sopra il nostro insieme.
- **Blocco 4:** gli iperparametri per i banchi di Stirps, scelti sullo sviluppo, poi 20 semi.
