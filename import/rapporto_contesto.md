# L’analisi di un testo nel contesto: le misure (16 dicembre 2026)

Le misure di `import/apprendi_contesto.py` sulla copia locale del database con il pacchetto della pull request 51,
più `dati/forme_it.tsv.gz` di questo ramo. Si rifanno così:

```bash
python3 import/apprendi_contesto.py allena postgres://…/copia --rapporto rapporto.md   # allenamento, prova, soglia: scrive il modello
python3 import/apprendi_contesto.py misura postgres://…/copia                        # l'analisi del database, con il modello scritto
```

Il modello allenato su MarkIT e TWITTIRO supera la soglia sull’omografo giusto (decisione di Giovanni del 16 dicembre
2026) ed è in `lib/modelli/contesto-it.json.gz`: la pagina «Analizza un testo» lo usa.

## L’insieme di prova

Le frasi annotate dei treebank Universal Dependencies italiani, fissati al rilascio r2.19, con la divisione di UD
(train, dev, test). Ogni parola ha la sua parte del discorso e il suo lemma; una parola composta (*della* = *di* + *il*)
resta una parola, con le etichette delle parti (ADP+DET). Le misure dell’analisi sono sulle parti di prova (test), che
l’etichettatore non vede mai.

| treebank | testi | licenza | uso |
|---|---|---|---|
| MarkIT | temi di studenti, costruzioni marcate | CC BY 4.0 | allenamento e prova |
| TWITTIRO | tweet ironici | CC BY-SA 4.0 | allenamento e prova |
| Valico | testi di apprendenti (solo test) | CC BY-SA 4.0 | prova |
| ISDT, VIT | giornali, leggi, narrativa, Wikipedia | CC BY-NC-SA 3.0 | solo misura |
| ParTUT, PoSTWITA | testi giuridici e tradotti; tweet politici | CC BY-NC-SA 4.0 | solo misura |
| Old | Dante, Boccaccio, Villani | CC BY-SA 4.0 | non usato: nell’allenamento non aiuta (93,4% invece di 93,3% su MarkIT) |

## Che cosa si misura

Per ogni parola del testo di prova, la quota del suo peso che l’analisi dà:

- **lemma giusto**: a una voce con il lemma di UD (per gli articoli *il* vale anche *la*, *i*, *gli*…, per *ed* vale *e*);
- **omografo giusto**: alla voce giusta, cioè una voce del lemma giusto con una parte del discorso compatibile con quella
  di UD (`pos_compatibile()`); se il lemma non ne ha una compatibile (una voce di Wiktionary porta una sola parte del
  discorso: *uno* «num.», *come* «avv.»), tutte le sue voci;
- **senza origine**: la parte del peso che `analizza_testo()` mette «senza origine», sulle parole riconosciute.

Le configurazioni:

- **oggi**: `analizza_testo()` e `forma_lemma` del pacchetto;
- **regola 1**: una voce senza etimologia accolta non conta quando un altro omografo della forma ce l’ha;
- **regola 1 e forme**: in più, le forme verbali che sono anche lemmi (`forme_frequenti.py` di questo ramo);
- **+ modello compatibile**: in più, la parte del discorso dall’etichettatore allenato su MarkIT e TWITTIRO;
- **+ modello non commerciale**: allenato anche su ISDT, VIT, ParTUT e PoSTWITA (licenze NC: solo per misurare);
- **tetto**: con l’etichetta di UD, come farebbe un etichettatore perfetto.

**Omografo giusto**

| prova | parole | oggi | regola 1 | regola 1 e forme | + modello compatibile | + modello non commerciale | tetto: etichetta d’oro |
|---|---|---|---|---|---|---|---|
| MarkIT | 8662 | 73,8% | 76,5% | 77,0% | 91,5% | 91,9% | 93,6% |
| TWITTIRO | 2150 | 66,6% | 69,3% | 71,2% | 86,7% | 87,5% | 88,3% |
| Valico | 5698 | 61,2% | 64,1% | 72,5% | 86,2% | 86,7% | 87,8% |
| ISDT | 8358 | 71,4% | 74,3% | 74,6% | 90,2% | 91,4% | 92,3% |
| VIT | 21057 | 70,8% | 73,7% | 74,7% | 89,8% | 90,7% | 91,8% |
| ParTUT | 3001 | 73,1% | 75,7% | 75,0% | 91,1% | 92,5% | 93,1% |
| PoSTWITA | 9307 | 67,6% | 70,3% | 70,5% | 86,0% | 86,8% | 87,7% |

**Lemma giusto**

| prova | parole | oggi | regola 1 | regola 1 e forme | + modello compatibile | + modello non commerciale | tetto: etichetta d’oro |
|---|---|---|---|---|---|---|---|
| MarkIT | 8662 | 88,5% | 88,9% | 89,5% | 93,5% | 93,9% | 94,1% |
| TWITTIRO | 2150 | 81,3% | 81,8% | 83,7% | 88,9% | 89,3% | 89,6% |
| Valico | 5698 | 74,1% | 74,3% | 82,5% | 86,9% | 87,3% | 87,8% |
| ISDT | 8358 | 86,8% | 87,2% | 87,6% | 92,1% | 92,9% | 93,3% |
| VIT | 21057 | 85,9% | 86,3% | 87,3% | 91,8% | 92,5% | 93,0% |
| ParTUT | 3001 | 87,2% | 87,9% | 87,1% | 92,7% | 93,6% | 94,0% |
| PoSTWITA | 9307 | 81,4% | 81,9% | 82,2% | 87,8% | 88,3% | 88,8% |

**Senza origine**

| prova | parole | oggi | regola 1 | regola 1 e forme | + modello compatibile | + modello non commerciale | tetto: etichetta d’oro |
|---|---|---|---|---|---|---|---|
| MarkIT | 8662 | 8,9% | 2,5% | 1,9% | 2,6% | 2,6% | 2,6% |
| TWITTIRO | 2150 | 10,9% | 4,6% | 3,2% | 3,5% | 3,5% | 3,7% |
| Valico | 5698 | 11,6% | 5,0% | 2,0% | 2,1% | 2,1% | 2,4% |
| ISDT | 8358 | 8,8% | 3,2% | 2,1% | 2,5% | 2,4% | 2,4% |
| VIT | 21057 | 9,5% | 3,5% | 2,5% | 2,9% | 2,9% | 2,9% |
| ParTUT | 3001 | 8,4% | 2,9% | 1,9% | 2,1% | 2,1% | 2,1% |
| PoSTWITA | 9307 | 10,3% | 3,8% | 2,9% | 3,5% | 3,6% | 3,6% |
Sulle 300 forme più frequenti del lessico di frequenza (`dati/frequenze_it.tsv.gz`), pesate per frequenza, la parte
senza origine è 13,5% oggi, 3,9% con la regola 1, 2,1% con la regola 1 e le forme nuove; restano *ci*² «us», le
interiezioni (*oh*, *beh*, *ehi*) e *cosare* (perché *cosa* è una voce del seme pilota in bozza, che senza anteprima
non si vede).

Con il contesto la parte senza origine cresce di qualche decimo: la voce giusta, a volte, è quella che non ha ancora
un’etimologia, e senza contesto metà del suo peso andava a un omografo che ce l’ha (*e* congiunzione e la lettera *e*).
Il lemma di UD delle forme eufoniche (*ed*, *ad*, *od*) vale come *e*, *a*, *o*: l’analisi le conta così.

## L’etichettatore

Un modello di Markov nascosto con trigrammi di etichette e un modello dei suffissi (lo schema di TnT, Brants 2000),
riproducibile: due allenamenti con PYTHONHASHSEED diversi danno lo stesso file, byte per byte (il file compresso non
porta la data), e i pareggi vanno all’etichetta con l’indice più basso. La **classe** è quella che sceglie l’omografo
(`pos_compatibile()`): ausiliare e verbo, articolo e pronome, nome comune e proprio sono la stessa classe.

Allenamento: MarkIT (CC BY 4.0), TWITTIRO (CC BY-SA 4.0), 1749 frasi, 41412 parole; 24 etichette; λ = 0.184, 0.256, 0.560.

| prova | parole | etichetta giusta | classe giusta | tutti i segni | sconosciute | etichetta giusta delle sconosciute |
|---|---|---|---|---|---|---|
| MarkIT dev | 8774 | 91,2% | 93,4% | 92,0% | 1035 | 74,6% |
| MarkIT test | 8662 | 90,7% | 93,3% | 91,6% | 1009 | 71,7% |
| TWITTIRO dev | 2140 | 87,4% | 91,1% | 89,1% | 356 | 60,7% |
| TWITTIRO test | 2150 | 86,5% | 90,5% | 89,0% | 352 | 57,7% |
| Valico test | 5698 | 87,4% | 91,7% | 88,9% | 1097 | 64,1% |
| ISDT dev | 9512 | 87,0% | 90,3% | 88,7% | 2412 | 67,6% |
| ISDT test | 8358 | 87,7% | 90,7% | 89,2% | 2091 | 69,0% |
| VIT dev | 22908 | 86,8% | 88,7% | 87,9% | 5636 | 69,8% |
| VIT test | 21057 | 87,0% | 90,4% | 88,8% | 4701 | 66,1% |
| ParTUT dev | 2407 | 87,9% | 90,7% | 89,3% | 584 | 69,2% |
| ParTUT test | 3001 | 89,9% | 91,5% | 90,7% | 672 | 71,6% |
| PoSTWITA dev | 8997 | 85,2% | 89,1% | 86,6% | 1667 | 56,0% |
| PoSTWITA test | 9307 | 86,8% | 90,5% | 87,6% | 1563 | 58,7% |

Sulla prova tenuta da parte dei treebank di allenamento la classe giusta è 92,8% (fino al 16 dicembre 2026 la soglia era 95,0% sulla classe). Su tutte le prove (test) l’etichetta giusta è 87,8% di 58233 parole.

La soglia, sull’omografo giusto (almeno 10 punti sopra l’analisi senza contesto, al più 2,5 punti sotto le etichette d’oro), sulla parte di prova di ciascun treebank di allenamento:

| prova | parole | senza contesto | con il modello | etichette d’oro | supera la soglia |
|---|---|---|---|---|---|
| MarkIT test | 8662 | 77,0% | 91,5% | 93,6% | sì |
| TWITTIRO test | 2150 | 71,2% | 86,7% | 88,3% | sì |

Il modello supera la soglia e si scrive in lib/modelli/contesto-it.json.gz.

La soglia vale sull’omografo giusto, perché è quello che l’analisi deve indovinare: la classe sbagliata pesa poco quando
non cambia la voce (un ausiliare preso per un verbo resta *essere*). Si misura sul database, sulla parte di prova di
ciascun treebank di allenamento, che l’etichettatore non vede mai; il file del modello porta le misure con cui l’ha
superata (`misura`), e `lib/modello-contesto.ts` lo usa solo se dice di averla superata.

Con tutti i treebank, compresi quelli non commerciali (649 mila parole), la classe giusta è 95,5% su MarkIT, 96,8% su
ISDT, 95,5% su VIT, 94,6% su TWITTIRO, 94,0% su Valico, e l’omografo giusto guadagna circa un punto (ISDT 91,4% invece
di 90,2%): un modello derivato da dati non commerciali non si può distribuire con la CC BY-SA, e non si scrive.

Le classi del dizionario per le parole che il modello non ha visto (`classi_forme()`, «modello e dizionario» in
`misura`) alzano la classe giusta di uno o due punti, ma l’omografo giusto di 0,1: l’app non le chiede.

Il modello pesa 411 KB compresso (1,9 MB in JSON), e lo accompagnano le frasi di prova per la parità tra Python e
TypeScript (`lib/modelli/contesto-it.prova.json.gz`, 24 KB: `scripts/collauda-contesto.mjs`, nel collaudo, 0 frasi
diverse su 200). Con `next build` e `next start` in locale la route risponde in 0,16 s alla prima richiesta (con la
lettura e la decompressione del modello) e in 0,22 s a un testo di 20.000 caratteri; il file del modello va con la
funzione (`outputFileTracingIncludes`).

## Il senso

Con l’etichetta di UD restano più voci per il 12,6% delle parole, e omografi dello stesso lemma per il 3,5%: quasi
tutti articolo e clitico (*le*, *gli*: due voci «pron.» che vengono entrambe dal latino *ille*), poi *chi*, *terra*,
*trovare*. Sull’origine il senso cambierebbe pochissimo, e per l’italiano non c’è un insieme annotato per senso con una
licenza compatibile: non si fa.
