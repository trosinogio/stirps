#!/usr/bin/env python3
"""Crea un pod su RunPod che parte da solo con scripts/avvio_pod.sh (API GraphQL, con la chiave salvata come segreto di
rete per api.runpod.io: qui non passa nessuna chiave). Costa dal momento in cui parte: si crea solo con il via libera.

    python3 scripts/crea_pod.py --nome stirps-blocco4 [--nuvola COMMUNITY] [--scheda "NVIDIA GeForce RTX 4090"] \
        [--pesi-da cd468nm50kia5l] [--prova]

La nuvola «COMMUNITY» costa meno della metà di quella «SECURE», e per noi va bene: il pod non ha credenziali, e i dati sono
pubblici. Con --prova stampa solo che cosa chiederebbe e i prezzi di adesso."""
import argparse
import base64
import json
import os
import urllib.request

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMMAGINE = 'runpod/pytorch:1.5.0-cu1300-torch2130-ubuntu2404'


def chiedi(query):
    r = urllib.request.Request('https://api.runpod.io/graphql', data=json.dumps({'query': query}).encode(),
                               headers={'Content-Type': 'application/json', 'User-Agent': 'stirps-ricostruzione/1.0'})
    with urllib.request.urlopen(r, timeout=120) as f:
        return json.load(f)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--nome', required=True)
    p.add_argument('--scheda', default='NVIDIA GeForce RTX 4090')
    p.add_argument('--nuvola', default='COMMUNITY', choices=('COMMUNITY', 'SECURE', 'ALL'))
    p.add_argument('--volume', type=int, default=20, help='GB su /workspace, che restano con la pausa')
    p.add_argument('--processori', type=int, default=12)
    p.add_argument('--pesi-da', metavar='POD', help='un pod riacceso senza scheda che consegna i suoi pesi (scripts/pesi.py)')
    p.add_argument('--prova', action='store_true')
    a = p.parse_args()
    with open(os.path.join(RADICE, 'scripts', 'avvio_pod.sh'), 'rb') as f:
        avvio = base64.b64encode(f.read()).decode()
    s = json.dumps
    ingresso = (f'name: {s(a.nome)}, imageName: {s(IMMAGINE)}, gpuTypeId: {s(a.scheda)}, cloudType: {a.nuvola}, '
                f'gpuCount: 1, volumeInGb: {a.volume}, containerDiskInGb: 30, minVcpuCount: {a.processori}, '
                f'minMemoryInGb: 24, volumeMountPath: "/workspace", ports: "8000/http,22/tcp", startSsh: true, '
                'dockerArgs: ' + s(f'bash -c "echo {avvio} | base64 -d > /avvio_pod.sh && exec bash /avvio_pod.sh"'))
    if a.pesi_da:
        ingresso += ', env: [{key: "PESI_DA", value: %s}]' % s(f'https://{a.pesi_da}-8000.proxy.runpod.net/pesi')
    if a.prova:
        r = chiedi('query { gpuTypes(input: {id: %s}) { displayName communityPrice securePrice lowestPrice(input: '
                   '{gpuCount: 1}) { uninterruptablePrice stockStatus } } }' % s(a.scheda))
        print(json.dumps(r.get('data') or r, indent=1))
        print(ingresso.replace(avvio, '<scripts/avvio_pod.sh>'))
        return
    r = chiedi('mutation { podFindAndDeployOnDemand(input: { %s }) { id desiredStatus costPerHr vcpuCount memoryInGb '
               'machine { gpuDisplayName location } } }' % ingresso)
    if r.get('errors'):
        raise SystemExit('; '.join(e.get('message', '') for e in r['errors']))
    print(json.dumps(r['data'], indent=1))


if __name__ == '__main__':
    main()
