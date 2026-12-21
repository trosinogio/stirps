# stirps-ricostruzione

La ricostruzione automatica delle protoforme dalle serie di parole affini: dato *granum*, *kaurn*, *zrĭno*, *žirnis*,
*corn*, indovinare \*ǵr̥h₂nóm. Il lavoro di ricerca di [Stirps](https://github.com/trosinogio/stirps), il dizionario
etimologico per radici: le serie vengono dal suo pacchetto dati (etimologie di Wiktionary), e il confronto con lo stato
dell’arte passa da WikiHan, il banco di prova aperto dei lavori di riferimento.

**Stato (16 dicembre 2026):** dati, divisioni, misure e modelli di base; i modelli neurali (fase 2) sono scritti e
provati su CPU, e gli allenamenti con 20 semi girano sulla GPU (RunPod).

## Il metodo, in breve

- **Prima dove la protolingua è attestata.** Il latino si ricostruisce dalle lingue romanze e si confronta con il
  latino scritto: è l’unica prova vera. Per il protogermanico, il protoslavo e il protoindoeuropeo l’oro sono le
  ricostruzioni di Wiktionary, cioè il metodo comparativo: lì un modello misura l’accordo con gli studiosi, non la
  verità. L’indoeuropeo viene per ultimo, con il modello già validato.
- **Confronto con lo stato dell’arte sugli stessi dati e sulla stessa divisione.** WikiHan (cinese medio da otto
  varietà sinitiche, CC0) con la divisione dei lavori di riferimento; le stesse misure (ACC, TED, TER, FER, BCFS); più
  allenamenti con semi diversi, media e deviazione standard, e la prova (test) guardata una volta sola, alla fine: la
  scelta dei modelli si fa sullo sviluppo (dev).
- **Riproducibile.** Le serie si costruiscono da un commit fissato del pacchetto dati di Stirps (le impronte SHA-256 dei
  file stanno in `dati/manifesto.json`), la divisione viene da un’impronta e non dal caso, niente dipende dall’ordine
  degli insiemi.
- **Senza parenti tra addestramento e prova.** Oltre alla divisione casuale dei banchi pubblicati, una divisione per
  famiglia di parole: le serie con la stessa cima nella catena degli etimi (*cantare* e *cantus*) stanno dalla stessa
  parte.

## I banchi di prova

| banco | protolingua | lingue figlie | serie | addestramento / sviluppo / prova |
|---|---|---|---|---|
| `wikihan` | cinese medio (Baxter e Sagart) | 8 varietà sinitiche | 5.165 | 3.615 / 517 / 1.033 (ufficiale) |
| `latino` | latino (attestato) | romeno, francese, italiano, spagnolo, portoghese | 2.308 | 1.830 / 234 / 244 (famiglia) |
| `latino_ipa` | latino, in IPA | le stesse, in IPA | 1.710 | |
| `germanico` | protogermanico | gotico, norreno, antico inglese, antico alto tedesco, antico sassone | 2.575 | 2.070 / 251 / 254 |
| `slavo` | protoslavo | slavo ecclesiastico antico, russo, ucraino, polacco, ceco, serbocroato, bulgaro, sloveno | 4.250 | 3.431 / 397 / 422 |
| `indoeuropeo` | protoindoeuropeo | latino, greco, sanscrito, gotico, slavo ecclesiastico, irlandese antico, lituano, ittita, armeno antico, tocario B, avestico, antico inglese, norreno, antico alto tedesco | 902 | 750 / 74 / 78 |

Le serie di Stirps: per ogni protoforma, i soli passaggi ereditari che Wiktionary dichiara (non i legami che Stirps
ricava da sé), anche attraverso le fasi intermedie (latino volgare, francese antico, protoitalico), e per ogni lingua
figlia il primo riflesso attestato; almeno due lingue figlie. Le scritture non latine nella traslitterazione di Stirps.
Le parti per la divisione casuale e i conteggi per lingua stanno in `dati/manifesto.json`.

**Limiti noti, da decidere:**

- i verbi latini sono alla prima persona, come il lemma di Wiktionary (*judico*), le romanze all’infinito
  (*giudicare*): il modello deve imparare anche questo passaggio. L’infinito si può prendere dalla testa della voce
  (`sensi.tsv` di Stirps);
- a pari distanza vince il riflesso che viene prima in ordine alfabetico: il serbocroato scrive ogni parola in due
  alfabeti (vince quello latino), l’alto tedesco antico ha molte varianti grafiche (402 pareggi);
- i lemmi indoeuropei di Wiktionary portano a volte il confine di morfema (\*speh₂-tleh₂): il trattino resta un
  segmento.

## Le misure

`ricostruzione/misure.py`, come in Kim et al. (2023) e Lu, Wang, Mortensen (2024): **ACC** la quota di protoforme
esatte; **TED** la distanza di edit media in segmenti; **TER** la somma delle distanze diviso la lunghezza totale
dell’oro; **NED** la distanza normalizzata sulla forma più lunga; **FER** il tasso d’errore sui tratti fonologici
(PanPhon, solo IPA); **BCFS** il B-cubed F di LingRex. I segmenti (`segmenti.py`): un carattere con i suoi diacritici,
le lettere modificatrici e i pedici (h₂, kʷ, ḗ, t͡ɕʰ); per WikiHan quelli del banco di prova.

**I numeri da battere** su WikiHan (prova ufficiale, 1.033 serie), dai quaderni del repository di Lu et al.
(`stats.ipynb` di [cmu-llab/reranked-reconstruction](https://github.com/cmu-llab/reranked-reconstruction), media su 20
allenamenti; da confermare sulle tabelle dell’articolo, che da qui non si raggiunge):

| sistema | ACC | TED | TER | FER |
|---|---|---|---|---|
| GRU (Meloni et al. 2021) | 55,58% | 0,736 | 0,172 | 0,069 |
| Transformer (Kim et al. 2023) | 54,62% | 0,745 | 0,175 | 0,070 |
| GRU con ricerca a fascio (Lu et al. 2024; gli iperparametri di `conf/gru_lu.json`) | 54,88% | 0,751 | 0,176 | 0,070 |
| GRU con riclassificazione (Lu et al. 2024) | 57,14% | 0,705 | 0,165 | 0,066 |
| GRU con riclassificazione Transformer (Lu et al. 2024) | **57,26%** | **0,703** | 0,165 | 0,066 |

Le deviazioni standard sui 20 allenamenti vanno da 0,8 a 1,2 punti di ACC.

I modelli di base di qui (`rapporti/basi.md`) danno su WikiHan 0% di ACC e 3,30 di TED: copiare una varietà moderna non
basta mai.

## I modelli neurali (fase 2)

`ricostruzione/neurale.py`, rifatti da zero dalla descrizione degli articoli: un codificatore-decodificatore GRU con
attenzione (Meloni et al. 2021) e un Transformer (Kim et al. 2023). L’ingresso è lo stesso: le forme delle figlie una
dopo l’altra, ciascuna con il segno della sua lingua e un separatore, e l’embedding della lingua su ogni segmento.
Gli iperparametri vengono dai lavori di riferimento (`conf/transformer_kim.json`: Kim et al. per il cinese;
`conf/gru_lu.json`: il GRU di Lu et al. per WikiHan). Il modello si sceglie sullo sviluppo (la distanza di edit media
più bassa), la prova si calcola una volta sola. Su CPU (4 core) un allenamento su WikiHan dura circa 70 minuti il
Transformer e 95 il GRU. Sulla prova il Transformer dà il 55,95% (seme 0), al livello dei numeri pubblicati; il GRU il
53,15% e il 54,50% (semi 0 e 1), contro il 54,88% ± 1,07 di Lu et al. con gli stessi iperparametri e la ricerca a
fascio. La prima versione del GRU, con il dropout in meno sui valori dell’attenzione, si fermava al 48,1%.

Su CPU due allenamenti con lo stesso seme danno lo stesso modello; su GPU possono differire di poco, per le operazioni
non deterministiche di CUDA: per questo si riportano media e deviazione standard su 20 semi, come Lu et al. Ogni
`risultati.json` porta il commit del codice che l’ha prodotto e i secondi per epoca.

## La GPU, a blocchi

I sistemi migliori si distinguono di 1–2 punti, quanto due allenamenti dello stesso modello con semi diversi: un
risultato conta solo con 20 allenamenti per sistema. I modelli sono piccoli, e un allenamento da solo usa una parte
minima della scheda, che aspetta Python. Quindi alla GPU non si chiedono modelli più grandi ma molti allenamenti
insieme (`ricostruzione/coda.py`):

- **la coda:** un elenco di lavori in ordine di priorità (`lavori/*.txt`: banco, divisione, configurazione, semi),
  svuotato da N processi insieme; appena uno finisce ne parte un altro. I lavori già fatti si saltano (dopo un guasto
  si riparte da dove ci si era fermati), un fallimento si ritenta una volta;
- **la prova di velocità** (`python -m ricostruzione velocita`): 2, 4, 8, 12 e 16 allenamenti corti insieme; dai
  secondi per epoca, quanti allenamenti completi l’ora; vale il più piccolo N che arriva al 95% del massimo. Conta anche
  il numero di core: tra i pod con la stessa scheda, conviene quello con più vCPU;
- **il cancello:** una configurazione con un riferimento pubblicato (la chiave `riferimento`) va sugli altri banchi
  solo se su WikiHan la media dell’ACC di prova, su almeno 10 semi, non sta sotto la media pubblicata meno una
  deviazione standard;
- **i risultati al sicuro:** ogni 10 allenamenti vanno sul ramo `risultati-gpu` di GitHub, da dove si leggono e si
  analizzano senza toccare il pod; alla fine il pod si mette in pausa da solo, se i risultati sono sul ramo o su un
  volume.

I blocchi, ciascuno deciso dai risultati del precedente: 1. WikiHan, 20 semi per modello (il cancello);
2. i banchi di Stirps con gli iperparametri di WikiHan, 5 semi (la prima misura sui nostri dati); 3. gli iperparametri
per i banchi di Stirps, scelti sullo sviluppo, poi 20 semi; 4. le tecniche per superare lo stato dell’arte; 5.
l’indoeuropeo. Il codice nuovo si scrive e si collauda su CPU; il pod si accende solo per i blocchi.

**Su RunPod** (immagine PyTorch, un volume su `/workspace`). Per spingere i risultati serve un token di GitHub con il
permesso di scrittura sul repository, scritto solo nel terminale del pod, mai in chat: quando git chiede utente e
password, la password è il token, e resta sul disco del pod (non nel repository), che si azzera con la pausa.

```bash
git config --global credential.helper store
git clone -b ricerca-ricostruzione https://github.com/trosinogio/stirps.git /workspace/ricostruzione
cd /workspace/ricostruzione && tmux new -s gpu
bash scripts/runpod.sh      # scheda, volume, prova della spinta, prova di velocità, blocchi 1 e 2, pausa
```

`PAUSA=0` lascia il pod acceso alla fine, `PARALLELI=8` salta la prova di velocità; il registro della coda è in
`risultati/coda.txt`, la tabella in `risultati/riassunto.md`.

## Come si rifà

```bash
python -m ricostruzione costruisci --stirps ../stirps        # le serie dal pacchetto dati di Stirps
python -m ricostruzione wikihan --sorgente ../reranked-reconstruction   # WikiHan con la divisione ufficiale
pip install -r requirements.txt                              # PanPhon e LingRex, per FER e BCFS
python -m ricostruzione basi --rapporto rapporti/basi.md     # i modelli di base su tutti i banchi
python -m ricostruzione valuta --banco latino --divisione famiglia --previsioni previsioni.tsv
python -m ricostruzione allena --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json --semi 0-19
python -m ricostruzione riassumi                             # media e deviazione standard sui semi
python -m ricostruzione coda --lavori lavori/blocco1.txt --paralleli 8 --ramo risultati-gpu   # la coda (su GPU)
python -m unittest discover -s test                          # il collaudo (i test dei modelli neurali vogliono PyTorch)
```

Un file di previsioni ha una riga per serie: la chiave, una tabulazione, i segmenti separati da spazi.

## Il piano

1. **Dati, divisioni, misure, modelli di base.** Fatto il 16 dicembre 2026.
2. **I modelli di riferimento, rifatti da zero** (i repository di riferimento non hanno una licenza, quindi il loro
   codice non si copia): codificatore-decodificatore GRU (Meloni et al. 2021) e Transformer (Kim et al. 2023) in
   PyTorch, su CPU. Prima di ogni confronto devono ridare su WikiHan i numeri pubblicati, entro la loro variabilità.
3. **Oltre lo stato dell’arte:** riclassificazione con la previsione dei riflessi (Lu et al. 2024), tratti fonologici
   in ingresso, addestramento su più famiglie insieme (latino, germanico, slavo verso l’indoeuropeo), aumento dei dati,
   combinazioni di modelli. Le ricerche di iperparametri e i 20 allenamenti per sistema su una GPU a noleggio.
4. **L’indoeuropeo**, con il modello validato sul latino: accordo con le ricostruzioni di Wiktionary, e le
   ricostruzioni nuove proposte dal modello da guardare una per una.

## Licenze

Il codice è software libero con licenza GNU AGPL 3.0 o successiva (`LICENSE`), come Stirps; i dati derivati hanno la
licenza delle loro fonti: vedi `LICENZE.md`.
