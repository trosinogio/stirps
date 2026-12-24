#!/usr/bin/env python3
"""Crea un pod su RunPod che parte da solo con scripts/avvio_pod.sh (API GraphQL, con la chiave salvata come segreto di
rete per api.runpod.io: qui non passa nessuna chiave). Costa dal momento in cui parte: si crea solo con il via libera.

    python3 scripts/crea_pod.py --nome stirps-blocco4 [--massimo 0.34] [--riprova 60] [--pesi-da ID_DI_UN_POD_FERMO] [--prova]

Prende la prima scheda libera, nell'ordine di SCHEDE, che non costi più di --massimo dollari l'ora, nella nuvola «sicura» o in
quella «community» (costa meno, e per noi va bene: il pod non ha credenziali, e i dati sono pubblici). Le schede economiche vanno
e vengono: con --riprova si ricomincia ogni 30 secondi per quei minuti. Una macchina può anche restare ferma a scaricare
l'immagine, o avere CUDA guasta (allora scripts/runpod.sh ferma il pod da dentro): se il pod non parte entro --avvio minuti, o si
ferma nei primi 4, lo script elimina quello che ha appena creato, vuoto, e passa a un'altra scheda. Con --pesi-da,
appena il pod nuovo è partito riaccende l'altro senza scheda, perché gli consegni i suoi pesi (scripts/pesi.py), e lo rimette in
pausa dopo --consegna minuti. Con --prova stampa solo i prezzi di adesso e la richiesta."""
import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMMAGINE = 'runpod/pytorch:1.5.0-cu1300-torch2130-ubuntu2404'
CUDA = ('13.0', '13.1', '13.2', '13.3')         # i driver che vanno bene per l'immagine
# le più adatte prima: i nostri calcoli sono piccoli, e contano la frequenza e la memoria più del numero di unità di calcolo
SCHEDE = ('NVIDIA GeForce RTX 4090', 'NVIDIA GeForce RTX 4080 SUPER', 'NVIDIA GeForce RTX 4080', 'NVIDIA GeForce RTX 5080',
          'NVIDIA RTX 4000 Ada Generation', 'NVIDIA GeForce RTX 3090 Ti', 'NVIDIA GeForce RTX 3090', 'NVIDIA RTX A6000',
          'NVIDIA RTX A5000', 'NVIDIA RTX A4500', 'NVIDIA RTX A4000', 'NVIDIA RTX 2000 Ada Generation')
s = json.dumps


def chiedi(query):
    r = urllib.request.Request('https://api.runpod.io/graphql', data=json.dumps({'query': query}).encode(),
                               headers={'Content-Type': 'application/json', 'User-Agent': 'stirps-ricostruzione/1.0'})
    for tentativo in range(4):
        try:
            with urllib.request.urlopen(r, timeout=120) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            if e.code < 500:                    # una richiesta sbagliata: l'errore lo dice
                raise SystemExit(e.read().decode()[:600])
        except OSError:
            pass
        time.sleep(5 * (tentativo + 1))
    raise SystemExit('l’API di RunPod non risponde')


def offerte(massimo):
    """[(scheda, nuvola, prezzo)] entro il prezzo, nell'ordine di SCHEDE, la nuvola sicura prima a parità di scheda."""
    prezzi = {g['id']: g for g in chiedi('{ gpuTypes { id securePrice communityPrice } }')['data']['gpuTypes']}
    out = []
    for scheda in SCHEDE:
        for nuvola, campo in (('SECURE', 'securePrice'), ('COMMUNITY', 'communityPrice')):
            prezzo = prezzi.get(scheda, {}).get(campo)
            if prezzo and prezzo <= massimo:
                out.append((scheda, nuvola, prezzo))
    return out


def partito(pod, minuti):
    """Aspetta che il contenitore del pod giri."""
    fine = time.time() + 60 * minuti
    while time.time() < fine:
        time.sleep(10)
        d = chiedi('{ pod(input: {podId: %s}) { runtime { uptimeInSeconds } } }' % s(pod)).get('data') or {}
        if (d.get('pod') or {}).get('runtime'):
            return True
    return False


def regge(pod, minuti=4):
    """Il pod è ancora acceso dopo i controlli iniziali della scheda: se CUDA non funziona si ferma da solo."""
    fine = time.time() + 60 * minuti
    while time.time() < fine:
        time.sleep(15)
        d = chiedi('{ pod(input: {podId: %s}) { desiredStatus } }' % s(pod)).get('data') or {}
        if (d.get('pod') or {}).get('desiredStatus') != 'RUNNING':
            return False
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--nome', required=True)
    p.add_argument('--massimo', type=float, default=0.34, help='dollari l’ora')
    p.add_argument('--riprova', type=int, default=0, metavar='MINUTI', help='finché una scheda non si libera')
    p.add_argument('--avvio', type=int, default=20, metavar='MINUTI', help='quanto aspettare che il pod parta davvero')
    p.add_argument('--volume', type=int, default=20, help='GB su /workspace, che restano con la pausa')
    p.add_argument('--processori', type=int, default=8)
    p.add_argument('--pesi-da', metavar='POD', help='un pod in pausa che consegna i suoi pesi (scripts/pesi.py)')
    p.add_argument('--consegna', type=int, default=9, metavar='MINUTI', help='quanto resta acceso per consegnarli')
    p.add_argument('--prova', action='store_true')
    a = p.parse_args()
    with open(os.path.join(RADICE, 'scripts', 'avvio_pod.sh'), 'rb') as f:
        avvio = base64.b64encode(f.read()).decode()
    ingresso = (f'name: {s(a.nome)}, imageName: {s(IMMAGINE)}, gpuCount: 1, volumeInGb: {a.volume}, containerDiskInGb: 30, '
                f'minVcpuCount: {a.processori}, minMemoryInGb: 24, volumeMountPath: "/workspace", '
                f'ports: "8000/http,22/tcp", startSsh: true, allowedCudaVersions: {s(CUDA)}, '
                'dockerArgs: ' + s(f'bash -c "echo {avvio} | base64 -d > /avvio_pod.sh && exec bash /avvio_pod.sh"'))
    if a.pesi_da:
        ingresso += ', env: [{key: "PESI_DA", value: %s}]' % s(f'https://{a.pesi_da}-8000.proxy.runpod.net/pesi')
    if a.prova:
        for scheda, nuvola, prezzo in offerte(a.massimo):
            r = chiedi('{ gpuTypes(input: {id: %s}) { p: lowestPrice(input: {gpuCount: 1, secureCloud: %s, minVcpuCount: %d, '
                       'minMemoryInGb: 24, allowedCudaVersions: %s}) { stockStatus minVcpu minMemory } } }'
                       % (s(scheda), 'true' if nuvola == 'SECURE' else 'false', a.processori, s(CUDA)))
            print(f'{scheda} {nuvola} {prezzo} $/h {r["data"]["gpuTypes"][0]["p"]}')
        print(ingresso.replace(avvio, '<scripts/avvio_pod.sh>'))
        return
    fine, fermi = time.time() + 60 * a.riprova, set()
    while True:
        for scheda, nuvola, prezzo in offerte(a.massimo):
            if (scheda, nuvola) in fermi:
                continue
            r = chiedi('mutation { podFindAndDeployOnDemand(input: { gpuTypeId: %s, cloudType: %s, %s }) { id costPerHr '
                       'vcpuCount memoryInGb machine { gpuDisplayName location } } }' % (s(scheda), nuvola, ingresso))
            if r.get('errors'):
                errore = '; '.join(e.get('message', '') for e in r['errors'])
                if 'no longer any instances available' not in errore:
                    raise SystemExit(errore)
                continue
            pod = r['data']['podFindAndDeployOnDemand']
            print(time.strftime('%H:%M:%S', time.gmtime()), nuvola, json.dumps(pod), flush=True)
            guasto = f'non è partito in {a.avvio} minuti'
            if partito(pod['id'], a.avvio):
                guasto = '' if regge(pod['id']) else 'si è fermato ai controlli della scheda'
            if guasto:
                chiedi('mutation { podTerminate(input: {podId: %s}) }' % s(pod['id']))
                fermi.add((scheda, nuvola))
                print(time.strftime('%H:%M:%S', time.gmtime()), pod['id'], guasto + ': eliminato, era vuoto', flush=True)
                continue
            print(time.strftime('%H:%M:%S', time.gmtime()), pod['id'], 'è partito, e la scheda funziona', flush=True)
            if a.pesi_da:
                r = chiedi('mutation { podResumeZeroGpu(input: {podId: %s}) { desiredStatus costPerHr } }' % s(a.pesi_da))
                print(a.pesi_da, json.dumps(r), flush=True)
                time.sleep(60 * a.consegna)
                r = chiedi('mutation { podStop(input: {podId: %s}) { desiredStatus } }' % s(a.pesi_da))
                print(time.strftime('%H:%M:%S', time.gmtime()), a.pesi_da, json.dumps(r), flush=True)
            return
        if time.time() > fine:
            raise SystemExit(f'nessuna scheda libera entro {a.massimo} dollari l’ora')
        time.sleep(30)


if __name__ == '__main__':
    main()
