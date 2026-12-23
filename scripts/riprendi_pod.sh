#!/usr/bin/env bash
# Riprende un pod in pausa (API GraphQL di RunPod, con la chiave salvata come segreto di rete per api.runpod.io) e poi
# lo segue con segui_pod.sh. Il volume di un pod sta sulla sua macchina: se lì non c'è una GPU libera («There are not
# enough free GPUs on the host machine»), riprova ogni RIPROVA secondi (600) per al massimo ATTESA secondi (5400), poi
# si ferma e lo dice. In tutto resta sotto TOTALE secondi (7000): segui_pod.sh ha il tempo che avanza.
#
#   scripts/riprendi_pod.sh <id del pod>      # REMOTO, PYTHON, OGNI (300) e RAMO_RISULTATI vanno a segui_pod.sh
#   SENZA_SCHEDA=1 scripts/riprendi_pod.sh <id del pod>    # solo per consegnare i pesi (scripts/pesi.py): non si segue
set -u
POD=$1
RIPROVA=${RIPROVA:-600}
ATTESA=${ATTESA:-5400}
TOTALE=${TOTALE:-7000}
cd "$(dirname "$0")/.."
graphql() { curl -sS -m 90 -H 'Content-Type: application/json' https://api.runpod.io/graphql -d "{\"query\":\"$1\"}"; }
if [ "${SENZA_SCHEDA:-0}" = 1 ]; then
  graphql "mutation { podResumeZeroGpu(input: {podId: \\\"$POD\\\"}) { id desiredStatus costPerHr } }"; echo
  exit 0
fi
while :; do
  r=$(graphql "mutation { podResume(input: {podId: \\\"$POD\\\", gpuCount: 1}) { id desiredStatus } }")
  stato=$(graphql "query { pod(input: {podId: \\\"$POD\\\"}) { desiredStatus } }")
  if printf '%s' "$stato" | grep -q '"desiredStatus":"RUNNING"'; then
    echo "$(date -u '+%F %T') pod $POD ripreso"
    break
  fi
  echo "$(date -u '+%F %T') non riparte: $(printf '%s' "$r" | head -c 200)"
  if [ $((SECONDS + RIPROVA)) -gt "$ATTESA" ]; then
    echo "nessuna GPU libera sulla macchina del pod per $ATTESA secondi: mi fermo"; exit 1
  fi
  sleep "$RIPROVA"
done
OGNI=${OGNI:-300} MASSIMO=$((TOTALE - SECONDS)) exec bash scripts/segui_pod.sh "$POD"
