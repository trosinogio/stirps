#!/usr/bin/env bash
# La GPU a blocchi, su un pod RunPod con l'immagine PyTorch (PyTorch e CUDA ci sono già):
#   1. controlla la scheda (se CUDA non risponde si ferma: quel pod va terminato) e se i risultati stanno su un volume;
#   2. la prova di velocità: quanti allenamenti insieme (risultati/velocita.json; non si rifà se c'è già);
#   3. i blocchi di lavori in ordine (lavori/*.txt) con la coda: il cancello, i lavori già fatti saltati, i risultati
#      spinti sul ramo di GitHub ogni 10 allenamenti;
#   4. il riassunto (risultati/riassunto.md) e l'ultima spinta;
#   5. se i risultati sono al sicuro (sul ramo di GitHub o su un volume), mette in pausa il pod.
#
#   bash scripts/runpod.sh                          # lavori/blocco1.txt, poi lavori/blocco2.txt
#   bash scripts/runpod.sh lavori/blocco1.txt       # un blocco solo
#   PAUSA=0 PARALLELI=8 bash scripts/runpod.sh      # senza la pausa alla fine e senza la prova di velocità
# Altre variabili: RAMO_RISULTATI (risultati-gpu), FILI (1: fili di CPU per allenamento).
set -uo pipefail
cd "$(dirname "$0")/.."
if [ $# -gt 0 ]; then BLOCCHI=("$@"); else BLOCCHI=(lavori/blocco1.txt lavori/blocco2.txt); fi
RAMO=${RAMO_RISULTATI:-risultati-gpu}
FILI=${FILI:-1}
PAUSA=${PAUSA:-1}

echo "== la scheda"
if ! nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader; then
  echo "nvidia-smi non risponde: termina questo pod e creane un altro"; exit 1
fi
if ! python - <<'EOF'
import torch
assert torch.cuda.is_available(), 'CUDA non è disponibile'
x = torch.randn(2048, 2048, device='cuda')
print('PyTorch', torch.__version__, '·', torch.cuda.get_device_name(0), '· prova di calcolo', round(float((x @ x).norm()), 1))
EOF
then
  echo "CUDA non funziona: termina questo pod e creane un altro"; exit 1
fi
echo "processori: $(nproc) · memoria: $(free -g | awk '/Mem:/{print $2}') GB"
VOLUME=0
if python -c "import os, sys; sys.exit(0 if os.path.ismount('/workspace') else 1)" && [[ "$(pwd -P)" == /workspace/* ]]; then
  VOLUME=1; echo "i risultati stanno sul volume /workspace"
else
  echo "ATTENZIONE: questa cartella non sta su un volume: dopo la pausa i risultati restano solo sul ramo $RAMO"
fi
# la spinta su GitHub si prova subito, non dopo ore di calcolo (se GitHub chiede utente e password, la password è il token)
if git push --dry-run -q origin HEAD:refs/heads/prova-di-spinta; then
  echo "la spinta su GitHub funziona: i risultati andranno sul ramo $RAMO"
else
  echo "ATTENZIONE: la spinta su GitHub non funziona: i risultati resteranno solo in questa cartella"
  [ "$VOLUME" = 1 ] || { echo "e questa cartella non sta su un volume: mi fermo"; exit 1; }
fi

python -m pip install -q -r requirements.txt || exit 1
mkdir -p risultati
if [ -z "${PARALLELI:-}" ] && [ ! -f risultati/velocita.json ]; then
  echo "== prova di velocità"
  python -m ricostruzione velocita --dispositivo cuda --fili "$FILI" || exit 1
fi

for blocco in "${BLOCCHI[@]}"; do
  echo "== $blocco"
  python -m ricostruzione coda --lavori "$blocco" --paralleli "${PARALLELI:-auto}" --fili "$FILI" --dispositivo cuda \
    --ramo "$RAMO"
done

python -m ricostruzione riassumi > risultati/riassunto.md && cat risultati/riassunto.md
SPINTA=0
python -m ricostruzione spingi --ramo "$RAMO" && SPINTA=1
if [ "$PAUSA" = 1 ] && [ -n "${RUNPOD_POD_ID:-}" ]; then
  if [ "$SPINTA" = 1 ] || [ "$VOLUME" = 1 ]; then
    echo "== finito: il pod va in pausa"
    runpodctl stop pod "$RUNPOD_POD_ID" || echo "la pausa non è riuscita: mettilo in pausa dalla console di RunPod"
  else
    echo "il pod resta acceso: i risultati non sono né sul ramo $RAMO né su un volume (copiali prima di spegnerlo)"
  fi
fi
