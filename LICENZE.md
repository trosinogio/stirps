# Licenze

## Il codice

Tutto tranne `dati/`: software libero con licenza **GNU Affero General Public License, versione 3 o successiva**
(AGPL-3.0-or-later), il testo è in [`LICENSE`](LICENSE). Copyright © 2026 Giovanni Maria Trosino.

## I dati

| file | fonte | licenza |
|---|---|---|
| `dati/latino.tsv`, `dati/latino_ipa.tsv`, `dati/germanico.tsv`, `dati/slavo.tsv`, `dati/indoeuropeo.tsv`, `dati/pie.tsv`, `dati/letture_pie.tsv` | il pacchetto dati di Stirps (github.com/trosinogio/stirps, commit e impronte in `dati/manifesto.json`), che deriva da Wiktionary (Wikimedia Foundation) via Kaikki/wiktextract | **CC BY-SA 4.0**: chi li riusa cita Stirps e Wiktionary e condivide allo stesso modo. In `letture_pie.tsv` i codici e i motivi sono letture automatiche di Claude, le note sono citazioni di Wiktionary |
| `dati/wikihan.tsv` | WikiHan: Kalvin Chang, Chenxuan Cui, Youngmin Kim, David R. Mortensen, *WikiHan: A New Comparative Dataset for Chinese Languages*, COLING 2022 (github.com/cmu-llab/wikihan), dati di Wiktionary; divisione e segmentazione dei file di github.com/cmu-llab/reranked-reconstruction (Liang Lu, Jingzhi Wang, David R. Mortensen, LREC-COLING 2024), commit 9b6e182 | **CC0 1.0** (WikiHan) |

## Le dipendenze

PanPhon (MIT) e LingRex (MIT), per le misure FER e BCFS. Solo per il confronto del blocco 6: transformers (Apache 2.0) e i pesi
di ByT5-base (Google, Apache 2.0), che si scaricano sul pod e non stanno nel repository.
