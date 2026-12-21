#!/usr/bin/env bash
# Il comando d'avvio di un pod creato con l'API di RunPod (dockerStartCmd: bash -c "<questo file>"): nessuno deve
# scrivere niente nel terminale del pod. Il pod riceve il token di GitHub dalla variabile GITHUB_TOKEN, che il pod
# prende da un segreto di RunPod ({{ RUNPOD_SECRET_github_token }}): il token non passa mai dalla chat né da qui.
# In sottofondo: le credenziali, la copia del repository (o il suo aggiornamento, se il volume l'ha tenuta) e
# scripts/runpod.sh, che spinge i risultati sul ramo e alla fine mette in pausa il pod. Se qualcosa si ferma prima,
# il pod va in pausa lo stesso. In primo piano resta l'avvio normale dell'immagine (/start.sh: SSH e terminale web),
# così dal pod si può ancora guardare dentro.
(
  set -u
  ferma() { echo "== $1: il pod va in pausa"; runpodctl stop pod "$RUNPOD_POD_ID"; }
  if [ -z "${GITHUB_TOKEN:-}" ]; then ferma "manca GITHUB_TOKEN (il segreto github_token di RunPod)"; exit 1; fi
  git config --global credential.helper store
  printf 'https://trosinogio:%s@github.com\n' "$GITHUB_TOKEN" > ~/.git-credentials && chmod 600 ~/.git-credentials
  mkdir -p /workspace && cd /workspace || exit 1
  if [ -d ricostruzione/.git ]; then
    git -C ricostruzione pull -q || { ferma "aggiornamento del repository non riuscito"; exit 1; }
  else
    git clone -q -b ricerca-ricostruzione https://github.com/trosinogio/stirps.git ricostruzione \
      || { ferma "copia del repository non riuscita (il token?)"; exit 1; }
  fi
  cd ricostruzione && bash scripts/runpod.sh
  ferma "runpod.sh finito (uscita $?)"
) > /workspace/avvio.txt 2>&1 &
if [ -x /start.sh ]; then exec /start.sh; else exec sleep infinity; fi
