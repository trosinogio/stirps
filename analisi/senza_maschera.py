"""Quanto cambia la decodifica avida se il decodificatore guarda anche i posti vuoti dell'ingresso (come nella valutazione
del codice di riferimento del DPD con il Transformer): stesso modello, stessi dati, tre letture.
  nostra       i posti vuoti sono mascherati, come in allenamento
  vuoti a zero la memoria nei posti vuoti è LayerNorm(0) (il percorso veloce di PyTorch, tensori annidati), senza maschera
  vuoti pieni  la memoria nei posti vuoti è quella che il codificatore calcola lì, senza maschera: è il loro caso, perché
               passano al codificatore anche una maschera tutta a falso, e PyTorch allora non usa i tensori annidati
Servono i pesi dei modelli (modello.pt), che non stanno sul ramo dei risultati.
uso: python analisi/senza_maschera.py <serie per lotto> <modello.pt> [...]"""
import os
import sys
import torch
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from ricostruzione import dati, misure, neurale as N  # noqa: E402

torch.set_num_threads(4)
dim_lotto = int(sys.argv[1])
lingue, serie = dati.leggi(os.path.join(RADICE, 'dati'), 'wikihan', 'ufficiale')

@torch.no_grad()
def decodifica(rete, es, voc, modo, lung_max=14):
    out = []
    for i in range(0, len(es), dim_lotto):
        src, lin, _ = N.lotto([(e[0], None) for e in es[i:i + dim_lotto]], 'cpu')
        vuoti = src.eq(N.PAD)
        mem = rete.codifica(src, lin)
        if modo == 'vuoti a zero':
            mem = torch.where(vuoti.unsqueeze(-1), rete.cod.norm(torch.zeros_like(mem)), mem)
        maschera = vuoti if modo == 'nostra' else torch.zeros_like(vuoti)
        y = torch.full((src.size(0), 1), N.INIZIO)
        fine = torch.zeros(src.size(0), dtype=torch.bool)
        for _ in range(lung_max):
            p = rete.fuori(rete.stati(mem, maschera, y))[:, -1].argmax(-1).masked_fill(fine, N.PAD)
            y = torch.cat([y, p.unsqueeze(1)], 1)
            fine |= p.eq(N.FINE)
            if fine.all():
                break
        out += [N.simboli_di(r, voc) for r in y[:, 1:].tolist()]
    return out

for f in sys.argv[2:]:
    modello, c = N.carica(f)
    voc = N.Vocabolario(c['simboli'])
    assert voc.simboli == c['simboli']
    rete = modello.d2p
    for parte in ('dev', 'test'):
        s = [x for x in serie if x.parte == parte]
        es = [(N.ingresso(x, lingue, voc), None) for x in s]
        oro = [x.proto for x in s]
        riga = []
        for modo in ('nostra', 'vuoti a zero', 'vuoti pieni'):
            m = misure.misura(list(zip(oro, decodifica(rete, es, voc, modo))))
            riga.append(f'{modo}: ACC {100 * m["ACC"]:.2f} TED {m["TED"]:.3f}')
        print(f.split('/')[-2], parte, ' | '.join(riga), flush=True)
