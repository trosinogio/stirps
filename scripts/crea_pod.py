#!/usr/bin/env python3
"""Crea un pod su RunPod che parte da solo con scripts/avvio_pod.sh (API GraphQL, con la chiave salvata come segreto di
rete per api.runpod.io: qui non passa nessuna chiave). Costa dal momento in cui parte: si crea solo con il via libera.

    python3 scripts/crea_pod.py --nome stirps-blocco4 [--nuvola COMMUNITY] [--schede "RTX 4090,RTX 3090"] \
        [--riprova 60] [--pesi-da cd468nm50kia5l] [--prova]

La nuvola «COMMUNITY» costa meno della metà di quella «SECURE», e per noi va bene: il pod non ha credenziali, e i dati sono
pubblici. Le sue schede però vanno e vengono: si provano in ordine di preferenza, e con --riprova di nuovo ogni 30 secondi per
quei minuti. Con --pesi-da, appena il pod nuovo c'è si riaccende l'altro senza scheda, perché gli consegni i suoi pesi
(scripts/pesi.py): poi quello va rimesso in pausa. Con --prova stampa solo che cosa chiederebbe e i prezzi di adesso."""
import argparse
import base64
import json
import os
import time
import urllib.request

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMMAGINE = 'runpod/pytorch:1.5.0-cu1300-torch2130-ubuntu2404'
CUDA = ('13.0', '13.1', '13.2', '13.3')         # i driver che vanno bene per l'immagine: nella nuvola «community» variano
# al più 0,34 dollari l'ora nella nuvola «community» (dicembre 2026), le più adatte prima: i nostri calcoli sono piccoli, e la
# frequenza conta più del numero di processori della scheda
SCHEDE = ('RTX 4090', 'RTX 4080 SUPER', 'RTX 4080', 'RTX 3090 Ti', 'RTX 3090', 'RTX A6000', 'RTX A5000')


def chiedi(query):
    r = urllib.request.Request('https://api.runpod.io/graphql', data=json.dumps({'query': query}).encode(),
                               headers={'Content-Type': 'application/json', 'User-Agent': 'stirps-ricostruzione/1.0'})
    with urllib.request.urlopen(r, timeout=120) as f:
        return json.load(f)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--nome', required=True)
    p.add_argument('--schede', default=','.join(SCHEDE), help='in ordine di preferenza')
    p.add_argument('--riprova', type=int, default=0, metavar='MINUTI', help='finché una scheda non si libera')
    p.add_argument('--nuvola', default='COMMUNITY', choices=('COMMUNITY', 'SECURE', 'ALL'))
    p.add_argument('--volume', type=int, default=20, help='GB su /workspace, che restano con la pausa')
    p.add_argument('--processori', type=int, default=8)
    p.add_argument('--pesi-da', metavar='POD', help='un pod riacceso senza scheda che consegna i suoi pesi (scripts/pesi.py)')
    p.add_argument('--prova', action='store_true')
    a = p.parse_args()
    with open(os.path.join(RADICE, 'scripts', 'avvio_pod.sh'), 'rb') as f:
        avvio = base64.b64encode(f.read()).decode()
    s = json.dumps
    schede = ['NVIDIA ' + (n if n.startswith('RTX A') or 'Ada' in n else 'GeForce ' + n) for n in a.schede.split(',')]
    ingresso = (f'name: {s(a.nome)}, imageName: {s(IMMAGINE)}, cloudType: {a.nuvola}, '
                f'gpuCount: 1, volumeInGb: {a.volume}, containerDiskInGb: 30, minVcpuCount: {a.processori}, '
                f'minMemoryInGb: 24, volumeMountPath: "/workspace", ports: "8000/http,22/tcp", startSsh: true, '
                f'allowedCudaVersions: {s(CUDA)}, '
                'dockerArgs: ' + s(f'bash -c "echo {avvio} | base64 -d > /avvio_pod.sh && exec bash /avvio_pod.sh"'))
    if a.pesi_da:
        ingresso += ', env: [{key: "PESI_DA", value: %s}]' % s(f'https://{a.pesi_da}-8000.proxy.runpod.net/pesi')
    if a.prova:
        for scheda in schede:
            r = chiedi('query { gpuTypes(input: {id: %s}) { displayName communityPrice securePrice lowestPrice(input: '
                       '{gpuCount: 1}) { uninterruptablePrice stockStatus } } }' % s(scheda))
            print(json.dumps(r.get('data') or r))
        print(f'gpuTypeId: {s(schede[0])}, ' + ingresso.replace(avvio, '<scripts/avvio_pod.sh>'))
        return
    fine = time.time() + 60 * a.riprova
    while True:
        for scheda in schede:
            r = chiedi('mutation { podFindAndDeployOnDemand(input: { gpuTypeId: %s, %s }) { id desiredStatus costPerHr '
                       'vcpuCount memoryInGb machine { gpuDisplayName location } } }' % (s(scheda), ingresso))
            if not r.get('errors'):
                print(json.dumps(r['data'], indent=1), flush=True)
                if a.pesi_da:
                    print(json.dumps(chiedi('mutation { podResumeZeroGpu(input: {podId: %s}) { id desiredStatus costPerHr } }'
                                            % s(a.pesi_da))))
                return
            errore = '; '.join(e.get('message', '') for e in r['errors'])
            if 'no longer any instances available' not in errore:
                raise SystemExit(errore)
        if time.time() > fine:
            raise SystemExit(f'nessuna di queste schede è libera: {a.schede}')
        time.sleep(30)


if __name__ == '__main__':
    main()
