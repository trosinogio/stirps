#!/usr/bin/env bash
# Il comando d'avvio di un pod creato con l'API di RunPod: nessuno deve scrivere niente nel terminale del pod.
# In sottofondo: la copia del repository (pubblico: senza credenziali) o il suo aggiornamento, se il volume l'ha
# tenuta, e scripts/runpod.sh. I risultati:
#   - se c'è GITHUB_TOKEN (un segreto di RunPod: {{ RUNPOD_SECRET_github_token }}), il pod li spinge sul ramo da sé;
#   - altrimenti vanno nell'archivio /workspace/consegna/risultati.tgz, servito sulla porta 8000 (il proxy HTTP di
#     RunPod: https://<id del pod>-8000.proxy.runpod.net/risultati.tgz) e ritirato da fuori con
#     python -m ricostruzione ritira, che lo spinge sul ramo e poi mette in pausa il pod. La cartella servita contiene
#     solo l'archivio e il registro dell'avvio: niente pesi, niente credenziali.
# Se qualcosa si ferma prima, il pod va in pausa lo stesso. In primo piano resta l'avvio normale dell'immagine
# (/start.sh: SSH e terminale web), così dal pod si può ancora guardare dentro.
mkdir -p /workspace/consegna
(
  set -u
  ferma() { echo "== $1: il pod va in pausa"; cp /workspace/avvio.txt /workspace/consegna/ 2>/dev/null; sleep 600; runpodctl stop pod "$RUNPOD_POD_ID"; }
  if [ -n "${GITHUB_TOKEN:-}" ] && [ "${GITHUB_TOKEN#\{\{}" = "$GITHUB_TOKEN" ]; then
    git config --global credential.helper store
    printf 'https://trosinogio:%s@github.com\n' "$GITHUB_TOKEN" > ~/.git-credentials && chmod 600 ~/.git-credentials
  fi
  cd /workspace || exit 1
  if [ -d ricostruzione/.git ]; then
    git -C ricostruzione pull -q || { ferma "aggiornamento del repository non riuscito"; exit 1; }
  else
    git clone -q -b ricerca-ricostruzione https://github.com/trosinogio/stirps.git ricostruzione \
      || { ferma "copia del repository non riuscita"; exit 1; }
  fi
  cd ricostruzione && CONSEGNA=/workspace/consegna bash scripts/runpod.sh
  ferma "runpod.sh finito (uscita $?)"
) > /workspace/avvio.txt 2>&1 &
(cd /workspace/consegna && exec python3 -m http.server 8000 > /dev/null 2>&1) &
if [ -x /start.sh ]; then exec /start.sh; else exec sleep infinity; fi
