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
# il registro dell'avvio sta sul volume e si allunga a ogni ripresa del pod: conta solo dall'ultimo «avvio del pod:»
# (il «== finito» di un giro precedente fermerebbe il pod appena ripreso)
ultimo() { awk '/^avvio del pod:/ {n = 0} {riga[++n] = $0} END {for (i = 1; i <= n; i++) print riga[i]}' "$1"; }
fine=$((SECONDS + MASSIMO))
while :; do
  finito=0
  if curl -sS -m 60 -o "$REGISTRO" "$URL/avvio.txt"; then
    ultimo "$REGISTRO" | grep -q "^== finito" && finito=1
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
    echo "ancora in corso: $(ultimo "$REGISTRO" | grep -c ' in coda, ') lavori finiti; ultima riga: $(tail -n 1 "$REGISTRO")"
    exit 0
  fi
  sleep "$OGNI"
done
