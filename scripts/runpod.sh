#!/usr/bin/env bash
# La fase 2 su una GPU (un pod RunPod con l'immagine PyTorch, che ha già PyTorch e CUDA): per ogni banco di prova e
# ogni modello, gli allenamenti con i semi scelti, più semi insieme sulla stessa GPU (i modelli sono piccoli); poi la
# tabella con media e deviazione standard in rapporti/fase2.md. Un allenamento già fatto non si rifà.
#   bash scripts/runpod.sh [banchi] [semi] [paralleli]
#   bash scripts/runpod.sh wikihan:ufficiale 0-19 4
#   bash scripts/runpod.sh latino:famiglia,latino:casuale,indoeuropeo:famiglia 0-19 4
set -euo pipefail
cd "$(dirname "$0")/.."
BANCHI=${1:-wikihan:ufficiale}
SEMI=${2:-0-19}
PARALLELI=${3:-4}
MODELLI=${MODELLI:-transformer_kim gru_lu}
FILI=${FILI:-2}            # fili di CPU per allenamento: quattro allenamenti insieme non si contendono tutti i processori

python -m pip install -q -r requirements.txt
python -c "import torch; print('PyTorch', torch.__version__, '· CUDA', torch.cuda.is_available(), '·', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'nessuna GPU')"
mkdir -p risultati rapporti

semi() { local a=${SEMI%-*} b=${SEMI#*-}; seq "$a" "$b"; }
for voce in ${BANCHI//,/ }; do
  banco=${voce%%:*}; divisione=${voce#*:}
  for modello in $MODELLI; do
    echo "== $banco/$divisione $modello, semi $SEMI, $PARALLELI insieme"
    semi | xargs -P "$PARALLELI" -I{} python -m ricostruzione allena --banco "$banco" --divisione "$divisione" \
      --conf "conf/$modello.json" --semi {} --dispositivo cuda --fili "$FILI" >> "risultati/registro_${banco}_${divisione}_${modello}.txt" 2>&1
    grep -h "prova:" "risultati/registro_${banco}_${divisione}_${modello}.txt" | tail -3
  done
done
python -m ricostruzione riassumi | tee rapporti/fase2.md
