# stirps-ricostruzione

La ricostruzione automatica delle protoforme dalle serie di parole affini: dato *granum*, *kaurn*, *zrĭno*, *žirnis*,
*corn*, indovinare \*ǵr̥h₂nóm. Il lavoro di ricerca di [Stirps](https://github.com/trosinogio/stirps), il dizionario
etimologico per radici: le serie vengono dal suo pacchetto dati (etimologie di Wiktionary), e il confronto con lo stato
dell’arte passa da WikiHan, il banco di prova aperto dei lavori di riferimento.

**Stato (24 dicembre 2026):** dati, divisioni, misure e modelli di base; i modelli di riferimento, rifatti da zero,
ridanno su WikiHan i numeri pubblicati o li superano (20 semi ciascuno sulla GPU). Su WikiHan stiamo sopra tutti i numeri
pubblicati che abbiamo trovato (57,63% con gli stessi dati, 58,58% con dati aumentati) anche con un modello solo: il DPD
che riordina le sue candidate con la probabilità delle figlie fa il 61,10% ± 0,60, e con 4 modelli si arriva al 61,51% ±
0,57 (`rapporti/fase5.md`). Sul latino dalle lingue romanze, il banco nostro, un insieme di sette modelli con i riflessi
passa dal 33,61% al 40,57% ± 1,74, e molti errori che restano sono forme del latino tardo (`rapporti/fase4.md`).
Sull’indoeuropeo (blocco 6, 527 parole attestate in almeno due rami, a rotazione) la stessa ricetta con il banco nuovo passa
dal 7,32% al 22,50% ± 0,89, contro il 14,80% ± 1,07 di ByT5-base, il metodo dell’ultimo lavoro pubblicato, sulle stesse
parole; la radice, dove è nota, è giusta nel 76% dei casi.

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
| `pie` | protoindoeuropeo, a rotazione (blocco 6) | 41 lingue attestate di 11 rami, al massimo quattro per ramo | 654 di prova, più 23.034 di addestramento | cinque pieghe da 98–122 parole; sviluppo fisso, 127 |

Le serie di Stirps: per ogni protoforma, i soli passaggi ereditari che Wiktionary dichiara (non i legami che Stirps
ricava da sé), anche attraverso le fasi intermedie (latino volgare, francese antico, protoitalico), e per ogni lingua
figlia il primo riflesso attestato; almeno due lingue figlie. Le scritture non latine nella traslitterazione di Stirps.
Le parti per la divisione casuale e i conteggi per lingua stanno in `dati/manifesto.json`.

**Limiti noti, da decidere:**

- i verbi latini sono alla prima persona, come il lemma di Wiktionary (*judico*), le romanze all’infinito
  (*giudicare*): il modello deve imparare anche questo passaggio, e lo impara (il GRU ricostruisce il 44% dei verbi e
  il 30% delle altre parole: `rapporti/fase2.md`), quindi la prima persona resta;
- a pari distanza vince il riflesso che viene prima in ordine alfabetico: il serbocroato scrive ogni parola in due
  alfabeti (vince quello latino), l’alto tedesco antico ha molte varianti grafiche (402 pareggi);
- i lemmi indoeuropei di Wiktionary portano a volte il confine di morfema (\*speh₂-tleh₂): nel banco `indoeuropeo` il
  trattino resta un segmento, nel banco `pie` si toglie;
- quasi metà delle figlie di prova del banco `pie` non continua con regolarità la protoforma sotto cui sta (qui sotto).

**La lettura delle figlie indoeuropee** (24 dicembre 2026, `dati/letture_pie.tsv`). Nove letture separate di Claude hanno
guardato le 3.512 figlie delle 654 parole di prova con le note di Wiktionary della loro catena, senza vedere la forma attesa
dal modello né i suoi risultati, e hanno dato a ognuna un codice: 1.871 regolari, 631 un’altra forma della stessa parola
(grado, caso, tema), 456 rifatte, 251 derivate o composte, 101 di etimologia incerta, 78 figlie di un’altra protoforma, 11
prestiti, 11 trascrizioni che non si possono usare; 102 non lette. Non sono il giudizio di un linguista: le 238 segnalazioni
più gravi (349 figlie, colonna `scheda`) aspettano il suo, in un documento a parte. Quanto pesano lo misura
`analisi/letture.py`: la proposta del blocco 6 ricostruisce esatte il 36,9% delle parole con le figlie tutte regolari e il
10,3% di quelle con più di metà figlie non regolari. Un ramo in più con una figlia regolare vale +4,6 punti (da +2,2 a +7,4),
un ramo in più senza figlie regolari −5,6 (da −8,3 a −2,9). È un’associazione, non la prova di una causa. Un campione riletto a
caso regge: 32 figlie non regolari fuori dalle schede, tutte con un motivo valido; 24 regolari, una sola discutibile.

## Le misure

`ricostruzione/misure.py`, come in Kim et al. (2023) e Lu, Wang, Mortensen (2024): **ACC** la quota di protoforme
esatte; **TED** la distanza di edit media in segmenti; **TER** la somma delle distanze diviso la lunghezza totale
dell’oro; **NED** la distanza normalizzata sulla forma più lunga; **FER** il tasso d’errore sui tratti fonologici
(PanPhon, solo IPA); **BCFS** il B-cubed F di LingRex. I segmenti (`segmenti.py`): un carattere con i suoi diacritici,
le lettere modificatrici e i pedici (h₂, kʷ, ḗ, t͡ɕʰ); per WikiHan quelli del banco di prova.

**I numeri da battere** su WikiHan (prova ufficiale, 1.033 serie), dalle tabelle degli articoli, lette il 23 dicembre 2026:
Lu, Wang, Mortensen (LREC-COLING 2024, tabelle 3 e 19, 20 allenamenti; gli stessi numeri di `stats.ipynb` di
[cmu-llab/reranked-reconstruction](https://github.com/cmu-llab/reranked-reconstruction)) e, per il DPD-ΠM, Lu, Xie,
Mortensen (ACL 2024, tabella 15, 10 allenamenti):

| sistema | modelli | ACC | TED | TER | FER |
|---|---|---|---|---|---|
| GRU (Meloni et al. 2021) | 1 | 55,58% | 0,736 | 0,172 | 0,069 |
| Transformer (Kim et al. 2023) | 1 | 54,62% | 0,745 | 0,175 | 0,070 |
| GRU con ricerca a fascio (gli iperparametri di `conf/gru_lu.json`) | 1 | 54,88% | 0,751 | 0,176 | 0,070 |
| GRU a fascio con riclassificazione GRU | 2 | 57,14% | 0,705 | 0,165 | 0,066 |
| GRU a fascio con riclassificazione Transformer | 2 | 57,26% | 0,703 | 0,165 | 0,066 |
| **Transformer DPD-ΠM**, il più alto con gli stessi dati | 1 | **57,63%** | **0,697** | 0,163 | 0,063 |
| **GRU a fascio con riclassificazione GRU, dati aumentati** (WikiHan-aug) | 2 | **58,58%** | **0,682** | 0,160 | 0,063 |

Le deviazioni standard vanno da 0,7 a 1,2 punti di ACC. Quella del DPD-ΠM non sta nell’articolo: dai 10 allenamenti salvati
nel loro repository ([cmu-llab/dpd](https://github.com/cmu-llab/dpd)) è 0,77, ma l’abbiamo trovata dopo aver scritto le regole
del blocco 4, che usano 1,22. WikiHan-aug ha la stessa prova, ma nell’addestramento un modello riempie le figlie che mancano.

**Il riferimento dei blocchi 3, 3b e 5**, il 57,26%, è stato fissato prima di leggere queste tabelle: era il migliore con
gli stessi dati nel repository di Lu, Wang, Mortensen, l’unica fonte che avevamo, non il numero più alto pubblicato. I
numeri da battere sono il 57,63% con gli stessi dati e il 58,58% con dati aumentati. Il 23 dicembre 2026 abbiamo cercato anche su arXiv e tra i titoli degli atti dell’ACL
Anthology dal 2024 al 2026 (quasi 40.000): nessun altro numero su WikiHan.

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

**Sulla GPU, 20 semi per modello** (blocco 1, 21 dicembre 2026, prova di WikiHan):

| modello | ACC | TED | pubblicato (20 allenamenti) | differenza | p (t di Welch) |
|---|---|---|---|---|---|
| Transformer | 54,01% ± 1,11 | 0,759 | 54,62% ± 1,22, TED 0,745 | −0,61 | 0,11 |
| GRU, decodifica avida | 54,53% ± 1,27 | 0,761 | 54,88% ± 1,07 con il fascio, TED 0,751 | −0,35 | 0,35 |

Le differenze stanno dentro la variabilità tra i semi: la riproduzione riesce, e tutti e due passano il cancello. Un
voto a maggioranza tra le previsioni salvate dei 40 modelli dava già il 58,76% (TED 0,681): una stima, un insieme solo
e non alla pari con un modello solo, che ha deciso il blocco 3. Nell’80% delle serie di prova la forma giusta è tra le
previsioni dei 40 modelli.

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
  deviazione standard; il riferimento può nominare un’altra configurazione, da cui quella dipende;
- **i risultati al sicuro:** ogni 10 allenamenti vanno sul ramo `risultati-gpu` di GitHub, da dove si leggono e si
  analizzano senza toccare il pod; alla fine il pod si mette in pausa da solo, se i risultati sono sul ramo o su un
  volume.

I blocchi, ciascuno deciso dai risultati del precedente: 1. WikiHan, 20 semi per modello (il cancello); 2. i banchi di
Stirps con gli iperparametri di WikiHan, 5 semi (la prima misura sui nostri dati); 3. gli insiemi e la ricerca a
fascio su WikiHan (qui sotto); 5. la riclassificazione con la previsione dei riflessi, venuta prima del blocco 4; 4.
il DPD e il latino, con gli iperparametri pubblicati per le lingue romanze; 6. l’indoeuropeo. Il codice nuovo si
scrive e si collauda su CPU; il pod si accende solo per i blocchi.

**Il blocco 3: insiemi e fascio** (`lavori/blocco3.txt`). Ogni allenamento salva i pesi del modello scelto
(`modello.pt`), che restano sul disco del pod e non vanno sul ramo. Un insieme decodifica con la media delle
probabilità dei suoi modelli a ogni passo (`python -m ricostruzione insieme`), in modo avido e con il fascio di Lu et
al. (ampiezza 5; le ipotesi finite escono dal fascio, vince la log-probabilità divisa per la lunghezza alla 0,9126, il
loro valore per WikiHan; la forma vuota solo se non c’è altro), e scrive anche le 5 candidate di ogni serie, per la
riclassificazione del blocco 5. Il blocco: 100 allenamenti nuovi per modello (semi 20–119) in 20 gruppi da 5, e per
ogni gruppo un insieme di 5 Transformer, uno di 5 GRU e uno dei 10 insieme, avidi e a fascio, più ogni modello da solo
con il fascio. Nella coda un insieme parte appena ci sono i pesi dei suoi membri, mentre gli altri allenamenti
continuano. Circa 7 ore su una RTX 4090.

**La regola della scelta, fissata prima dei risultati:** tra tutti i sistemi (modelli da soli, insiemi, avidi e a
fascio) vale quello con la media più alta dell’ACC di sviluppo sui suoi 20 gruppi (a pari merito la TED di sviluppo
più bassa); solo per quello si confronta la prova con lo stato dell’arte (`conf/stato_arte.json`: 57,26% ± 0,83 su 20
allenamenti) con il t di Welch (`ricostruzione/statistica.py`). Lo fa `riassumi`. Gli altri sistemi si riportano
tutti, ma non sono la proposta. Un insieme di 5 o 10 modelli non è alla pari con un modello solo con la
riclassificazione: nel confronto va detto.

**Com’è andato** (22 dicembre 2026, `rapporti/fase3.md`): 6 ore e 35 minuti, nessun fallimento. La regola sceglie
l’insieme di 5 Transformer e 5 GRU con il fascio: 58,93% ± 0,59 sulla prova (TED 0,678), contro il 57,26% ± 0,83 di
Lu et al. (TED 0,703), t di Welch 7,33, p = 1,6·10⁻⁸. Il GRU da solo con il fascio ridà il loro 54,88% (54,86% ± 1,14
su 100 semi); 5 modelli danno 3 punti, 10 di due architetture 4. La forma giusta è tra le 5 candidate del fascio
nell’85,6% delle serie.

**Il blocco 3b: il confronto alla pari** (`lavori/blocco3b.txt`; regole scritte il 22 dicembre 2026, prima dei
risultati). Dai pesi del blocco 3, senza allenamenti nuovi (se mancano i pesi di un membro, quell’insieme non parte):
un Transformer e un GRU insieme, il seme s di tutti e due (100 coppie, semi 20–119), e insiemi di 10 modelli dello
stesso tipo (10 gruppi per architettura), avidi e a fascio. Due domande: (a) a pari numero di modelli con Lu et al.
(2), la stessa regola sceglie sullo sviluppo tra la coppia avida e quella a fascio, e la sua prova si confronta con il
57,26% (t di Welch); (b) numero o diversità: i 10 dello stesso tipo accanto ai 5+5, a fascio 5, solo descrittivo. La
scelta del blocco 3 non cambia: dove `conf/stato_arte.json` elenca le gare, `riassumi` sceglie dentro ciascuna tra i
suoi sistemi (blocco 3: i sistemi del blocco 3; blocco 3b: la coppia), e un sistema fuori dalle gare resta solo nelle
tabelle.

**Com’è andato il 3b** (22 dicembre 2026, `rapporti/fase3.md`): 14 minuti di GPU, nessun fallimento. (a) La regola
sceglie la coppia a fascio: 56,89% ± 1,05 sulla prova (100 coppie), contro il 57,26% ± 0,83 di Lu et al.: −0,37
punti, t di Welch −1,73, p = 0,09. Con 2 modelli non superiamo il riferimento: il guadagno del blocco 3 viene dal
numero di modelli. (b) A 10 modelli, i 5+5 (58,93%) stanno sopra i 10 Transformer (58,30%) e i 10 GRU (57,99%):
conta più mescolare le due architetture che raddoppiare la stessa.

**Il blocco 5: la riclassificazione** (`lavori/blocco5.txt`; regole scritte il 22 dicembre 2026, prima dei risultati).
Il metodo di Lu, Wang, Mortensen (2024), rifatto dalla lettura del loro repository (`reranking_grid_search.py`,
`lib/rescoring.py`, `best_hparams/`; il codice non si copia):

- **il modello dei riflessi** (`conf/riflessi_jambu.json`): il Transformer di Arora et al. (2023), quello del loro
  57,26%, allenato al contrario, dalla protoforma con il segno della lingua in testa alla forma della figlia. Un modello
  per tutte le figlie, un esempio per figlia attestata, il lotto contato in serie (32); gli iperparametri sono i loro
  per WikiHan (dimensione 64, 4 teste, 4 strati per parte, la normalizzazione prima dei sottostrati, 361 epoche), e si
  sceglie sullo sviluppo con la distanza di edit più bassa. 20 semi (0–19). Il loro dà il 67,64% di forme esatte sulla
  prova: il nostro deve starci vicino (solo descrittivo, la variabilità non è pubblicata);
- **le candidate:** un fascio di 10 per ogni gruppo da riclassificare, dai pesi del blocco 3; per b candidate, le prime
  b. Lu et al. rifanno il fascio con ampiezza b: qui un fascio solo, più largo, e le sue prime b;
- **il punteggio** di una candidata c: quello normalizzato del fascio (log-probabilità / lunghezza^0,9126) più w × la
  quota di figlie attestate che il modello dei riflessi, partendo da c, ridà esatte con la decodifica avida. A pari
  punteggio vale la migliore del fascio;
- **b e w:** per ogni gruppo la griglia sullo sviluppo, b in {2, 4, 6, 8, 10} e w da 0,3 a 4,2 a passi di 0,3; vale
  l'esattezza più alta, a pari merito b e poi w più piccoli. Per il sistema, b è la media degli ottimi dei suoi gruppi,
  arrotondata con la metà in su, e w la loro media, come hanno fatto Lu et al. (per il loro modello b = 7 e w = 1,26):
  gli stessi b e w per tutti i gruppi, sullo sviluppo e sulla prova (`python -m ricostruzione concludi`). La prova non
  entra in nessuna scelta;
- **i sistemi**, ciascuno su 20 gruppi, il gruppo i con il modello dei riflessi del seme i: (1) il GRU con il fascio,
  semi 20–39, cioè Lu et al. rifatti (2 modelli); (2) l'insieme del blocco 3, 5 Transformer e 5 GRU (semi 20–119; 11
  modelli con quello dei riflessi); (3) la coppia Transformer + GRU, semi 20–39 (3 modelli);
- **le domande:** (a) il cancello della riclassificazione: il sistema (1) deve ridare il numero di Lu et al., cioè la
  sua media di prova non deve stare sotto 57,26 − 0,83 = 56,43%; se non lo ridà, (2) e (3) si riportano ma non contano
  come la loro riclassificazione. (b) La gara del blocco 5: tra (1), (2) e (3) la media più alta dell'ACC di
  sviluppo, e la sua prova contro il 57,26% con il t di Welch. (c) I confronti appaiati sugli stessi gruppi (t di
  Student per dati appaiati): (1) contro gli stessi GRU con il fascio di 5, e (2) contro l'insieme del blocco 3
  (58,93%), cioè se la riclassificazione aggiunge qualcosa all'insieme. Lo sviluppo dei sistemi riclassificati è
  ottimista, perché b e w vengono da lì: per questo la gara è solo tra riclassificati, e la domanda (c) si decide sulla
  prova.

La prima metà, sul pod, scrive per ogni candidata anche la log-probabilità delle forme vere secondo il modello dei
riflessi: serve per analisi successive, fuori da queste regole. Circa 2 ore di GPU.

**Com’è andato il blocco 5** (23 dicembre 2026, `rapporti/fase3.md`): un’ora e mezza di GPU, 1,43 dollari. (a) Il cancello è
passato: Lu et al. rifatti danno il 57,36% ± 0,79, contro il 57,26% ± 0,83 pubblicato. (b) La gara la vince l’insieme di
5 + 5 con i riflessi (b = 3, w = 0,765): 60,55% ± 0,55 sulla prova, TED 0,648, +3,29 punti sul 57,26% (t di Welch 14,78,
p = 4·10⁻¹⁶), con 11 modelli contro 2. (c) La riclassificazione aggiunge 1,62 punti all’insieme (t appaiato 9,12,
p = 2·10⁻⁸) e 2,42 al GRU da solo. La coppia con i riflessi, 3 modelli, fa il 59,03% ± 0,80, quanto i 10 modelli senza
riflessi.

**Il blocco 4: il DPD e il latino** (`lavori/blocco4.txt`, `blocco4b.txt`, `blocco4c.txt`; regole scritte il 23
dicembre 2026, prima dei risultati). Il DPD di Lu, Xie, Mortensen (ACL 2024) è il modello solo con il numero più alto
su WikiHan con gli stessi dati. Una rete impara insieme la ricostruzione e i riflessi, e un ponte tra le due fa
sentire alla ricostruzione se dalla sua protoforma si ridanno le figlie. Con la coerenza (ΠM) vede di ogni serie due
versioni disturbate, con le figlie in ordine casuale e a volte una in meno, e deve dare la stessa risposta. È rifatto
da zero in `ricostruzione/dpd.py`, per il solo caso con tutte le protoforme date: il loro repository,
[cmu-llab/dpd](https://github.com/cmu-llab/dpd), non ha una licenza, quindi si è letto e non copiato. Il numero dei
parametri è quello della loro tabella 22 per tutti gli 11 modelli provati, tranne le righe dell’embedding delle
lingue.

- **WikiHan, il cancello:** `conf/dpd_trans_pi.json`, il Transformer con il DPD e la coerenza, con i loro
  iperparametri, 20 semi (20–39). La media dell’ACC di prova, con la decodifica avida come la loro, non deve stare
  sotto 57,63 − 1,22 = 56,41% (la loro deviazione standard non è pubblicata: 1,22 è la più alta tra i sistemi di
  WikiHan). Se non passa, la coda non fa partire il DPD del latino, e si cerca l’errore.
- **WikiHan, un modello solo:** la proposta è una, senza scelte: il DPD con il fascio di 10, riclassificato con la sua
  stessa rete dei riflessi, b e w fissati come nel blocco 5. La sua prova si confronta con il 57,63% (un modello, gli
  stessi dati) e con il 58,58% ± 0,70 (due modelli, dati aumentati), con il t di Welch. Quattro insiemi di cinque DPD,
  solo descrittivi.
- **WikiHan, dentro l’insieme** (`blocco4c.txt`): un DPD in più nella coppia riclassificata del blocco 5 (59,03%), gli
  stessi semi, 20 gruppi: il t appaiato dice se aggiunge qualcosa. Cinque DPD in più nei primi 4 gruppi dell’insieme
  da 60,55%: solo descrittivo, 4 gruppi sono pochi.
- **Il latino, i modelli** (`latino`, divisione per famiglia: 1.830 serie di addestramento, 234 di sviluppo, 244 di
  prova). Sui nostri dati non ci sono numeri pubblicati: il punto di partenza è il GRU con gli iperparametri di
  WikiHan (`rapporti/fase2.md`: 33,61% ± 1,12 su 5 semi, che diventano 10). I modelli nuovi hanno gli iperparametri
  pubblicati per il latino dalle lingue romanze: il GRU di Lu, Wang, Mortensen (`lat_gru_lu`), e di Lu, Xie, Mortensen
  il GRU e il Transformer con la coerenza (`lat_gru_pi`, `lat_trans_pi`), con il DPD (`lat_gru_dpd`, `lat_trans_dpd`)
  e con tutti e due (`lat_gru_dpd_pi`, `lat_trans_dpd_pi`). Il loro banco ha 6.071 serie di addestramento e il nostro
  1.830: le epoche sono 3,32 volte le loro, così gli aggiornamenti sono altrettanti. Nessuna ricerca di iperparametri
  sui nostri dati.
- **Il latino, i sistemi:** diciannove, ciascuno su 10 gruppi (il gruppo i ha i modelli del seme i), con il fascio di
  10 e la normalizzazione per lunghezza che Lu et al. usano per le lingue romanze (0,7079): i sette modelli da soli; i
  quattro DPD riclassificati da sé; quattro insiemi con un modello per tipo (i tre senza DPD, gli stessi tre con il
  DPD, i quattro GRU, tutti e sette); gli stessi quattro insiemi riclassificati con un modello dei riflessi allenato a
  parte (`lat_riflessi`).
- **La scelta, sullo sviluppo:** la media più alta dell’ACC. Dei riclassificati, b e w vengono dallo sviluppo, e
  misurarli lì li favorirebbe: per loro vale lo sviluppo a metà incrociate, cioè le famiglie di parole divise in due
  metà e su ciascuna l’esattezza con b e w scelti sull’altra. Solo del sistema scelto si confronta la prova con il
  punto di partenza.
- **Il miglioramento conta** se passa due prove: il t di Welch tra gli allenamenti (p < 0,05), e l’intervallo al 95%
  della differenza riestraendo le famiglie di parole della prova (`python -m ricostruzione confronta`), che non deve
  comprendere lo zero. La prima dice che non dipende dai semi, la seconda che non dipende dalle 244 parole.
- **Altri due confronti sul latino,** appaiati sugli stessi semi: i tre modelli con il DPD contro gli stessi tre
  senza, e l’insieme di sette con la riclassificazione contro lo stesso senza. Il resto si riporta, ma non decide
  niente.

Sono 105 allenamenti, 158 insiemi (90 di un modello solo, per averne il fascio) e 128 riclassificazioni.

**Com’è andato il blocco 4** (23 dicembre 2026, `rapporti/fase4.md`): 12 ore su una RTX 3090, 3,15 dollari.

- *WikiHan, il cancello* è passato: il DPD rifatto dà il 58,75% ± 0,62, contro il 57,63% pubblicato.
- *Un modello solo:* il DPD riordinato dai suoi riflessi (b = 3, w = 0,975) fa il 59,82% ± 0,72 sulla prova, TED 0,661:
  +2,19 punti sul 57,63% (t di Welch 5,24, p = 2·10⁻⁴) e +1,24 sul 58,58% (t di Welch 5,52, p = 3·10⁻⁶).
- *Dentro l’insieme:* un DPD in più nella coppia riclassificata, 4 modelli, porta il 59,03% al 60,26% ± 0,54 (t appaiato
  6,77, p = 2·10⁻⁶), quasi quanto gli 11 modelli del blocco 5.
- *Il latino:* sullo sviluppo vince l’insieme di tutti e sette i modelli con i riflessi, e sulla prova fa il 38,20% ± 1,56
  contro il 33,61% ± 1,78 del punto di partenza. Il miglioramento conta: +4,59 punti, t di Welch 6,14 (p = 9·10⁻⁶), e
  riestraendo le famiglie l’intervallo va da +1,4 a +7,8.
- *Gli altri due confronti sul latino:* i tre modelli con il DPD non fanno meglio degli stessi tre senza (−0,78 punti,
  p = 0,42); la riclassificazione aggiunge 1,43 punti all’insieme di sette (t appaiato 3,66, p = 0,005).

**Il blocco 6a: riordinare con la probabilità delle figlie** (regole scritte il 24 dicembre 2026, prima di guardare la
prova; senza GPU, dai file già salvati). La riclassificazione dei blocchi 4 e 5 conta quante figlie il modello dei riflessi
ridà esatte da ciascuna candidata: una figlia sbagliata di un segmento vale zero. Il criterio nuovo usa quanto il modello
dei riflessi si aspetta le figlie vere: la loro log-probabilità divisa per i loro segmenti, come nel «canale rumoroso»
della traduzione automatica. Lo abbiamo scelto sullo sviluppo, a metà incrociate per famiglie: nei sei sistemi provati di
WikiHan e del latino fa da 0,7 a 2,2 punti più del vecchio.

- **Come si fissa:** candidate tra 2, 4, 6, 8, 10 e peso tra 0,25 e 8 (`GRIGLIA_PROBABILITA`), la media degli ottimi sullo
  sviluppo dei gruppi di ciascun sistema, come nel blocco 5. In coda al nome del sistema va «~p».
- **WikiHan, un modello solo:** il DPD riordinato dai suoi riflessi con il criterio nuovo contro lo stesso con il vecchio
  (59,82%), sugli stessi 20 gruppi, t appaiato; e contro il 57,63% ± 0,77 e il 58,58% ± 0,70 pubblicati, t di Welch.
- **Il latino:** il sistema scelto nel blocco 4 (38,20%), con il criterio nuovo contro il vecchio, sugli stessi 10 gruppi.
- **Gli altri** (i 2 modelli di Lu et al., i 4 del blocco 4, gli 11 del blocco 5) si riportano e non decidono niente.
- **Che cosa decide:** se i due confronti, WikiHan con un modello solo e latino, danno tutti e due un guadagno con
  p < 0,05, il criterio nuovo è quello dell’indoeuropeo; altrimenti resta il vecchio.

**Com’è andato il blocco 6a** (24 dicembre 2026, `rapporti/fase5.md`): il criterio nuovo passa tutti e due i confronti. Su
WikiHan il modello solo sale dal 59,82% al 61,10% ± 0,60 (+1,28 punti, t appaiato 7,16, p = 8·10⁻⁷): +3,47 sul 57,63% e
+2,52 sul 58,58%. Il latino sale dal 38,20% al 40,57% ± 1,74 (+2,38, t appaiato 3,46, p = 0,007). Gli altri salgono anche
loro: i 2 modelli di Lu et al. al 59,21%, i 4 del blocco 4 al 61,51%, gli 11 del blocco 5 al 61,26%.

**Il blocco 6: l’indoeuropeo** (`lavori/blocco6.txt` e `byt5`; regole scritte il 24 dicembre 2026, prima dei risultati).
Finora l’indoeuropeo aveva solo il primo giro del blocco 2: il 5,13% ± 3,27, con 750 serie di addestramento e 78 parole di
prova. Un terzo di quelle parole ha le figlie in un ramo solo, dove il metodo comparativo non ha niente da confrontare, e un
quarto ha i trattini tra i morfemi, che nessuna figlia può dire.

- **Il banco nuovo** (`pie`, `ricostruzione/indoeuropeo.py`, dallo stesso pacchetto dati): la prova sono le **654 parole
  indoeuropee attestate in almeno due rami**, in 508 famiglie. In ingresso solo lingue attestate, al massimo quattro per
  ramo, le più antiche prima. La protoforma è senza trattini e senza le parentesi dei segmenti facoltativi.
- **La prova è a rotazione:** 127 parole (il blocco D) servono sempre e solo alle scelte; le altre 527 sono divise in cinque
  pieghe per famiglie, e ciascuna fa da prova una volta, con modelli che non hanno visto né lei né le sue parenti. Il
  risultato di un sistema è quello sulle 527 parole insieme.
- **Niente copie:** Wiktionary ha spesso la stessa parola in due pagine con due notazioni (\*bʰr̥s-tí-s e \*bʰr̥stís). 125 parole
  di prova ne avevano una tra quelle di addestramento, e un modello le avrebbe imparate a memoria: ce ne siamo accorti
  preparando il blocco. Le forme uguali a meno dell’accento e di quale laringale stanno nella stessa piega, e le parole senza
  figlie che distano un segmento da una parola di prova sono fuori dal banco. Un test lo controlla.
- **I dati di addestramento** non sono più solo quelle serie: anche le altre parole indoeuropee (una figlia sola, le sole forme
  delle protolingue intermedie, o nessuna figlia, da cui si impara com’è fatta una parola indoeuropea), e 18.858 serie d’aiuto
  che ricostruiscono le protolingue intermedie (protogermanico, protoslavo, protoceltico, protoindoiranico…) dalle stesse
  lingue figlie. A ogni epoca se ne estrae una parte, e metà delle volte a una serie si toglie qualche figlia
  (`neurale.Campione`). Le serie latine restano fuori: le lingue romanze non sono tra le figlie dell’indoeuropeo.
- **Un numero pubblicato c’è, ma non si confronta:** Kalinowski e Malykh (Dialogue 2026) dichiarano il 21,6% di forme esatte con
  ByT5-base, un modello già allenato su testi del web, su 361 serie di un banco loro (IE-CoR, Wiktionary, Köbler,
  EtymologyDB), che non abbiamo trovato pubblicato. Dell’articolo abbiamo letto il riassunto e gli estratti. Il loro metodo si
  rifà sulle nostre pieghe (`ricostruzione/byt5.py`, `conf/byt5_base.json`). Un’avvertenza: i testi del web possono contenere
  le pagine di Wiktionary da cui vengono le risposte; i nostri modelli partono da zero.
- **I sistemi:** il *punto di partenza* è il GRU del blocco 2 (`gru_lu`) con la sua regola, le sole parole con almeno due
  figlie; tre tipi con tutti i dati, con gli iperparametri pubblicati (`pie_gru`, `pie_gru2`, `pie_trans`); il GRU senza le
  serie d’aiuto (`pie_gru_senza`); il modello dei riflessi (`pie_riflessi`). 5 semi per tipo e per piega, 150 allenamenti. ByT5
  con 2 semi.
- **La proposta è una, senza scelte:** un modello per tipo, il fascio di 10, le candidate riordinate con la probabilità delle
  figlie (il criterio del blocco 6a; candidate e peso dalla media degli ottimi su D, piega per piega): 4 modelli, 5 gruppi.
- **Le domande,** tutte sulle stesse 527 parole: (1) la principale, la proposta contro il punto di partenza; (2) la proposta
  contro ByT5; (3) il GRU con tutti i dati contro il punto di partenza, cioè quanto valgono i dati; (4) il GRU con e senza le
  serie d’aiuto; (5) la proposta con e senza i riflessi.
- **Le prove preliminari** (sulla CPU, un seme, solo le 127 parole di D) sono servite a due scelte, chiuse prima di accendere
  la GPU. I dati nuovi aiutano: lo stesso GRU passa dal 9,4% al 14,2%, il Transformer con tutti i dati fa il 17,3%, e i due
  insieme con il fascio il 21,3%, con la forma giusta tra le prime dieci nel 43%. E un embedding dei segmenti fatto di lettera
  più segni (`EmbeddingComposto`) non cambia niente di chiaro (15,7%, ma una distanza media un po’ peggiore): non si usa.
- **Un miglioramento conta** se passa due prove, come sul latino: tra i gruppi (p < 0,05: t appaiato se i semi sono gli stessi,
  altrimenti di Welch), e tra le famiglie di parole (l’intervallo al 95% riestraendole non comprende lo zero).
- **Solo descrittivi:** i quindici modelli insieme con i riflessi (un gruppo); l’esattezza per numero di rami; quella «lasca», a
  meno dell’accento e di quale laringale (il codice contava anche ḱ per k e ǵ per g: corretto il 24 dicembre, a blocco in
  corso, con `indoeuropeo.quasi`; il banco e i confronti non cambiano); le parole con un ramo solo; la prova con anche le protolingue intermedie in ingresso,
  che è l’uso vero in Stirps ma non è onesta come misura, perché quelle forme sono state ricostruite conoscendo già
  l’indoeuropeo; la sicurezza di ogni forma proposta.

**Com’è andato il blocco 6** (24 dicembre 2026, `rapporti/fase5.md`): la proposta fa il 22,50% ± 0,89 contro il 7,32% ± 0,22
del punto di partenza, +15,18 punti (t appaiato 41,6, p = 2·10⁻⁶; famiglie da +12,4 a +18,0): conta. ByT5-base fa il 14,80%
± 1,07, 7,70 punti sotto la proposta (t di Welch 9,0, p = 0,024; famiglie da +5,2 a +10,2): conta anche questo. I
dati nuovi, con lo stesso GRU, valgono +4,86 punti, e contano; le serie d’aiuto +0,83, e non contano; i riflessi +4,36, e
contano. La forma giusta è tra le prime dieci nel 43% delle serie, e la radice è giusta nel 76% (dove è nota e ha almeno due
consonanti). Con più rami attestati il risultato non sale, al contrario del latino.

**Su RunPod** (immagine PyTorch, meglio con un volume su `/workspace`: senza, con la pausa si perdono la copia del
repository, i pacchetti e i pesi dei modelli). Per spingere i risultati serve un token di GitHub con il permesso di
scrittura sul repository, scritto solo nel terminale del pod, mai in chat: quando git chiede utente e password, la
password è il token, e resta sul disco del pod (non nel repository).

```bash
git config --global credential.helper store
git clone -b ricerca-ricostruzione https://github.com/trosinogio/stirps.git /workspace/ricostruzione
cd /workspace/ricostruzione && tmux new -s gpu
bash scripts/runpod.sh      # scheda, volume, prova della spinta, risultati ripresi dal ramo, i blocchi, pausa
```

Senza nessuno al terminale e senza credenziali sul pod: il comando d’avvio del pod scrive ed esegue
`scripts/avvio_pod.sh`, che clona il ramo pubblico, lancia `runpod.sh` e consegna i risultati in un archivio servito
sulla porta 8000 (`/workspace/consegna`, con il registro dell’avvio `avvio.txt`). Da fuori, `scripts/segui_pod.sh
<pod>` ritira l’archivio ogni mezz’ora, lo spinge sul ramo e, quando il registro dice che ha finito, mette in pausa
il pod con l’API di RunPod; se nessuno lo fa, il pod si mette in pausa da solo un’ora dopo la fine.
`scripts/riprendi_pod.sh <pod>` riprende un pod in pausa e poi lo segue: il volume sta sulla macchina del pod, e se
lì non c’è una GPU libera riprova ogni 10 minuti. Se non si libera, le vie sono la migrazione su un’altra macchina
(dalla console di RunPod, che copia `/workspace` su un pod nuovo, con un altro identificativo) o l’avvio senza GPU
(`podResumeZeroGpu`), che serve solo a recuperare i file.

Un pod nuovo si crea con `scripts/crea_pod.py`: prende la prima scheda libera entro un prezzo (0,34 dollari l’ora), nella
nuvola «sicura» o in quella «community», riprova finché una si libera, e se il pod non parte davvero lo elimina e ne
prende un altro. Gli servono solo i risultati sul ramo, tranne quando un insieme usa pesi fatti su un altro pod (il blocco
4c): con `--pesi-da <vecchio>` lo script riaccende il vecchio senza scheda per qualche minuto, e quello consegna i suoi
pesi per HTTP con le loro impronte (`scripts/pesi.py`). Dove c’è, `runpod.sh` avvia NVIDIA MPS, così gli allenamenti
usano la scheda insieme e non a turno, e rifà la prova di velocità.

`runpod.sh` riprende prima i risultati già sul ramo `risultati-gpu`: i lavori fatti si saltano, e un allenamento fatto
ma senza i pesi si rifà solo se serve a un insieme ancora da fare. La prova di velocità vale per la scheda su cui è
stata fatta (con un’altra si rifà). `PAUSA=0` lascia il pod acceso alla fine, `PARALLELI=8` salta la prova di
velocità; il registro della coda è in `risultati/coda.txt`, la tabella in `risultati/riassunto.md`.

## Come si rifà

```bash
python -m ricostruzione costruisci --stirps ../stirps        # le serie dal pacchetto dati di Stirps
python -m ricostruzione wikihan --sorgente ../reranked-reconstruction   # WikiHan con la divisione ufficiale
python -m ricostruzione indoeuropeo --stirps ../stirps       # il banco indoeuropeo a rotazione («pie»)
pip install -r requirements.txt                              # PanPhon e LingRex, per FER e BCFS
python -m ricostruzione basi --rapporto rapporti/basi.md     # i modelli di base su tutti i banchi
python -m ricostruzione valuta --banco latino --divisione famiglia --previsioni previsioni.tsv
python -m ricostruzione allena --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json --semi 0-19
python -m ricostruzione insieme --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json,conf/gru_lu.json --semi 20-24 --fasci 1,5
python -m ricostruzione riassumi                             # media e deviazione standard, e la scelta sullo sviluppo
python -m ricostruzione confronta --banco latino --divisione famiglia --a lat_gru_dpd_x1:10 --b gru_lu   # sulle parole
python -m ricostruzione confronta --banco pie --divisione pieghe --a pie_gru --b gru_lu   # le cinque pieghe insieme
python -m ricostruzione coda --lavori lavori/blocco1.txt --paralleli 8 --ramo risultati-gpu   # la coda (su GPU)
python -m unittest discover -s test                          # il collaudo (i test dei modelli neurali vogliono PyTorch)
```

Un file di previsioni ha una riga per serie: la chiave, una tabulazione, i segmenti separati da spazi.

I risultati dei blocchi (misure, previsioni, candidate; non i pesi) stanno sul ramo `risultati-gpu`, e le analisi dei
rapporti in `analisi/`, che si lanciano su quella cartella:

```bash
git fetch origin risultati-gpu && git worktree add ../risultati-gpu origin/risultati-gpu
python analisi/verifica.py ../risultati-gpu/risultati       # il controllo indipendente: tutto dai file grezzi (vuole SciPy)
python analisi/verifica_pie.py ../risultati-gpu/risultati   # lo stesso controllo sull’indoeuropeo, dopo «concludi»
python analisi/latino_tardo.py ../risultati-gpu/risultati   # gli errori sul latino che sono forme del latino tardo
python analisi/affidabilita.py ../risultati-gpu/risultati wikihan/ufficiale 'dpd_trans_pi_x1+dpd_trans_pi'   # la sicurezza
python analisi/limiti.py radice ../risultati-gpu/risultati pie pie_gru   # che cosa l'esattezza non dice: scala, radice, rami, spia
python analisi/letture.py ../risultati-gpu/risultati pie_gru   # l'esattezza per quota di figlie non regolari
```

`analisi/limiti.py` misura, solo per descrivere, quello che l’esattezza non vede: quanto sale il conto ammettendo una
differenza alla volta, quante volte è giusta almeno la radice, come cambia il risultato con il numero di rami, e quali
figlie sono così lontane dalla forma attesa da andare lette a mano. Vuole il pacchetto dati di Stirps (`STIRPS=../stirps`).

## Il piano

1. **Dati, divisioni, misure, modelli di base.** Fatto il 16 dicembre 2026.
2. **I modelli di riferimento, rifatti da zero** (i repository di riferimento non hanno una licenza, quindi il loro
   codice non si copia): codificatore-decodificatore GRU (Meloni et al. 2021) e Transformer (Kim et al. 2023) in
   PyTorch, su CPU. Prima di ogni confronto devono ridare su WikiHan i numeri pubblicati, entro la loro variabilità:
   fatto il 21 dicembre 2026 (20 semi ciascuno sulla GPU).
3. **Oltre lo stato dell’arte:** insiemi di modelli e ricerca a fascio (blocchi 3 e 3b, fatti il 22 dicembre 2026:
   58,93% contro 57,26% con 10 modelli; con 2, 56,89%, una differenza non significativa), riclassificazione con la
   previsione dei riflessi (Lu et al. 2024; blocco 5, fatto il 23 dicembre 2026: 60,55%), il DPD di Lu, Xie, Mortensen
   (ACL 2024) su WikiHan e sul latino (blocco 4, fatto il 23 dicembre 2026: 59,82% con un modello solo, il latino dal
   33,61% al 38,20%), il riordino con la probabilità delle figlie (blocco 6a, fatto il 24 dicembre 2026: 61,10% e 40,57%).
   Resta l’aumento dei dati.
4. **L’indoeuropeo** (blocco 6, 24 dicembre 2026: dal 7,32% al 22,50%, e ByT5-base al 14,80%): l’accordo con le
   ricostruzioni di Wiktionary su parole mai viste; poi le ricostruzioni nuove proposte dal modello, ciascuna con la sua
   sicurezza, da guardare una per una.

## Licenze

Il codice è software libero con licenza GNU AGPL 3.0 o successiva (`LICENSE`), come Stirps; i dati derivati hanno la
licenza delle loro fonti: vedi `LICENZE.md`.
