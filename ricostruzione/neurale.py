"""I modelli neurali della ricostruzione, rifatti da zero dalla descrizione dei lavori di riferimento (il loro codice
non ha licenza): un codificatore-decodificatore GRU con attenzione (Meloni et al. 2021) e un Transformer (Kim et al.
2023). Lo stesso ingresso per tutti e due: le forme delle lingue figlie una dopo l'altra, in un ordine fisso, ciascuna
preceduta dal segno della sua lingua e chiusa da un separatore; ogni segmento porta anche l'embedding della sua lingua.
L'uscita è la protoforma, un segmento alla volta (decodifica avida).

L'allenamento, come nei lavori di riferimento: pesi iniziali di Xavier, Adam con un passo che sale nelle epoche di
riscaldamento e poi scende linearmente, entropia incrociata, e alla fine il modello dell'epoca con la distanza di edit
media più bassa sullo sviluppo (a pari distanza, la perdita più bassa). La prova (test) si calcola una volta
sola, con quel modello. Il seme fissa l'ordine dei lotti e i pesi iniziali; su CPU due allenamenti con lo stesso seme
danno lo stesso modello, su GPU possono differire di poco (operazioni non deterministiche di CUDA).

    python -m ricostruzione allena --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json --semi 0-19
"""
import copy
import json
import math
import os
import random
import time

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

from . import dati, misure

SPECIALI = ['<pad>', '<s>', '</s>', '<unk>', '<sep>']
PAD, INIZIO, FINE, IGNOTO, SEP = range(len(SPECIALI))


class Vocabolario:
    def __init__(self, simboli):
        self.simboli = SPECIALI + sorted(set(simboli) - set(SPECIALI))
        self.indice = {s: i for i, s in enumerate(self.simboli)}

    def __len__(self):
        return len(self.simboli)

    def __getitem__(self, s):
        return self.indice.get(s, IGNOTO)


def ingresso(s, lingue, voc):
    ids, ling = [], []
    for i, l in enumerate(lingue, 1):
        if l in s.figlie:
            seq = [voc[f'<lingua:{l}>']] + [voc[t] for t in s.figlie[l]] + [SEP]
            ids += seq
            ling += [i] * len(seq)
    return ids, ling


def lotto(esempi, dispositivo):
    """esempi: [((ids, ling), uscita)] → tensori con il riempimento."""
    b = len(esempi)
    s = max(len(e[0][0]) for e in esempi)
    t = max(len(e[1]) for e in esempi) if esempi[0][1] is not None else 0
    src = torch.full((b, s), PAD, dtype=torch.long)
    lin = torch.zeros((b, s), dtype=torch.long)
    tgt = torch.full((b, max(t, 1)), PAD, dtype=torch.long)
    for i, ((ids, ling), out) in enumerate(esempi):
        src[i, :len(ids)] = torch.tensor(ids)
        lin[i, :len(ling)] = torch.tensor(ling)
        if out is not None:
            tgt[i, :len(out)] = torch.tensor(out)
    return src.to(dispositivo), lin.to(dispositivo), tgt.to(dispositivo)


def posizionale(n, d):
    pe = torch.zeros(n, d)
    pos = torch.arange(n).unsqueeze(1).float()
    div = torch.exp(torch.arange(0, d, 2).float() * (-math.log(10000.0) / d))
    pe[:, 0::2] = torch.sin(pos * div)
    pe[:, 1::2] = torch.cos(pos * div[: d // 2])
    return pe


class ModelloTransformer(nn.Module):
    def __init__(self, n_voc, n_lingue, dim=128, teste=8, strati_cod=2, strati_dec=5, ff=647, dropout=0.17,
                 lung_max=512):
        super().__init__()
        self.dim = dim
        self.emb = nn.Embedding(n_voc, dim, padding_idx=PAD)
        self.lingua = nn.Embedding(n_lingue + 1, dim, padding_idx=0)
        self.register_buffer('pos', posizionale(lung_max, dim), persistent=False)
        self.cod = nn.TransformerEncoder(nn.TransformerEncoderLayer(dim, teste, ff, dropout, batch_first=True), strati_cod,
                                         enable_nested_tensor=False)
        self.dec = nn.TransformerDecoder(nn.TransformerDecoderLayer(dim, teste, ff, dropout, batch_first=True), strati_dec)
        self.fuori = nn.Linear(dim, n_voc)
        self.drop = nn.Dropout(dropout)

    def codifica(self, src, lin):
        x = self.emb(src) * math.sqrt(self.dim) + self.lingua(lin) + self.pos[: src.size(1)]
        return self.cod(self.drop(x), src_key_padding_mask=src.eq(PAD))

    def decodifica(self, memoria, src, tgt):
        y = self.emb(tgt) * math.sqrt(self.dim) + self.pos[: tgt.size(1)]
        causale = torch.triu(torch.ones(tgt.size(1), tgt.size(1), dtype=torch.bool, device=tgt.device), 1)
        h = self.dec(self.drop(y), memoria, tgt_mask=causale, tgt_is_causal=True,
                            tgt_key_padding_mask=tgt.eq(PAD), memory_key_padding_mask=src.eq(PAD))
        return self.fuori(h)

    def forward(self, src, lin, tgt_in):
        return self.decodifica(self.codifica(src, lin), src, tgt_in)

    @torch.no_grad()
    def genera(self, src, lin, lung_max):
        memoria = self.codifica(src, lin)
        out = torch.full((src.size(0), 1), INIZIO, dtype=torch.long, device=src.device)
        finito = torch.zeros(src.size(0), dtype=torch.bool, device=src.device)
        for _ in range(lung_max):
            prossimo = self.decodifica(memoria, src, out)[:, -1].argmax(-1)
            prossimo = prossimo.masked_fill(finito, PAD)
            out = torch.cat([out, prossimo.unsqueeze(1)], 1)
            finito |= prossimo.eq(FINE)
            if finito.all():
                break
        return out[:, 1:]


class Incorporamento(nn.Module):
    """Il segmento e la sua lingua: i due embedding affiancati e riportati alla dimensione di uno."""

    def __init__(self, n_voc, n_lingue, dim):
        super().__init__()
        self.segmento = nn.Embedding(n_voc, dim, padding_idx=PAD)
        self.lingua = nn.Embedding(n_lingue + 2, dim, padding_idx=0)
        self.unisci = nn.Linear(2 * dim, dim)

    def forward(self, ids, lingue):
        return self.unisci(torch.cat([self.segmento(ids), self.lingua(lingue)], -1))


class ModelloGRU(nn.Module):
    """Codificatore-decodificatore GRU, come lo descrivono Meloni et al. (2021) e Lu, Wang, Mortensen (2024): ogni
    segmento porta la sua lingua (le figlie in ingresso; in uscita il segno d'inizio la lingua «separatore», gli altri
    la protolingua); l'attenzione confronta lo stato del decodificatore con gli stati del codificatore e somma, pesati,
    gli stati più l'ingresso (una connessione residua); il decodificatore riceve a ogni passo anche il contesto del
    passo prima; un percettrone a due strati nascosti classifica la somma di uscita e contesto. Il dropout cade
    sull'ingresso (anche quello che entra nei valori dell'attenzione), sugli stati del codificatore, sull'ingresso e
    sull'uscita del decodificatore, non sul contesto: senza il dropout sui valori dell'attenzione il modello impara a
    memoria (sulla prova di WikiHan il 48,1% invece del 55%, seme 0)."""

    def __init__(self, n_voc, n_lingue, dim_emb=509, dim=81, strati=1, dropout=0.4, ff=218):
        super().__init__()
        self.dim = dim
        self.proto = n_lingue + 1                       # l'indice di lingua della protolingua
        self.separatore = n_lingue + 2                  # e quello del segno d'inizio
        self.emb = Incorporamento(n_voc, n_lingue + 1, dim_emb)
        self.cod = nn.GRU(dim_emb, dim, num_layers=strati, batch_first=True)
        self.dec = nn.GRU(dim_emb + dim, dim, num_layers=strati, batch_first=True)
        self.q = nn.Linear(dim, dim, bias=False)
        self.k = nn.Linear(dim, dim, bias=False)
        self.v = nn.Linear(dim_emb, dim, bias=False)
        self.classifica = nn.Sequential(nn.Linear(dim, 2 * ff), nn.ReLU(), nn.Linear(2 * ff, ff), nn.ReLU(),
                                        nn.Linear(ff, n_voc, bias=False))
        self.drop = nn.Dropout(dropout)

    def codifica(self, src, lin):
        x = self.drop(self.emb(src, lin))
        lung = src.ne(PAD).sum(1).cpu()
        out, stato = self.cod(pack_padded_sequence(x, lung, batch_first=True, enforce_sorted=False))
        out, _ = pad_packed_sequence(out, batch_first=True, total_length=src.size(1))
        out = self.drop(out)
        valori = self.v(x) + self.k(out)
        return out, valori, stato

    def passo(self, y, stato, ctx, memoria):
        chiavi, valori, maschera = memoria
        lingua = torch.where(y.eq(INIZIO), self.separatore, self.proto)
        o, stato = self.dec(self.drop(torch.cat([self.emb(y, lingua), ctx], -1)), stato)
        punteggi = torch.bmm(self.q(o), chiavi.transpose(1, 2)).masked_fill(maschera.unsqueeze(1), -1e9)
        ctx = torch.bmm(punteggi.softmax(-1), valori)
        return self.classifica(self.drop(o) + ctx), stato, ctx

    def inizio(self, src, lin):
        chiavi, valori, stato = self.codifica(src, lin)
        return (chiavi, valori, src.eq(PAD)), stato, stato[-1].unsqueeze(1)

    def forward(self, src, lin, tgt_in):
        memoria, stato, ctx = self.inizio(src, lin)
        uscite = []
        for t in range(tgt_in.size(1)):
            lo, stato, ctx = self.passo(tgt_in[:, t:t + 1], stato, ctx, memoria)
            uscite.append(lo)
        return torch.cat(uscite, 1)

    @torch.no_grad()
    def genera(self, src, lin, lung_max):
        memoria, stato, ctx = self.inizio(src, lin)
        y = torch.full((src.size(0), 1), INIZIO, dtype=torch.long, device=src.device)
        finito = torch.zeros(src.size(0), dtype=torch.bool, device=src.device)
        out = []
        for _ in range(lung_max):
            lo, stato, ctx = self.passo(y, stato, ctx, memoria)
            y = lo[:, -1].argmax(-1).masked_fill(finito, PAD).unsqueeze(1)
            out.append(y)
            finito |= y.squeeze(1).eq(FINE)
            if finito.all():
                break
        return torch.cat(out, 1)


def xavier(modello):
    """L'inizializzazione di Xavier per tutte le matrici, come Kim et al. e Lu et al.; l'embedding del riempimento a zero."""
    for p in modello.parameters():
        if p.dim() > 1:
            nn.init.xavier_uniform_(p)
    with torch.no_grad():
        for m in modello.modules():
            if isinstance(m, nn.Embedding) and m.padding_idx is not None:
                m.weight[m.padding_idx].zero_()


def costruisci_modello(conf, n_voc, n_lingue):
    m = conf['modello']
    if m['tipo'] == 'transformer':
        return ModelloTransformer(n_voc, n_lingue, m['dim'], m['teste'], m['strati_cod'], m['strati_dec'], m['ff'],
                                  m['dropout'])
    return ModelloGRU(n_voc, n_lingue, m['dim_emb'], m['dim'], m.get('strati', 1), m['dropout'], m.get('ff', 218))


def decodifica(modello, esempi, voc, dispositivo, lung_max, dim_lotto=256):
    modello.eval()
    previsioni = []
    for i in range(0, len(esempi), dim_lotto):
        src, lin, _ = lotto([(e, None) for e in esempi[i:i + dim_lotto]], dispositivo)
        for riga in modello.genera(src, lin, lung_max).tolist():
            seq = []
            for t in riga:
                if t in (FINE, PAD):
                    break
                seq.append(voc.simboli[t])
            previsioni.append(seq)
    return previsioni


def allena(conf, banco, divisione, seme, cartella_dati, uscita, dispositivo='cpu', registro=print):
    """Un allenamento con un seme: scrive in uscita/ la configurazione, le previsioni e le misure di sviluppo e prova."""
    random.seed(seme)
    torch.manual_seed(seme)
    torch.use_deterministic_algorithms(True, warn_only=True)
    lingue, serie = dati.leggi(cartella_dati, banco, divisione)
    parti = {p: [s for s in serie if s.parte == p] for p in ('train', 'dev', 'test')}
    simboli = {t for s in parti['train'] for t in s.proto} | {t for s in parti['train'] for f in s.figlie.values() for t in f}
    voc = Vocabolario(simboli | {f'<lingua:{l}>' for l in lingue})
    es = {p: [(ingresso(s, lingue, voc), [INIZIO] + [voc[t] for t in s.proto] + [FINE]) for s in v] for p, v in parti.items()}
    lung_max = max(len(s.proto) for s in parti['train']) + 5
    modello = costruisci_modello(conf, len(voc), len(lingue))
    if conf['modello'].get('xavier', True):
        xavier(modello)
    modello = modello.to(dispositivo)
    a = conf['allenamento']
    ott = torch.optim.Adam(modello.parameters(), lr=a['lr'], betas=(a.get('beta1', 0.9), a.get('beta2', 0.98)),
                           weight_decay=a.get('weight_decay', 0.0))
    passi_epoca = math.ceil(len(es['train']) / a['lotto'])
    riscaldamento, epoche = max(1, a.get('riscaldamento', 1)), a['epoche']

    def fattore(e):
        """Il passo all'epoca e (da 0): sale nel riscaldamento, poi scende linearmente fino a zero all'ultima epoca
        (come get_polynomial_decay_schedule_with_warmup nei lavori di riferimento); «costante» lo tiene fermo."""
        if e < riscaldamento:
            return (e + 1) / riscaldamento
        if a.get('discesa', 'lineare') == 'costante':
            return 1.0
        return max(1e-4, 1 - (e - riscaldamento) / max(1, epoche - riscaldamento))
    perdita = nn.CrossEntropyLoss(ignore_index=PAD)
    ordine = random.Random(seme)
    migliore, stato_migliore, inizio = None, None, time.time()
    for epoca in range(1, epoche + 1):
        for g in ott.param_groups:
            g['lr'] = a['lr'] * fattore(epoca - 1)
        modello.train()
        indici = list(range(len(es['train'])))
        ordine.shuffle(indici)
        totale = 0.0
        for i in range(0, len(indici), a['lotto']):
            src, lin, tgt = lotto([es['train'][j] for j in indici[i:i + a['lotto']]], dispositivo)
            logits = modello(src, lin, tgt[:, :-1])
            l = perdita(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
            ott.zero_grad()
            l.backward()
            if a.get('clip', 1.0):                      # null: nessun taglio dei gradienti, come Lu et al.
                nn.utils.clip_grad_norm_(modello.parameters(), a.get('clip', 1.0))
            ott.step()
            totale += l.item()
        if epoca % a.get('valuta_ogni', 1) == 0 or epoca == epoche:
            prev = decodifica(modello, [e[0] for e in es['dev']], voc, dispositivo, lung_max)
            m = misure.misura([(s.proto, p) for s, p in zip(parti['dev'], prev)])
            chiave = (m['TED'], totale)
            if migliore is None or chiave < migliore[0]:
                migliore = (chiave, epoca, m)
                stato_migliore = copy.deepcopy(modello.state_dict())
            if epoca % a.get('registra_ogni', 10) == 0:
                registro(f'  epoca {epoca}: perdita {totale / passi_epoca:.3f}, sviluppo ACC {m["ACC"]:.3f} TED {m["TED"]:.3f}'
                         f' (migliore all’epoca {migliore[1]}: TED {migliore[2]["TED"]:.3f})')
    modello.load_state_dict(stato_migliore)
    os.makedirs(uscita, exist_ok=True)
    risultati = {'banco': banco, 'divisione': divisione, 'seme': seme, 'conf': conf, 'epoca_migliore': migliore[1],
                 'secondi': round(time.time() - inizio, 1), 'dispositivo': str(dispositivo),
                 'parametri': sum(p.numel() for p in modello.parameters()), 'misure': {}}
    for p in ('dev', 'test'):
        prev = decodifica(modello, [e[0] for e in es[p]], voc, dispositivo, lung_max)
        risultati['misure'][p] = misure.misura([(s.proto, x) for s, x in zip(parti[p], prev)],
                                               ipa=dati.BANCHI[banco]['ipa'])
        with open(os.path.join(uscita, f'previsioni_{p}.tsv'), 'w', encoding='utf-8') as f:
            for s, x in zip(parti[p], prev):
                f.write(f'{s.chiave}\t{" ".join(x)}\n')
    with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
        json.dump(risultati, f, ensure_ascii=False, indent=1, sort_keys=True)
    return risultati


def riassumi(cartella):
    """La tabella dei risultati: per banco, divisione e configurazione, media ± deviazione standard sui semi."""
    gruppi = {}
    for radice, _, file in os.walk(cartella):
        if 'risultati.json' in file:
            r = json.load(open(os.path.join(radice, 'risultati.json'), encoding='utf-8'))
            gruppi.setdefault((r['banco'], r['divisione'], r['conf']['nome']), []).append(r)
    righe = ['| banco | divisione | modello | semi | ACC | TED | TER | FER | epoca migliore |', '|---|---|---|---|---|---|---|---|---|']
    for (b, d, n), rr in sorted(gruppi.items()):
        def ms(k):
            v = [r['misure']['test'][k] for r in rr if r['misure']['test'].get(k) is not None]
            if not v:
                return '–'
            m = sum(v) / len(v)
            sd = (sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5 if len(v) > 1 else 0.0
            return (f'{100 * m:.2f}% ± {100 * sd:.2f}' if k == 'ACC' else f'{m:.3f} ± {sd:.3f}').replace('.', ',')
        ep = sorted(r['epoca_migliore'] for r in rr)
        righe.append(f'| {b} | {d} | {n} | {len(rr)} | {ms("ACC")} | {ms("TED")} | {ms("TER")} | {ms("FER")} | {ep[len(ep) // 2]} |')
    return '\n'.join(righe)
