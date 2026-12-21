#!/usr/bin/env bash
# Segue da fuori un pod avviato con scripts/avvio_pod.sh senza credenziali per GitHub: ogni OGNI secondi (1800) ritira
# l'archivio dei risultati dal suo indirizzo HTTP e lo spinge sul ramo; quando il registro dell'avvio dice che
# runpod.sh ha finito, ritira l'ultimo archivio e mette in pausa il pod (API GraphQL di RunPod, con la chiave salvata
# come segreto di rete per api.runpod.io). Esce dopo MASSIMO secondi (7000), dicendo a che punto è il pod.
#
#   scripts/segui_pod.sh <id del pod>          # REMOTO=stirps PYTHON=.../python, se servono
set -u
POD=$1
OGNI=${OGNI:-1800}
MASSIMO=${MASSIMO:-7000}
RAMO=${RAMO_RISULTATI:-risultati-gpu}
REMOTO=${REMOTO:-origin}
PYTHON=${PYTHON:-python}
URL="https://$POD-8000.proxy.runpod.net"
cd "$(dirname "$0")/.."
REGISTRO=$(mktemp)
fine=$((SECONDS + MASSIMO))
while :; do
  finito=0
  if curl -sS -m 60 -o "$REGISTRO" "$URL/avvio.txt"; then
    grep -q "^== finito" "$REGISTRO" && finito=1
  else
    echo "il registro dell'avvio non risponde"
  fi
  "$PYTHON" -m ricostruzione ritira --da "$URL/risultati.tgz" --ramo "$RAMO" --remoto "$REMOTO" || echo "ritiro non riuscito"
  if [ "$finito" = 1 ]; then
    curl -sS -m 60 -H 'Content-Type: application/json' https://api.runpod.io/graphql \
      -d "{\"query\":\"mutation { podStop(input: {podId: \\\"$POD\\\"}) { id desiredStatus } }\"}"
    echo; echo "finito: risultati sul ramo $RAMO, pod $POD in pausa"
    exit 0
  fi
  if [ $SECONDS -gt $fine ]; then
    echo "ancora in corso: $(grep -c ' in coda, ' "$REGISTRO") lavori finiti; ultima riga: $(tail -n 1 "$REGISTRO")"
    exit 0
  fi
  sleep "$OGNI"
done
