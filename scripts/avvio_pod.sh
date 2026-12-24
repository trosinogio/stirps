#!/usr/bin/env bash
# Il comando d'avvio di un pod creato con l'API di RunPod: nessuno deve scrivere niente nel terminale del pod.
# In sottofondo: la copia del repository (pubblico: senza credenziali) o il suo aggiornamento, se il volume l'ha
# tenuta, e scripts/runpod.sh. I risultati:
#   - se c'è GITHUB_TOKEN (un segreto di RunPod: {{ RUNPOD_SECRET_github_token }}), il pod li spinge sul ramo da sé;
#   - altrimenti vanno nell'archivio /workspace/consegna/risultati.tgz, ritirato da fuori con
#     python -m ricostruzione ritira, che lo spinge sul ramo e poi mette in pausa il pod.
# La cartella /workspace/consegna è servita sulla porta 8000 (il proxy HTTP di RunPod:
# https://<id del pod>-8000.proxy.runpod.net/): l'archivio e il registro dell'avvio (avvio.txt), che si legge da fuori
# in ogni momento. Niente pesi, niente credenziali.
# Se qualcosa si ferma prima, il pod va in pausa lo stesso, dopo 10 minuti (per leggere il registro). In primo piano
# resta sleep infinity: il contenitore non si chiude se si chiude l'avvio dell'immagine (/start.sh, in sottofondo).
mkdir -p /workspace/consegna
REGISTRO=/workspace/consegna/avvio.txt
echo "avvio del pod: $(date -u)" >> "$REGISTRO"
(cd /workspace/consegna && exec python3 -m http.server 8000 > /dev/null 2>&1) &
(
  set -u
  ferma() { echo "== $1: il pod va in pausa tra 10 minuti"; sleep 600; runpodctl stop pod "$RUNPOD_POD_ID"; }
  if [ -n "${GITHUB_TOKEN:-}" ] && [ "${GITHUB_TOKEN#\{\{}" = "$GITHUB_TOKEN" ]; then
    git config --global credential.helper store
    printf 'https://trosinogio:%s@github.com\n' "$GITHUB_TOKEN" > ~/.git-credentials && chmod 600 ~/.git-credentials
  fi
  cd /workspace || exit 1
  if [ -d ricostruzione/.git ]; then
    git -C ricostruzione pull -q --ff-only || { ferma "aggiornamento del repository non riuscito"; exit 1; }
  else
    # solo l'ultima versione di questo ramo: con tutta la storia di Stirps il repository pesa 8 GB, da 6 a 20 minuti
    git clone -q --depth 1 --single-branch -b ricerca-ricostruzione https://github.com/trosinogio/stirps.git ricostruzione \
      || { ferma "copia del repository non riuscita"; exit 1; }
  fi
  echo "repository: $(git -C ricostruzione log --oneline -1)"
  cd ricostruzione && CONSEGNA=/workspace/consegna bash scripts/runpod.sh
  ferma "runpod.sh finito (uscita $?)"
) >> "$REGISTRO" 2>&1 &
if [ -x /start.sh ]; then (/start.sh > /workspace/start.txt 2>&1 &); fi
exec sleep infinity
