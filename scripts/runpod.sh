#!/usr/bin/env bash
# La GPU a blocchi, su un pod RunPod con l'immagine PyTorch (PyTorch e CUDA ci sono già):
#   1. controlla la scheda (se CUDA non risponde si ferma: quel pod va terminato) e se i risultati stanno su un volume,
#      e avvia MPS, se c'è, perché gli allenamenti insieme usino la scheda davvero insieme;
#   2. riprende i risultati già sul ramo di GitHub: i lavori fatti non si rifanno, e il cancello ha i suoi numeri;
#   3. la prova di velocità: quanti allenamenti insieme (risultati/velocita.json; non si rifà se c'è già);
#   4. i blocchi di lavori in ordine (lavori/*.txt) con la coda: il cancello, i lavori già fatti saltati, gli insiemi
#      appena ci sono i pesi dei loro membri, i risultati spinti sul ramo di GitHub ogni 10 lavori;
#   5. le riclassificazioni concluse (candidate e peso dalla media degli ottimi di sviluppo), il riassunto
#      (risultati/riassunto.md) e l'ultima spinta;
#   6. se i risultati sono al sicuro (sul ramo di GitHub o su un volume), mette in pausa il pod.
# I pesi dei modelli (modello.pt) non vanno sul ramo: restano sul disco del pod, e senza un volume si perdono con la
# pausa (gli insiemi già fatti restano; gli allenamenti che servono a insiemi non ancora fatti si rifanno). Un pod
# riacceso senza scheda li consegna soltanto (scripts/pesi.py), e un pod nuovo li prende da lì (PESI_DA, l'indirizzo).
#
#   bash scripts/runpod.sh                          # tutti i blocchi in ordine (i lavori già fatti si saltano)
#   bash scripts/runpod.sh lavori/blocco3.txt       # un blocco solo
#   bash scripts/runpod.sh lavori/blocco6.txt byt5  # il blocco 6 e il suo confronto con ByT5
#   PAUSA=0 PARALLELI=8 bash scripts/runpod.sh      # senza la pausa alla fine e senza la prova di velocità
# Altre variabili: RAMO_RISULTATI (risultati-gpu), FILI (1: fili di CPU per allenamento).
set -uo pipefail
cd "$(dirname "$0")/.."
if [ $# -gt 0 ]; then BLOCCHI=("$@"); else
  BLOCCHI=(lavori/blocco{1,2,3,3b,5,4,4b,4c,6}.txt byt5)       # byt5: il metodo pubblicato per l'indoeuropeo (byt5.py)
fi
PESI_DI=lavori/blocco4c.txt                     # i lavori che usano pesi fatti su un altro pod
RAMO=${RAMO_RISULTATI:-risultati-gpu}
FILI=${FILI:-1}
PAUSA=${PAUSA:-1}
CONSEGNA=${CONSEGNA:-}                          # la cartella dell'archivio da ritirare, se il pod non spinge su GitHub
# tutto quello che lo script scrive va anche in un registro dentro risultati/, che va sul ramo con ogni spinta: chi
# segue da fuori (senza un terminale sul pod) vede come è andata
mkdir -p risultati/registri
exec > >(tee -a "risultati/registri/runpod_$(date -u +%Y%m%d_%H%M%S).txt") 2>&1

scarta() {                                      # una macchina guasta: il pod si ferma subito, e chi l'ha creato
  echo "$1: termina questo pod e creane un altro"         # (crea_pod.py) lo vede fermo, lo elimina e ne prende un altro
  [ "$PAUSA" = 1 ] && [ -n "${RUNPOD_POD_ID:-}" ] && runpodctl stop pod "$RUNPOD_POD_ID"
  exit 1
}
echo "== la scheda"
if ! nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader; then
  if [ -n "$CONSEGNA" ] && python3 scripts/pesi.py consegna --verso "$CONSEGNA/pesi" "$PESI_DI"; then
    echo "== senza scheda: i pesi si prendono da $CONSEGNA/pesi per ${ATTESA_PESI:-3600} secondi"
    sleep "${ATTESA_PESI:-3600}"; exit 0
  fi
  scarta "nvidia-smi non risponde"
fi
if ! python - <<'EOF'
import torch
assert torch.cuda.is_available(), 'CUDA non è disponibile'
x = torch.randn(2048, 2048, device='cuda')
print('PyTorch', torch.__version__, '·', torch.cuda.get_device_name(0), '· prova di calcolo', round(float((x @ x).norm()), 1))
EOF
then
  scarta "CUDA non funziona"
fi
# MPS: senza, i processi usano la scheda a turno, e 4 o 16 insieme fanno gli stessi allenamenti l'ora; con MPS le loro
# operazioni girano insieme. Se il servizio non parte, o due processi insieme non calcolano, si fa senza (MPS=0 lo salta).
MPS_ATTIVO=0
if [ "${MPS:-1}" = 1 ] && command -v nvidia-cuda-mps-control > /dev/null; then
  export CUDA_MPS_PIPE_DIRECTORY=/tmp/nvidia-mps CUDA_MPS_LOG_DIRECTORY=/tmp/nvidia-log
  mkdir -p "$CUDA_MPS_PIPE_DIRECTORY" "$CUDA_MPS_LOG_DIRECTORY"
  nvidia-cuda-mps-control -d
  prova_mps() {
    timeout 120 python -c "import torch; x = torch.randn(512, 512, device='cuda')
for _ in range(200): x = (x @ x).tanh()
assert torch.isfinite(x).all()"
  }
  prova_mps & UNO=$!
  prova_mps & DUE=$!
  wait $UNO; ESITO_UNO=$?
  wait $DUE; ESITO_DUE=$?
  if [ $ESITO_UNO = 0 ] && [ $ESITO_DUE = 0 ]; then
    MPS_ATTIVO=1; echo "MPS: attivo"
  else
    echo "MPS: non funziona, si fa senza"; echo quit | timeout 30 nvidia-cuda-mps-control
    unset CUDA_MPS_PIPE_DIRECTORY CUDA_MPS_LOG_DIRECTORY
  fi
else
  echo "MPS: non c'è o è spento"
fi
export MPS_ATTIVO
PROCESSORI=$(python -c "from ricostruzione.coda import processori; print(processori())")
echo "processori: $PROCESSORI (nproc ne vede $(nproc)) · memoria: $(free -g | awk '/Mem:/{print $2}') GB"
VOLUME=0
if python -c "import os, sys; sys.exit(0 if os.path.ismount('/workspace') else 1)" && [[ "$(pwd -P)" == /workspace/* ]]; then
  VOLUME=1; echo "i risultati stanno sul volume /workspace"
else
  echo "ATTENZIONE: questa cartella non sta su un volume: dopo la pausa i risultati restano solo sul ramo $RAMO,"
  echo "  e i pesi dei modelli si perdono (gli insiemi non ancora fatti vorranno di nuovo i loro allenamenti)"
fi
# la spinta su GitHub si prova subito, non dopo ore di calcolo (se GitHub chiede utente e password, la password è il
# token). Senza credenziali, con CONSEGNA i risultati vanno in un archivio da ritirare per HTTP (python -m ricostruzione
# ritira, da fuori), che li spinge sul ramo.
SPINGE=0
if GIT_TERMINAL_PROMPT=0 git push --dry-run -q origin HEAD:refs/heads/prova-di-spinta 2>/dev/null; then
  SPINGE=1; echo "la spinta su GitHub funziona: i risultati andranno sul ramo $RAMO"
elif [ -n "$CONSEGNA" ]; then
  echo "senza credenziali per GitHub: i risultati si ritirano da $CONSEGNA/risultati.tgz"
else
  echo "ATTENZIONE: la spinta su GitHub non funziona: i risultati resteranno solo in questa cartella"
  [ "$VOLUME" = 1 ] || { echo "e questa cartella non sta su un volume: mi fermo"; exit 1; }
fi
PUBBLICA=()
[ "$SPINGE" = 1 ] && PUBBLICA+=(--ramo "$RAMO")
[ -n "$CONSEGNA" ] && PUBBLICA+=(--consegna "$CONSEGNA")
pubblica() {                                    # i risultati sul ramo e nell'archivio da ritirare
  local ok=0
  if [ "$SPINGE" = 1 ]; then python -m ricostruzione spingi --ramo "$RAMO" || ok=1; fi
  if [ -n "$CONSEGNA" ]; then python -m ricostruzione consegna --verso "$CONSEGNA" > /dev/null || ok=1; fi
  return $ok
}

python -m pip install -q -r requirements.txt || exit 1
mkdir -p risultati
# i risultati già sul ramo (i file che ci sono qui restano come sono)
if git fetch -q --depth 1 origin "$RAMO" 2>/dev/null && git cat-file -e FETCH_HEAD:risultati 2>/dev/null; then
  git archive FETCH_HEAD risultati | tar -x --skip-old-files \
    && echo "ripresi dal ramo $RAMO: $(find risultati -name risultati.json | wc -l) risultati"
fi
prendi_pesi() {                                 # quelli dell'altro pod: adesso, e se mancano ancora prima di usarli
  [ -z "${PESI_DA:-}" ] || python3 scripts/pesi.py prendi --da "$PESI_DA" "$PESI_DI" \
    || echo "ATTENZIONE: i pesi dell'altro pod non sono arrivati: senza, i lavori di $PESI_DI non partono"
}
prendi_pesi
# un segno di vita subito, prima delle ore di calcolo
pubblica && echo "il registro dell'avvio è pubblicato (ramo $RAMO o archivio da ritirare)"
# la prova di velocità vale per la scheda e i processori su cui è stata fatta, con o senza MPS (le prime non lo scrivevano:
# senza)
if [ -z "${PARALLELI:-}" ] && [ -f risultati/velocita.json ]; then
  SCHEDA=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -n 1)
  if ! python - "$SCHEDA" "$PROCESSORI" "$MPS_ATTIVO" <<'EOF'
import json, sys
v = json.load(open('risultati/velocita.json', encoding='utf-8'))
qui = (sys.argv[1], int(sys.argv[2]), sys.argv[3] == '1')
sys.exit(0 if (v.get('scheda'), v.get('processori'), v.get('mps', False)) == qui else 1)
EOF
  then
    echo "la prova di velocità è di un'altra scheda, di altri processori o senza MPS: si rifà"; rm -f risultati/velocita.json
  fi
fi
if [ -z "${PARALLELI:-}" ] && [ ! -f risultati/velocita.json ]; then
  echo "== prova di velocità"
  # al più uno ogni 2 GB di memoria della scheda: il DPD più grande ne vuole oltre 1
  PROVE=2,4,8
  [ "$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n 1)" -gt 20000 ] && PROVE=2,4,8,12
  python -m ricostruzione velocita --paralleli "$PROVE" --dispositivo cuda --fili "$FILI" || exit 1
fi

for blocco in "${BLOCCHI[@]}"; do
  echo "== $blocco"
  if [ "$blocco" = byt5 ]; then                 # uno alla volta: il modello occupa quasi tutta la scheda
    python -m pip install -q "transformers==5.27.1"
    for seme in ${SEMI_BYT5:-0 1}; do           # un seme su tutte le pieghe, e i risultati si pubblicano prima del prossimo
      python -m ricostruzione byt5 --semi "$seme" --dispositivo cuda || echo "ATTENZIONE: ByT5, seme $seme, non è finito"
      pubblica
    done
    continue
  fi
  [ "$blocco" = "$PESI_DI" ] && prendi_pesi
  python -m ricostruzione coda --lavori "$blocco" --paralleli "${PARALLELI:-auto}" --fili "$FILI" --dispositivo cuda \
    ${PUBBLICA[@]+"${PUBBLICA[@]}"}
done

python -m ricostruzione concludi
python -m ricostruzione riassumi > risultati/riassunto.md && cat risultati/riassunto.md
SALVI=0
pubblica && [ "$SPINGE" = 1 ] && SALVI=1
[ "$VOLUME" = 1 ] && SALVI=1
if [ "$PAUSA" = 1 ] && [ -n "${RUNPOD_POD_ID:-}" ]; then
  if [ "$SPINGE" = 0 ] && [ -n "$CONSEGNA" ]; then
    # chi ritira l'archivio da fuori ferma il pod appena l'ha preso; se nessuno arriva, la pausa dopo l'attesa
    echo "== finito: l'archivio finale è in $CONSEGNA; pausa tra ${ATTESA_FINE:-3600} secondi, se nessuno la fa prima"
    sleep "${ATTESA_FINE:-3600}"
  fi
  if [ "$SALVI" = 1 ]; then
    echo "== finito: il pod va in pausa"
    runpodctl stop pod "$RUNPOD_POD_ID" || echo "la pausa non è riuscita: mettilo in pausa dalla console di RunPod"
  else
    echo "il pod resta acceso: i risultati non sono né sul ramo $RAMO né su un volume (copiali prima di spegnerlo)"
  fi
fi
