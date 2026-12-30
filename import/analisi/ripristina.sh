#!/usr/bin/env bash
# Ripristina il laboratorio dell'analizzatore di testi dalla copia che sta in questa cartella (vedi LEGGIMI.md).
#
#   bash import/analisi/ripristina.sh CARTELLA            i file della copia, controllati uno per uno (pochi secondi)
#   bash import/analisi/ripristina.sh CARTELLA fonti      anche i testi e il modello di partenza: 1,3 GB dalla rete
#   bash import/analisi/ripristina.sh CARTELLA prepara    anche ciò che se ne ricava senza allenare niente (mezz'ora)
#
# Ogni passo salta ciò che c'è già: se si ferma, si rilancia lo stesso comando. L'allenamento viene dopo, a mano.
set -euo pipefail
{   # le graffe: bash legge tutto il file prima di cominciare, e una modifica durante la mezz’ora non lo confonde
qui=$(cd "$(dirname "$0")" && pwd); stirps=$(cd "$qui/../.." && pwd)
dest=${1:?"uso: ripristina.sh CARTELLA [fonti|prepara]"}; fino=${2:-copia}
case "$fino" in copia|fonti|prepara) ;; *) echo "passo sconosciuto: $fino (fonti o prepara)"; exit 1 ;; esac
mkdir -p "$dest"; dest=$(cd "$dest" && pwd)
case "$dest$stirps" in *[[:space:]\#\&]*) echo "servono percorsi senza spazi e senza # o &: $dest, $stirps"; exit 1 ;; esac
case "$dest/" in "$stirps"/*) echo "$dest è dentro il repository: scegli una cartella fuori"; exit 1 ;; esac
[ "$fino" = copia ] || python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || { echo "serve Python 3.12 o più recente"; exit 1; }
FORME=026afa8fdf9e9c870fe28b06a0ac283fde010017

if [ ! -e "$dest/.ripristinato" ]; then
  if [ -n "$(ls -A "$dest")" ] && [ ! -e "$dest/IMPRONTE.sha256" ]; then echo "$dest non è vuota: scegline una nuova"; exit 1; fi
  (cd "$qui" && sha256sum -c --quiet laboratorio.sha256)
  tar -xJf "$qui/laboratorio.tar.xz" -C "$dest" --strip-components=1
  (cd "$dest" && sha256sum -c --quiet IMPRONTE.sha256)
  # nella copia i percorsi della macchina sono segnaposto
  grep -rlIZ '@LABORATORIO@\|@STIRPS@' "$dest" | xargs -0 sed -i "s#@LABORATORIO@#$dest#g; s#@STIRPS@#$stirps#g"
  # le forme di Wiktionary stanno nel repository, sul ramo di servizio misure-forme
  for f in forme.tsv.gz forme_analisi.tsv.gz; do
    git -C "$stirps" cat-file -e "$FORME:$f" 2>/dev/null || git -C "$stirps" fetch -q origin "$FORME"
    git -C "$stirps" show "$FORME:$f" > "$dest/analisi/$f"
  done
  touch "$dest/.ripristinato"
fi
echo "la copia è in $dest: $(wc -l < "$dest/IMPRONTE.sha256") file"
[ "$fino" = copia ] && exit 0

tail -n +2 "$dest/FONTI.tsv" | while IFS=$'\t' read -r file indirizzo impronta _ _; do
  p="$dest/$file"; mkdir -p "$(dirname "$p")"
  if [ -s "$p" ] && echo "$impronta  $p" | sha256sum -c --status; then continue; fi
  echo "scarico $file"; curl -sSfL --retry 3 -o "$p" "$indirizzo"
  echo "$impronta  $p" | sha256sum -c --quiet || { echo "$file è cambiato da allora: $indirizzo"; exit 1; }
done
mb="$dest/analisi/mbert/mb"
[ -s "$mb/vocab.txt" ] || { mkdir -p "$mb"; tar -xzf "$dest/analisi/mbert/mbert.tar.gz" -C "$mb" --strip-components=1; }
echo "le fonti ci sono tutte"
[ "$fino" = fonti ] && exit 0

cd "$dest/analisi/lavoro"; export PYTHONDONTWRITEBYTECODE=1; dati="$dest/analisi/dati"; py="$dest/analisi/venv/bin/python"
[ -e "$dest/analisi/venv/.pronto" ] || { python3 -m venv "$dest/analisi/venv"; "$py" -m pip install -q -r "$dest/requisiti.txt"; touch "$dest/analisi/venv/.pronto"; }
passo() {   # passo NOME comando…: una volta sola, e non resta segnato se il comando fallisce
  local nome=$1; shift; [ -e "$dati/.fatto-$nome" ] && return 0
  local t=$SECONDS; echo "== $nome"; "$@" > "$dati/$nome.log" 2>&1 || { tail -5 "$dati/$nome.log"; exit 1; }
  touch "$dati/.fatto-$nome"; echo "   $((SECONDS - t)) s"
}
passo testo_wiki "$py" testo_wiki.py ../wiki ../dati                    # le frasi di Wikipedia
passo corpus "$py" corpus.py                                            # divise in parole
passo lemmi "$py" lemmi.py                                              # i lemmi italiani del pacchetto dati/
passo dati_ud "$py" dati_ud.py                                          # i treebank in una sola forma
passo forme "$py" forme.py                                              # il dizionario delle forme, contate sui treebank
passo tratti "$py" tratti.py                                            # con i tratti di ogni forma
passo grammatica "$py" vettori.py grammatica 1 3 100 3 8                # i vettori delle parole
passo corpus_lemmi "$py" corpus_lemmi.py
passo argomento "$py" vettori2.py argomento 1 8 100 3 8 lem             # e dei lemmi
echo "pronto per l'allenamento: LEGGIMI.md, «Riprendere»"
exit 0
}
