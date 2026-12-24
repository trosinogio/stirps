"""I modelli neurali della ricostruzione, rifatti da zero dalla descrizione dei lavori di riferimento (il loro codice
non ha licenza): un codificatore-decodificatore GRU con attenzione (Meloni et al. 2021) e un Transformer (Kim et al.
2023). Lo stesso ingresso per tutti e due: le forme delle lingue figlie una dopo l'altra, in un ordine fisso, ciascuna
preceduta dal segno della sua lingua e chiusa da un separatore; ogni segmento porta anche l'embedding della sua lingua.
L'uscita è la protoforma, un segmento alla volta (decodifica avida).

L'allenamento, come nei lavori di riferimento: pesi iniziali di Xavier, Adam con un passo che sale nelle epoche di
riscaldamento e poi scende linearmente, entropia incrociata, e alla fine il modello dell'epoca con la distanza di edit
media più bassa sullo sviluppo (a pari distanza, la perdita più bassa). La prova (test) si calcola una volta
sola, con quel modello. Il seme fissa l'ordine dei lotti e i pesi iniziali; su CPU due allenamenti con lo stesso seme
danno lo stesso modello, su GPU possono differire di poco (operazioni non deterministiche di CUDA). I pesi del modello
scelto vanno in modello.pt, accanto ai risultati.

Gli insiemi (valuta_insieme): più modelli già allenati decodificano insieme, e a ogni passo vale la media delle loro
probabilità. Due decodifiche: avida (un segmento alla volta, il più probabile) e a fascio, come la descrivono Lu, Wang,
Mortensen (2024): le ipotesi finite escono dal fascio, che continua con le migliori ancora aperte; alla fine vince la
log-probabilità divisa per la lunghezza (segmenti più la fine) alla alfa, e la forma vuota solo se non c'è altro.

La riclassificazione (riclassifica, poi concludi), come in Lu, Wang, Mortensen (2024): un modello dei riflessi, allenato
al contrario (dalla protoforma e dalla lingua alla forma della figlia), prova ogni candidata del fascio; il punteggio
della candidata è quello del fascio più un peso per la quota di figlie attestate che il modello ridà esatte.

    python -m ricostruzione allena --banco wikihan --divisione ufficiale --conf conf/transformer_kim.json --semi 0-19
    python -m ricostruzione insieme --banco wikihan --divisione ufficiale --conf conf/gru_lu.json --semi 20-24 --fasci 1,5
"""
import copy
import gzip
import hashlib
import json
import math
import os
import random
import subprocess
import time
import unicodedata

import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence, pad_packed_sequence

from . import dati, misure

SPECIALI = ['<pad>', '<s>', '</s>', '<unk>', '<sep>']
PAD, INIZIO, FINE, IGNOTO, SEP = range(len(SPECIALI))
# la normalizzazione per lunghezza del fascio: il valore che Lu et al. hanno scelto sullo sviluppo di WikiHan per il GRU
# (d2p_beam_search_alpha in best_hparams/d2p-wikihan-GRU_beam.pkl di cmu-llab/reranked-reconstruction)
ALFA = 0.9126
# per il latino il valore che hanno scelto per le lingue romanze nella grafia (d2p-Nromance_orto-GRU_beam.pkl)
ALFE = {'latino': 0.7079}
# la griglia della riclassificazione di Lu et al. (reranking_grid_search.py di cmu-llab/reranked-reconstruction): quante
# candidate del fascio e il peso dei riflessi (il punteggio del fascio ha peso 1)
GRIGLIA_CANDIDATE = (2, 4, 6, 8, 10)
GRIGLIA_PESI = tuple(round(0.3 * i, 1) for i in range(1, 15))
# il secondo criterio (blocco 6): non quante figlie il modello dei riflessi ridà esatte, ma quanto si aspetta quelle vere, la
# loro log-probabilità divisa per i loro segmenti; i pesi di questa scala, e il segno in coda al nome del sistema
GRIGLIA_PROBABILITA = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0)
SEGNO_PROBABILITA = '~p'


class Vocabolario:
    def __init__(self, simboli):
        self.simboli = SPECIALI + sorted(set(simboli) - set(SPECIALI))
        self.indice = {s: i for i, s in enumerate(self.simboli)}

    def __len__(self):
        return len(self.simboli)

    def __getitem__(self, s):
        return self.indice.get(s, IGNOTO)


def ingresso(s, lingue, voc, figlie=None):
    """L'ingresso di una serie: le sue figlie, o quelle date (il banco «pie» in addestramento ne toglie e ne aggiunge). In
    testa va il segno della lingua da ricostruire quando non è quella del banco, o quando non ci sono figlie."""
    figlie = s.figlie if figlie is None else figlie
    ids, ling = [], []
    if s.bersaglio or not figlie:
        ids, ling = [voc[f'<bersaglio:{s.bersaglio}>']], [0]
    for i, l in enumerate(lingue, 1):
        if l in figlie:
            seq = [voc[f'<lingua:{l}>']] + [voc[t] for t in figlie[l]] + [SEP]
            ids += seq
            ling += [i] * len(seq)
    return ids, ling


def ingresso_riflesso(proto, lingua, i, voc, bersaglio=None):
    """L'ingresso del modello dei riflessi: il segno della lingua figlia da prevedere, la protoforma e il separatore;
    ogni segmento porta l'embedding di quella lingua (i, da 1 come in ingresso()). Con il bersaglio (le serie d'aiuto del
    banco «pie») anche il segno della protolingua da cui si parte, se non è quella del banco."""
    ids = [voc[f'<lingua:{lingua}>']] + ([voc[f'<bersaglio:{bersaglio}>']] if bersaglio else []) + [voc[t] for t in proto] + [SEP]
    return ids, [i] * len(ids)


def esempi_di(serie, lingue, voc, riflessi=False):
    """Gli esempi di una parte: (ingresso, uscita con inizio e fine), le forme giuste e le chiavi delle previsioni. Per
    la ricostruzione uno per serie (dalle figlie alla protoforma); per i riflessi uno per figlia attestata (dalla
    protoforma e dalla lingua alla forma della figlia), con chiave «serie<TAB>lingua»."""
    es, oro, chiavi = [], [], []
    for s in serie:
        if not riflessi:
            es.append((ingresso(s, lingue, voc), [INIZIO] + [voc[t] for t in s.proto] + [FINE]))
            oro.append(s.proto)
            chiavi.append(s.chiave)
            continue
        for i, l in enumerate(lingue, 1):
            if l in s.figlie:
                es.append((ingresso_riflesso(s.proto, l, i, voc), [INIZIO] + [voc[t] for t in s.figlie[l]] + [FINE]))
                oro.append(s.figlie[l])
                chiavi.append(f'{s.chiave}\t{l}')
    return es, oro, chiavi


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


class Campione:
    """Gli esempi del banco «pie» (indoeuropeo.py), che cambiano a ogni epoca. Senza «campione» nella configurazione
    restano quelli del punto di partenza: le parole indoeuropee con almeno due figlie attestate, sempre intere. Con
    «campione» ogni epoca prende:

    - tutte le parole indoeuropee con una forma da cui partire, attestata o intermedia; le forme intermedie entrano una
      volta su «intermedie» (sempre, se non c'è altro), e metà delle volte ogni forma cade con probabilità «togli», così il
      modello non impara a contare su una lingua sola;
    - «nude»: per ognuna di quelle, tante parole indoeuropee senza figlie, da cui impara com'è fatta una protoforma;
    - «aiuto»: per ognuna di quelle, tante serie d'aiuto (protogermanico, protoslavo…), estratte senza ripetizioni e divise
      tra le protolingue secondo la radice quadrata di quante ne hanno, perché lo slavo non le copra tutte.

    Per il modello dei riflessi (dalla protoforma alle figlie attestate) le coppie indoeuropee e, con «aiuto», quelle delle
    protolingue intermedie nello stesso numero."""

    def __init__(self, serie, lingue, voc, conf, riflessi):
        self.lingue, self.voc, self.conf, self.riflessi = lingue, voc, conf, riflessi
        pie = [s for s in serie if s.bersaglio is None]
        self.fisse = [s for s in pie if len(s.figlie) > 1]
        if conf is not None or riflessi:
            self.fisse = [s for s in pie if s.figlie or s.intermedie and not riflessi]
        self.nude = [s for s in pie if not s.figlie and not s.intermedie]
        self.aiuti = {}
        for s in serie:
            if s.bersaglio is not None:
                self.aiuti.setdefault(s.bersaglio, []).append(s)

    def esempio(self, s, caso):
        c = self.conf
        forme = dict(s.figlie)
        if c is not None:
            if s.intermedie and (not forme or caso.random() < c['intermedie']):
                forme.update(s.intermedie)
            if len(forme) > 1 and caso.random() < 0.5:
                tenute = {l: f for l, f in forme.items() if caso.random() >= c['togli']}
                forme = tenute or dict([caso.choice(sorted(forme.items()))])
        return ingresso(s, self.lingue, self.voc, forme), [INIZIO] + [self.voc[t] for t in s.proto] + [FINE]

    def coppie(self, s):
        return [((ingresso_riflesso(s.proto, l, i, self.voc, s.bersaglio)), [INIZIO] + [self.voc[t] for t in s.figlie[l]] + [FINE])
                for i, l in enumerate(self.lingue, 1) if l in s.figlie]

    def estratte(self, quanti, caso):
        """Serie d'aiuto, in tutto circa quanti, divise tra le protolingue secondo la radice quadrata."""
        pesi = {b: len(v) ** 0.5 for b, v in self.aiuti.items()}
        out = []
        for b in sorted(self.aiuti):
            out += caso.sample(self.aiuti[b], min(len(self.aiuti[b]), round(quanti * pesi[b] / sum(pesi.values()))))
        return out

    def epoca(self, caso):
        """(gli esempi dell'epoca, i gruppi: gli esempi di ogni serie, per i lotti contati in serie)."""
        c, serie = self.conf or {}, list(self.fisse)
        if self.nude and c.get('nude') and not self.riflessi:
            serie += caso.sample(self.nude, min(len(self.nude), round(c['nude'] * len(self.fisse))))
        if self.aiuti and c.get('aiuto'):
            serie += self.estratte(c['aiuto'] * len(self.fisse), caso)
        esempi, gruppi = [], []
        for s in serie:
            nuovi = self.coppie(s) if self.riflessi else [self.esempio(s, caso)]
            gruppi.append(list(range(len(esempi), len(esempi) + len(nuovi))))
            esempi += nuovi
        return esempi, gruppi


class Insieme:
    """Gli esempi di una parte, riempiti una volta sola e tenuti sul dispositivo. Un lotto è una scelta di righe tagliata
    alla lunghezza più grande del lotto, che si calcola sulla CPU: gli stessi tensori di lotto(), senza ricostruirli e
    ricopiarli a ogni passo, e senza che la CPU aspetti la GPU per sapere le lunghezze."""

    def __init__(self, esempi, dispositivo):
        self.lung_src = [len(e[0][0]) for e in esempi]
        self.lung_tgt = [len(e[1]) if e[1] is not None else 0 for e in esempi]
        self.src, self.lin, self.tgt = lotto(esempi, dispositivo)
        self.dispositivo = dispositivo

    def __len__(self):
        return len(self.lung_src)

    def lotti(self, indici, dim):
        """I lotti nell'ordine degli indici, dim alla volta."""
        return self.lotti_di([indici[i:i + dim] for i in range(0, len(indici), dim)])

    def lotti_di(self, gruppi):
        """Un lotto per ogni lista di indici (anche di lunghezze diverse): (src, lin, tgt, lunghezze delle sorgenti sulla
        CPU); gli indici vanno sul dispositivo con una copia sola."""
        tutti = torch.tensor([j for g in gruppi for j in g], dtype=torch.long, device=self.dispositivo)
        inizio = 0
        for parte in gruppi:
            s = max(self.lung_src[j] for j in parte)
            t = max(1, max(self.lung_tgt[j] for j in parte))
            idx = tutti[inizio:inizio + len(parte)]
            inizio += len(parte)
            yield (self.src[idx, :s], self.lin[idx, :s], self.tgt[idx, :t],
                   torch.tensor([self.lung_src[j] for j in parte], dtype=torch.long))


def per_lunghezza(indici, dim, lunghezze, caso, quanti=20):
    """I lotti del banco «pie», dove una serie ha da 1 a oltre 200 segmenti: gli indici già mescolati si ordinano per
    lunghezza a gruppi di quanti lotti, e poi si mescolano i lotti. I posti vuoti passano dall'85% a un terzo."""
    lotti = []
    for i in range(0, len(indici), dim * quanti):
        vicini = sorted(indici[i:i + dim * quanti], key=lambda j: lunghezze[j])
        lotti += [vicini[k:k + dim] for k in range(0, len(vicini), dim)]
    caso.shuffle(lotti)
    return lotti


def posizionale(n, d):
    pe = torch.zeros(n, d)
    pos = torch.arange(n).unsqueeze(1).float()
    div = torch.exp(torch.arange(0, d, 2).float() * (-math.log(10000.0) / d))
    pe[:, 0::2] = torch.sin(pos * div)
    pe[:, 1::2] = torch.cos(pos * div[: d // 2])
    return pe


def posizioni_per_figlia(lin):
    """La posizione di ogni segmento dentro la sua figlia: riparte da zero dove cambia la lingua."""
    j = torch.arange(lin.size(1), device=lin.device).expand_as(lin)
    comincia = torch.ones_like(lin, dtype=torch.bool)
    comincia[:, 1:] = lin[:, 1:] != lin[:, :-1]
    return j - torch.where(comincia, j, 0).cummax(1).values


class ModelloTransformer(nn.Module):
    """Il Transformer di Kim et al. (2023). Le opzioni servono al modello dei riflessi della riclassificazione di Lu et
    al., il Transformer di Arora et al. (2023, «JambuTransformer»): prenorm (la normalizzazione prima di ogni
    sottostrato, e una alla fine del codificatore e del decodificatore), embedding_separati (uno per l'ingresso e uno
    per l'uscita), lingua=False (la lingua entra solo come segno in testa, senza l'embedding su ogni segmento),
    dropout_attenzione (fisso nell'attenzione: 0,1 in Jambu). E al DPD (dpd.py): tabella (gli embedding dei segmenti
    condivisi con un'altra rete) e stile_dpd (la normalizzazione alla fine di codificatore e decodificatore, le posizioni
    che ripartono a ogni figlia, l'embedding della lingua scalato e aggiunto dopo il dropout). Senza opzioni i pesi hanno
    gli stessi nomi di prima, e i modelli già allenati si caricano."""

    def __init__(self, n_voc, n_lingue, dim=128, teste=8, strati_cod=2, strati_dec=5, ff=647, dropout=0.17,
                 lung_max=512, prenorm=False, embedding_separati=False, lingua=True, dropout_attenzione=None,
                 tabella=None, stile_dpd=False):
        super().__init__()
        self.dim, self.stile_dpd = dim, stile_dpd
        self.emb = nn.Embedding(n_voc, dim, padding_idx=PAD) if tabella is None else tabella
        self.emb_uscita = nn.Embedding(n_voc, dim, padding_idx=PAD) if embedding_separati else None
        self.lingua = nn.Embedding(n_lingue + 1, dim, padding_idx=0) if lingua else None
        self.register_buffer('pos', posizionale(lung_max, dim), persistent=False)
        strato_cod = nn.TransformerEncoderLayer(dim, teste, ff, dropout, batch_first=True, norm_first=prenorm)
        strato_dec = nn.TransformerDecoderLayer(dim, teste, ff, dropout, batch_first=True, norm_first=prenorm)
        if dropout_attenzione is not None:              # le copie degli strati lo ereditano
            strato_cod.self_attn.dropout = dropout_attenzione
            strato_dec.self_attn.dropout = strato_dec.multihead_attn.dropout = dropout_attenzione
        finale = prenorm or stile_dpd
        self.cod = nn.TransformerEncoder(strato_cod, strati_cod, norm=nn.LayerNorm(dim) if finale else None,
                                         enable_nested_tensor=False)
        self.dec = nn.TransformerDecoder(strato_dec, strati_dec, norm=nn.LayerNorm(dim) if finale else None)
        self.fuori = nn.Linear(dim, n_voc)
        self.drop = nn.Dropout(dropout)

    def vettori(self, ids):
        """Gli embedding dei segmenti come entrano nella rete."""
        return self.emb(ids) * math.sqrt(self.dim)

    def codifica(self, src, lin):
        x = self.vettori(src)
        if self.stile_dpd:
            x = self.drop(x + self.pos[posizioni_per_figlia(lin)])
            if self.lingua is not None:
                x = x + self.lingua(lin) * math.sqrt(self.dim)
        else:
            if self.lingua is not None:
                x = x + self.lingua(lin)
            x = self.drop(x + self.pos[: src.size(1)])
        return self.cod(x, src_key_padding_mask=src.eq(PAD))

    def stati(self, memoria, maschera, tgt):
        """Gli stati finali del decodificatore, con l'uscita forzata; maschera: i posti da ignorare della memoria."""
        y = (self.emb_uscita or self.emb)(tgt) * math.sqrt(self.dim) + self.pos[: tgt.size(1)]
        causale = torch.triu(torch.ones(tgt.size(1), tgt.size(1), dtype=torch.bool, device=tgt.device), 1)
        return self.dec(self.drop(y), memoria, tgt_mask=causale, tgt_is_causal=True,
                        tgt_key_padding_mask=tgt.eq(PAD), memory_key_padding_mask=maschera)

    def decodifica(self, memoria, src, tgt):
        return self.fuori(self.stati(memoria, src.eq(PAD), tgt))

    def forzata(self, src, lin, tgt_in, lung=None):
        """(logit, stati finali del decodificatore) con l'uscita forzata."""
        h = self.stati(self.codifica(src, lin), src.eq(PAD), tgt_in)
        return self.fuori(h), h

    def forzata_da_vettori(self, x, maschera, tgt_in, lung=None):
        """Come forzata(), ma l'ingresso è già in vettori (il ponte del DPD): i logit."""
        memoria = self.cod(self.drop(x + self.pos[: x.size(1)]), src_key_padding_mask=maschera)
        return self.fuori(self.stati(memoria, maschera, tgt_in))

    def forward(self, src, lin, tgt_in, lung=None):
        return self.decodifica(self.codifica(src, lin), src, tgt_in)

    def stato_iniziale(self, src, lin, lung=None):
        """Lo stato della decodifica a passi: la memoria del codificatore e il prefisso già scritto (all'inizio vuoto)."""
        return {'memoria': self.codifica(src, lin), 'src': src, 'prefisso': src.new_empty((src.size(0), 0))}

    def logp(self, stato, y):
        """Un passo: y è l'ultimo segmento scritto (all'inizio il segno d'inizio); le log-probabilità del prossimo."""
        prefisso = torch.cat([stato['prefisso'], y.unsqueeze(1)], 1)
        return (self.decodifica(stato['memoria'], stato['src'], prefisso)[:, -1].log_softmax(-1),
                {**stato, 'prefisso': prefisso})

    @torch.no_grad()
    def genera(self, src, lin, lung_max, lung=None):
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


class EmbeddingComposto(nn.Module):
    """L'embedding di un segmento come somma del suo e di quelli delle sue parti, la lettera e i segni (é = e + accento, bʰ =
    b + aspirazione, h₂ = h + ₂): con poche serie e molte lingue, ciò che si impara su un segno vale per tutti i segmenti che
    lo portano. I segni delle lingue e gli speciali non hanno parti."""

    def __init__(self, simboli, dim):
        super().__init__()
        parti = [set() if s in SPECIALI or s.startswith('<') else set(unicodedata.normalize('NFD', s)) for s in simboli]
        indice = {c: i for i, c in enumerate(sorted(set().union(*parti)))}
        m = torch.zeros(len(simboli), len(indice))
        for i, p in enumerate(parti):
            for c in p:
                m[i, indice[c]] = 1.0
        self.register_buffer('composizione', m, persistent=False)
        self.intero = nn.Embedding(len(simboli), dim, padding_idx=PAD)
        self.parti = nn.Parameter(torch.empty(len(indice), dim))

    def forward(self, ids):
        return self.intero(ids) + nn.functional.embedding(ids, self.composizione @ self.parti)


class Incorporamento(nn.Module):
    """Il segmento e la sua lingua: i due embedding affiancati e riportati alla dimensione di uno."""

    def __init__(self, n_voc, n_lingue, dim, tabella=None):
        super().__init__()
        self.segmento = nn.Embedding(n_voc, dim, padding_idx=PAD) if tabella is None else tabella
        self.lingua = nn.Embedding(n_lingue + 2, dim, padding_idx=0)
        self.unisci = nn.Linear(2 * dim, dim)

    def forward(self, ids, lingue):
        return self.unisci(torch.cat([self.segmento(ids), self.lingua(lingue)], -1))


class SoloSegmento(nn.Module):
    """Il segmento senza la lingua: la rete dei riflessi del DPD con la GRU."""

    def __init__(self, tabella):
        super().__init__()
        self.segmento = tabella

    def forward(self, ids, lingue=None):
        return self.segmento(ids)


class ModelloGRU(nn.Module):
    """Codificatore-decodificatore GRU, come lo descrivono Meloni et al. (2021) e Lu, Wang, Mortensen (2024): ogni
    segmento porta la sua lingua (le figlie in ingresso; in uscita il segno d'inizio la lingua «separatore», gli altri
    la protolingua); l'attenzione confronta lo stato del decodificatore con gli stati del codificatore e somma, pesati,
    gli stati più l'ingresso (una connessione residua); il decodificatore riceve a ogni passo anche il contesto del
    passo prima; un percettrone a due strati nascosti classifica la somma di uscita e contesto. Il dropout cade
    sull'ingresso (anche quello che entra nei valori dell'attenzione), sugli stati del codificatore, sull'ingresso e
    sull'uscita del decodificatore, non sul contesto: senza il dropout sui valori dell'attenzione il modello impara a
    memoria (sulla prova di WikiHan il 48,1% invece del 55%, seme 0). Per il DPD (dpd.py): tabella (gli embedding dei
    segmenti condivisi con un'altra rete) e lingua=False (i soli segmenti)."""

    def __init__(self, n_voc, n_lingue, dim_emb=509, dim=81, strati=1, dropout=0.4, ff=218, tabella=None, lingua=True):
        super().__init__()
        self.dim = dim
        self.proto = n_lingue + 1                       # l'indice di lingua della protolingua
        self.separatore = n_lingue + 2                  # e quello del segno d'inizio
        self.emb = Incorporamento(n_voc, n_lingue + 1, dim_emb, tabella) if lingua else SoloSegmento(tabella)
        self.cod = nn.GRU(dim_emb, dim, num_layers=strati, batch_first=True)
        self.dec = nn.GRU(dim_emb + dim, dim, num_layers=strati, batch_first=True)
        self.q = nn.Linear(dim, dim, bias=False)
        self.k = nn.Linear(dim, dim, bias=False)
        self.v = nn.Linear(dim_emb, dim, bias=False)
        self.classifica = nn.Sequential(nn.Linear(dim, 2 * ff), nn.ReLU(), nn.Linear(2 * ff, ff), nn.ReLU(),
                                        nn.Linear(ff, n_voc, bias=False))
        self.drop = nn.Dropout(dropout)

    def vettori(self, ids):
        """Gli embedding dei segmenti come entrano nella rete dei riflessi (senza la lingua)."""
        return self.emb(ids)

    def codifica(self, src, lin, lung=None):
        return self.codifica_vettori(self.drop(self.emb(src, lin)), src.ne(PAD).sum(1).cpu() if lung is None else lung)

    def codifica_vettori(self, x, lung):
        out, stato = self.cod(pack_padded_sequence(x, lung, batch_first=True, enforce_sorted=False))
        out, _ = pad_packed_sequence(out, batch_first=True, total_length=x.size(1))
        out = self.drop(out)
        valori = self.v(x) + self.k(out)
        return out, valori, stato

    def passo(self, y, stato, ctx, memoria):
        """Un passo del decodificatore, per la decodifica: (logit, stato, contesto)."""
        chiavi, valori, maschera = memoria
        lingua = torch.where(y.eq(INIZIO), self.separatore, self.proto)
        o, stato = self.dec(self.drop(torch.cat([self.emb(y, lingua), ctx], -1)), stato)
        punteggi = torch.bmm(self.q(o), chiavi.transpose(1, 2)).masked_fill(maschera.unsqueeze(1), -1e9)
        ctx = torch.bmm(punteggi.softmax(-1), valori)
        return self.classifica(self.drop(o) + ctx), stato, ctx

    def inizio(self, src, lin, lung=None):
        chiavi, valori, stato = self.codifica(src, lin, lung)
        return (chiavi, valori, src.eq(PAD)), stato, stato[-1].unsqueeze(1)

    def stato_iniziale(self, src, lin, lung=None):
        """Lo stato della decodifica a passi; «stato», quello nascosto della GRU, ha le righe sulla seconda dimensione."""
        (chiavi, valori, maschera), stato, ctx = self.inizio(src, lin, lung)
        return {'chiavi': chiavi, 'valori': valori, 'maschera': maschera, 'stato': stato, 'ctx': ctx}

    def logp(self, s, y):
        lo, stato, ctx = self.passo(y.unsqueeze(1), s['stato'], s['ctx'], (s['chiavi'], s['valori'], s['maschera']))
        return lo[:, -1].log_softmax(-1), {**s, 'stato': stato, 'ctx': ctx}

    def forward(self, src, lin, tgt_in, lung=None):
        return self.forzata(src, lin, tgt_in, lung)[0]

    def forzata(self, src, lin, tgt_in, lung=None):
        """(logit, uscite della GRU del decodificatore) con l'uscita forzata."""
        return self.scorri(*self.inizio(src, lin, lung), tgt_in)

    def forzata_da_vettori(self, x, maschera, tgt_in, lung=None):
        """Come forzata(), ma l'ingresso è già in vettori (il ponte del DPD): i logit."""
        chiavi, valori, stato = self.codifica_vettori(self.drop(x), lung)
        return self.scorri((chiavi, valori, maschera), stato, stato[-1].unsqueeze(1), tgt_in)[0]

    def scorri(self, memoria, stato, ctx, tgt_in):
        """Il decodificatore su tutta l'uscita forzata: gli stessi calcoli di passo(), ma nel ciclo restano solo la GRU e
        l'attenzione; gli embedding e il classificatore si fanno una volta per tutti i posti (sulla scheda, dove il tempo
        se ne va nel lanciare le operazioni, quasi la metà)."""
        chiavi, valori, maschera = memoria
        chiavi, maschera = chiavi.transpose(1, 2), maschera.unsqueeze(1)
        dentro = self.emb(tgt_in, torch.where(tgt_in.eq(INIZIO), self.separatore, self.proto))
        uscite, contesti = [], []
        for y in dentro.split(1, 1):
            o, stato = self.dec(self.drop(torch.cat([y, ctx], -1)), stato)
            ctx = torch.bmm(torch.bmm(self.q(o), chiavi).masked_fill(maschera, -1e9).softmax(-1), valori)
            uscite.append(o)
            contesti.append(ctx)
        o = self.drop(torch.cat(uscite, 1))
        return self.classifica(o + torch.cat(contesti, 1)), o

    @torch.no_grad()
    def genera(self, src, lin, lung_max, lung=None):
        memoria, stato, ctx = self.inizio(src, lin, lung)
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
    """L'inizializzazione di Xavier per tutte le matrici, come Kim et al. e Lu et al.; l'embedding del riempimento a zero.
    Il ponte del DPD resta com'è, con l'inizializzazione di PyTorch."""
    for nome, p in modello.named_parameters():
        if p.dim() > 1 and not nome.startswith('ponte.'):
            nn.init.xavier_uniform_(p)
    with torch.no_grad():
        for m in modello.modules():
            if isinstance(m, nn.Embedding) and m.padding_idx is not None:
                m.weight[m.padding_idx].zero_()


def costruisci_modello(conf, n_voc, n_lingue, simboli=None):
    m = conf['modello']
    composto = EmbeddingComposto(simboli, m.get('dim_emb', m['dim'])) if m.get('composto') else None
    if m['tipo'] == 'dpd':
        from . import dpd
        return dpd.ModelloDPD(n_voc, n_lingue, m)
    if m['tipo'] == 'transformer':
        return ModelloTransformer(n_voc, n_lingue, m['dim'], m['teste'], m['strati_cod'], m['strati_dec'], m['ff'],
                                  m['dropout'], prenorm=m.get('prenorm', False),
                                  embedding_separati=m.get('embedding_separati', False), lingua=m.get('lingua', True),
                                  dropout_attenzione=m.get('dropout_attenzione'), tabella=composto)
    return ModelloGRU(n_voc, n_lingue, m['dim_emb'], m['dim'], m.get('strati', 1), m['dropout'], m.get('ff', 218), composto)


def versione_codice():
    """Il commit del codice, con «+modifiche» se la copia di lavoro è cambiata: per sapere da che codice viene un
    risultato."""
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        c = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=radice, capture_output=True, text=True, timeout=10)
        m = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=radice, capture_output=True,
                           text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    commit = c.stdout.strip()
    return (commit + ('+modifiche' if m.stdout.strip() else '')) if c.returncode == 0 and commit else None


def decodifica(modello, esempi, voc, dispositivo, lung_max, dim_lotto=256):
    """esempi: una lista di ingressi (ids, lingue) o un Insieme già sul dispositivo."""
    modello.eval()
    if not isinstance(esempi, Insieme):
        esempi = Insieme([(e, None) for e in esempi], dispositivo)
    previsioni = []
    for src, lin, _, lung in esempi.lotti(list(range(len(esempi))), dim_lotto):
        for riga in modello.genera(src, lin, lung_max, lung).tolist():
            seq = []
            for t in riga:
                if t in (FINE, PAD):
                    break
                seq.append(voc.simboli[t])
            previsioni.append(seq)
    return previsioni


def seleziona(stato, righe):
    """Le righe scelte di uno stato di decodifica (lo stato nascosto della GRU ha le righe sulla seconda dimensione)."""
    return {k: v.index_select(1 if k == 'stato' else 0, righe) for k, v in stato.items()}


def media_logp(modelli, stati, y):
    """Un passo di tutti i modelli: il logaritmo della media delle loro probabilità, e gli stati nuovi."""
    lps, nuovi = zip(*(m.logp(s, y) for m, s in zip(modelli, stati)))
    lp = lps[0] if len(lps) == 1 else torch.logsumexp(torch.stack(lps), 0) - math.log(len(lps))
    return lp, list(nuovi)


@torch.no_grad()
def avido(modelli, src, lin, lung, lung_max):
    """La decodifica avida di un insieme: a ogni passo il segmento con la media delle probabilità più alta. Con un
    modello solo dà le stesse uscite di genera()."""
    stati = [m.stato_iniziale(src, lin, lung) for m in modelli]
    y = torch.full((src.size(0),), INIZIO, dtype=torch.long, device=src.device)
    finito = torch.zeros(src.size(0), dtype=torch.bool, device=src.device)
    out = []
    for _ in range(lung_max):
        lp, stati = media_logp(modelli, stati, y)
        y = lp.argmax(-1).masked_fill(finito, PAD)
        out.append(y)
        finito |= y.eq(FINE)
        if finito.all():
            break
    return torch.stack(out, 1)


@torch.no_grad()
def cerca(modelli, src, lin, lung, lung_max, fascio, alfa=ALFA):
    """La ricerca a fascio di un insieme (o di un modello solo). A ogni passo, delle 2·fascio estensioni migliori quelle
    che finiscono escono dal fascio tra le candidate, e il fascio continua con le fascio migliori ancora aperte (tra le
    2·fascio ce ne sono sempre abbastanza: ogni ipotesi ha una sola fine). Alla fine le candidate si ordinano per
    log-probabilità / lunghezza^alfa, la lunghezza contando anche la fine; la forma vuota vale solo se non c'è altro, e
    se nessuna ipotesi è finita entro lung_max passi valgono quelle aperte. Per ogni serie le prime fascio candidate:
    [(punteggio normalizzato, log-probabilità, segmenti senza la fine)]."""
    b, k, d = src.size(0), fascio, src.device
    stati = [seleziona(m.stato_iniziale(src, lin, lung), torch.arange(b, device=d).repeat_interleave(k)) for m in modelli]
    punteggi = torch.full((b, k), float('-inf'), device=d)
    punteggi[:, 0] = 0.0                                # all'inizio un'ipotesi sola per serie
    seq = torch.empty((b * k, 0), dtype=torch.long, device=d)
    y = torch.full((b * k,), INIZIO, dtype=torch.long, device=d)
    base = torch.arange(b, device=d).unsqueeze(1) * k
    finite = [[] for _ in range(b)]
    for _ in range(lung_max):
        lp, stati = media_logp(modelli, stati, y)
        v = lp.size(1)
        migliori, idx = (punteggi.reshape(-1, 1) + lp).reshape(b, k * v).topk(2 * k, dim=1)
        origine, token = idx // v, idx % v
        fine = token.eq(FINE)
        nuove = fine & torch.isfinite(migliori)
        if nuove.any():
            bb, jj = nuove.nonzero(as_tuple=True)
            prefissi = seq[base[bb, 0] + origine[bb, jj]].tolist()
            for i, pref, p in zip(bb.tolist(), prefissi, migliori[bb, jj].tolist()):
                finite[i].append((p, pref + [FINE]))
        punteggi, pos = migliori.masked_fill(fine, float('-inf')).topk(k, dim=1)
        scelte = (base + origine.gather(1, pos)).reshape(-1)
        y = token.gather(1, pos).reshape(-1)
        stati = [seleziona(s, scelte) for s in stati]
        seq = torch.cat([seq[scelte], y.unsqueeze(1)], 1)
        if not torch.isfinite(punteggi).any():
            break
    aperte_p, aperte_s = punteggi.reshape(-1).tolist(), seq.tolist()
    out = []
    for i in range(b):
        cand = finite[i] or [(aperte_p[i * k + j], aperte_s[i * k + j]) for j in range(k)
                             if math.isfinite(aperte_p[i * k + j])]
        cand = [c for c in cand if len(c[1]) > 1] or cand
        cand = sorted(((p / len(s) ** alfa, p, s) for p, s in cand), key=lambda c: -c[0])[:k]
        out.append([(n, p, [t for t in s if t != FINE]) for n, p, s in cand])
    return out


def simboli_di(riga, voc):
    seq = []
    for t in riga:
        if t in (FINE, PAD):
            break
        seq.append(voc.simboli[t])
    return seq


def decodifica_insieme(modelli, insieme, voc, lung_max, fascio=1, alfa=ALFA, dim_lotto=128):
    """Le previsioni di un insieme su un Insieme di esempi; con il fascio anche le candidate di ogni serie."""
    for m in modelli:
        m.eval()
    previsioni, candidati = [], []
    for src, lin, _, lung in insieme.lotti(list(range(len(insieme))), dim_lotto):
        if fascio == 1:
            previsioni += [simboli_di(r, voc) for r in avido(modelli, src, lin, lung, lung_max).tolist()]
            continue
        for cand in cerca(modelli, src, lin, lung, lung_max, fascio, alfa):
            cand = [(n, p, simboli_di(s, voc)) for n, p, s in cand]
            previsioni.append(cand[0][2] if cand else [])
            candidati.append(cand)
    return previsioni, (candidati if fascio > 1 else None)


def salva_pesi(percorso, modello, conf, voc, lingue, lung_max):
    """I pesi e quanto serve a ricostruire il modello; la scrittura passa da un file temporaneo, così chi aspetta il
    file (la coda, per un insieme) non lo trova mai a metà."""
    torch.save({'conf': conf, 'stato': {k: v.detach().cpu() for k, v in modello.state_dict().items()},
                'simboli': voc.simboli, 'lingue': lingue, 'lung_max': lung_max}, percorso + '.tmp')
    os.replace(percorso + '.tmp', percorso)


def carica(percorso, dispositivo='cpu'):
    """Un modello dai suoi pesi: (modello in valutazione, dati del file)."""
    c = torch.load(percorso, map_location='cpu', weights_only=True)
    modello = costruisci_modello(c['conf'], len(c['simboli']), len(c['lingue']), c['simboli'])
    modello.load_state_dict(c['stato'])
    return modello.to(dispositivo).eval(), c


def valuta_insieme(percorsi, banco, divisione, cartella_dati, uscita, fasci=(1, 5), alfa=ALFA, dispositivo='cpu',
                   tipo=None, membri=None, dim_lotto=128):
    """Un insieme di modelli già allenati (i loro modello.pt) su sviluppo e prova, per ogni ampiezza del fascio (1:
    avida): in uscita/fascio<k>/ le misure, le previsioni e, con il fascio, le candidate (chiave, posto, punteggio
    normalizzato, log-probabilità, segmenti)."""
    inizio = time.time()
    caricati = [carica(p, dispositivo) for p in percorsi]
    modelli, c0 = [m for m, _ in caricati], caricati[0][1]
    lingue, serie = dati.leggi(cartella_dati, banco, divisione)
    for p, (_, c) in zip(percorsi, caricati):
        if c['simboli'] != c0['simboli'] or c['lingue'] != lingue or c['lung_max'] != c0['lung_max']:
            raise ValueError(f'{p}: vocabolario, lingue o lunghezza massima diversi dagli altri membri o dal banco')
    voc, lung_max = Vocabolario(c0['simboli']), c0['lung_max']
    parti = {p: v for p in ('dev', 'test', 'altre') if (v := [s for s in serie if s.parte == p])}
    insiemi = {p: Insieme([(ingresso(s, lingue, voc), None) for s in v], dispositivo) for p, v in parti.items()}
    if banco == 'pie' and 'test' in parti:              # descrittivo: la prova con in più le protolingue intermedie
        parti['test_intermedie'] = parti['test']
        insiemi['test_intermedie'] = Insieme([(ingresso(s, lingue, voc, {**s.figlie, **s.intermedie}), None)
                                              for s in parti['test']], dispositivo)
    esiti = {}
    for k in fasci:
        cartella = os.path.join(uscita, f'fascio{k}')
        os.makedirs(cartella, exist_ok=True)
        r = {'banco': banco, 'divisione': divisione, 'tipo': tipo, 'membri': membri, 'fascio': k,
             'alfa': alfa if k > 1 else None, 'dispositivo': str(dispositivo), 'codice': versione_codice(), 'misure': {}}
        for p in parti:
            prev, cand = decodifica_insieme(modelli, insiemi[p], voc, lung_max, k, alfa, dim_lotto)
            r['misure'][p] = misure.misura([(s.proto, x) for s, x in zip(parti[p], prev)], ipa=dati.BANCHI[banco]['ipa'])
            with open(os.path.join(cartella, f'previsioni_{p}.tsv'), 'w', encoding='utf-8') as f:
                for s, x in zip(parti[p], prev):
                    f.write(f'{s.chiave}\t{" ".join(x)}\n')
            if cand is not None:
                with gzip.open(os.path.join(cartella, f'candidate_{p}.tsv.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
                    for s, cc in zip(parti[p], cand):
                        for i, (n, lp, x) in enumerate(cc, 1):
                            f.write(f'{s.chiave}\t{i}\t{n:.5f}\t{lp:.5f}\t{" ".join(x)}\n')
        r['secondi'] = round(time.time() - inizio, 1)
        with open(os.path.join(cartella, 'risultati.json'), 'w', encoding='utf-8') as f:
            json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)
        esiti[k] = r
    return esiti


def rete_dei_riflessi(modello):
    """(la rete che dalla protoforma prevede le figlie, la funzione che ne scrive l'ingresso): il modello dei riflessi
    stesso, o la rete dei riflessi dentro un DPD."""
    if getattr(modello, 'p2d', None) is not None:
        from . import dpd
        return modello.p2d, dpd.ingresso_riflesso
    return modello, ingresso_riflesso


def misura_riflessi(modello, voc, lingue, serie, dispositivo, lung_max):
    """Quanto la rete dei riflessi ridà le figlie attestate partendo dalla protoforma giusta (decodifica avida)."""
    rete, scrivi = rete_dei_riflessi(modello)
    figlie = [(s.proto, l, i, s.figlie[l]) for s in serie for i, l in enumerate(lingue, 1) if l in s.figlie]
    prev = decodifica(rete, [scrivi(p, l, i, voc) for p, l, i, _ in figlie], voc, dispositivo, lung_max)
    m = misure.misura([(f, x) for (_, _, _, f), x in zip(figlie, prev)])
    return {k: m[k] for k in ('n', 'ACC', 'TED')}


@torch.no_grad()
def logp_riflessi(modello, voc, lingue, coppie, dispositivo, dim_lotto=512):
    """coppie: [(protoforma candidata, lingua, forma della figlia)] → [(log-probabilità della forma, segmenti contati)]:
    quanto il modello dei riflessi si aspetta quella forma da quella protoforma, con la forzatura dell'insegnante, la
    fine compresa."""
    modello.eval()
    modello, scrivi = rete_dei_riflessi(modello)
    indice = {l: i for i, l in enumerate(lingue, 1)}
    insieme = Insieme([(scrivi(c, l, indice[l], voc), [INIZIO] + [voc[t] for t in f] + [FINE])
                       for c, l, f in coppie], dispositivo)
    out = []
    for src, lin, tgt, lung in insieme.lotti(list(range(len(insieme))), dim_lotto):
        lp = modello(src, lin, tgt[:, :-1], lung).log_softmax(-1).gather(-1, tgt[:, 1:].unsqueeze(-1)).squeeze(-1)
        maschera = tgt[:, 1:].ne(PAD)
        out += list(zip(lp.masked_fill(~maschera, 0.0).sum(1).tolist(), maschera.sum(1).tolist()))
    return out


def leggi_candidate(percorso):
    """Le candidate salvate da valuta_insieme: {chiave: [(punteggio normalizzato, log-probabilità, segmenti)]}, in
    ordine di posto."""
    out = {}
    with gzip.open(percorso, 'rt', encoding='utf-8') as f:
        for riga in f:
            chiave, posto, n, lp, seg = riga.rstrip('\n').split('\t')
            out.setdefault(chiave, []).append((int(posto), float(n), float(lp), seg.split(' ') if seg else []))
    return {k: [(n, lp, s) for _, n, lp, s in sorted(v)] for k, v in out.items()}


def scegli(candidate, b, peso):
    """La riclassificazione di una serie: tra le prime b candidate [(punteggio normalizzato del fascio, figlie ridate
    esatte, figlie attestate, segmenti)] vale il punteggio più alto + peso × ridate / attestate; a pari punteggio la
    prima (la migliore del fascio). Senza candidate, la forma vuota. Con il criterio della probabilità al posto delle
    figlie ridate c'è la log-probabilità di quelle vere, e al posto delle attestate i loro segmenti."""
    migliore = None
    for n, giuste, attestate, seg in candidate[:b]:
        s = n + peso * giuste / attestate
        if migliore is None or s > migliore[0]:
            migliore = (s, seg)
    return migliore[1] if migliore else []


def ottimo(sviluppo, pesi=GRIGLIA_PESI):
    """La griglia di candidate e pesi su [(oro, candidate della serie)]: ([[b, peso, ACC]], la voce migliore; a pari
    esattezza b e poi peso più piccoli)."""
    griglia = [[b, w, sum(scegli(lista, b, w) == oro for oro, lista in sviluppo) / len(sviluppo)]
               for b in GRIGLIA_CANDIDATE for w in pesi]
    return griglia, max(griglia, key=lambda g: (g[2], -g[0], -g[1]))


def media_degli_ottimi(ottimi):
    """b e peso di un sistema: la media degli ottimi [b, peso, …] dei suoi gruppi, b arrotondato con la metà in su."""
    return (math.floor(sum(o[0] for o in ottimi) / len(ottimi) + 0.5 + 1e-9), sum(o[1] for o in ottimi) / len(ottimi))


def scrivi_json(percorso, r):
    """Un risultato in JSON, scritto in un file temporaneo e poi rinominato: chi lo aspetta non lo trova mai a metà."""
    with open(percorso + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(percorso + '.tmp', percorso)


def riclassifica(file_candidate, pesi_riflessi, banco, divisione, cartella_dati, uscita, dispositivo='cpu', tipo=None,
                 membri=None, base=None, riflesso=None, dim_lotto=1024):
    """La prima metà della riclassificazione di Lu, Wang, Mortensen (2024), per un gruppo. Per ogni candidata del fascio
    e ogni figlia attestata, il modello dei riflessi decodifica (avido) la forma della figlia partendo dalla candidata:
    in uscita/riflessi_<parte>.tsv.gz quante figlie ridà esatte, e per le analisi la log-probabilità delle forme vere.
    Sullo sviluppo l'esattezza per ogni b e peso della griglia, e l'ottimo del gruppo (a pari esattezza b e peso più
    piccoli), in uscita/griglia.json. b e peso del sistema, la media degli ottimi dei suoi gruppi, li fissa concludi()."""
    inizio = time.time()
    modello, c = carica(pesi_riflessi, dispositivo)
    voc = Vocabolario(c['simboli'])
    lingue, serie = dati.leggi(cartella_dati, banco, divisione)
    if c['lingue'] != lingue:
        raise ValueError(f'{pesi_riflessi}: lingue diverse da quelle del banco')
    if c['conf'].get('compito') != 'riflessi' and getattr(modello, 'p2d', None) is None:
        raise ValueError(f'{pesi_riflessi}: non è un modello dei riflessi né un DPD')
    rete, scrivi = rete_dei_riflessi(modello)
    lung_max = max(len(f) for s in serie if s.parte == 'train' for f in s.figlie.values()) + 5
    indice = {l: i for i, l in enumerate(lingue, 1)}
    os.makedirs(uscita, exist_ok=True)
    sviluppo = []
    for p in file_candidate:
        parte = [s for s in serie if s.parte == p]
        cand = leggi_candidate(file_candidate[p])
        coppie = sorted({(tuple(x[2]), l) for s in parte for x in cand.get(s.chiave, []) for l in s.figlie})
        ridate = dict(zip(coppie, decodifica(rete, [scrivi(list(x), l, indice[l], voc) for x, l in coppie], voc,
                                             dispositivo, lung_max, dim_lotto)))
        lp = iter(logp_riflessi(modello, voc, lingue, [(x[2], l, f) for s in parte for x in cand.get(s.chiave, [])
                                                       for l, f in s.figlie.items()], dispositivo, dim_lotto))
        with gzip.open(os.path.join(uscita, f'riflessi_{p}.tsv.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
            for s in parte:
                lista = []
                for i, (n, lpf, seg) in enumerate(cand.get(s.chiave, []), 1):
                    giuste = sum(ridate[(tuple(seg), l)] == forma for l, forma in s.figlie.items())
                    somma = sum(next(lp)[0] for _ in s.figlie)
                    f.write(f'{s.chiave}\t{i}\t{n:.5f}\t{lpf:.5f}\t{giuste}\t{len(s.figlie)}\t{somma:.4f}\t{" ".join(seg)}\n')
                    lista.append((n, giuste, len(s.figlie), seg))
                if p == 'dev':
                    sviluppo.append((s.proto, lista))
    griglia, migliore = ottimo(sviluppo)
    r = {'banco': banco, 'divisione': divisione, 'tipo': tipo, 'membri': membri, 'base': base, 'riflesso': riflesso,
         'fascio': fascio_di(file_candidate['dev']), 'griglia': griglia, 'ottimo': migliore,
         'dispositivo': str(dispositivo), 'codice': versione_codice(), 'secondi': round(time.time() - inizio, 1)}
    scrivi_json(os.path.join(uscita, 'griglia.json'), r)
    return r


def fascio_di(percorso):
    """Il fascio delle candidate, dalla loro cartella (fascio<k>)."""
    return int(os.path.basename(os.path.dirname(percorso))[len('fascio'):])


def leggi_riflessi(percorso, segmenti=None):
    """riflessi_<parte>.tsv.gz: {chiave: [(punteggio normalizzato, ridate, attestate, segmenti)]}, in ordine di posto. Con
    segmenti ({chiave: quanti ne hanno in tutto le figlie, la fine compresa}) al posto di ridate e attestate vanno la
    log-probabilità delle figlie vere e quel numero: il criterio della probabilità."""
    out = {}
    with gzip.open(percorso, 'rt', encoding='utf-8') as f:
        for riga in f:
            chiave, posto, n, _, giuste, attestate, somma, seg = riga.rstrip('\n').split('\t')
            voto = (int(giuste), int(attestate)) if segmenti is None else (float(somma), segmenti[chiave])
            out.setdefault(chiave, []).append((int(posto), float(n), *voto, seg.split(' ') if seg else []))
    return {k: [x[1:] for x in sorted(v, key=lambda x: x[0])] for k, v in out.items()}


def con_probabilita():
    """I sistemi per cui si calcola anche il criterio della probabilità: quelli che conf/stato_arte.json nomina con il suo
    segno (dichiarati prima dei risultati), e tutti quelli del banco «pie». Una funzione (banco, tipo) → bool."""
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'conf', 'stato_arte.json')
    with open(p, encoding='utf-8') as f:
        testo = f.read()
    return lambda banco, tipo: banco == 'pie' or f'"{tipo}{SEGNO_PROBABILITA}"' in testo


def concludi(cartella, cartella_dati, registro=print, probabilita=None):
    """La seconda metà della riclassificazione: per ogni sistema riclassificato (i gruppi con griglia.json), b e peso
    sono la media degli ottimi sullo sviluppo dei suoi gruppi (b arrotondato, la metà in su), come Lu et al. hanno
    fissato i loro; con quelli, per ogni gruppo, le previsioni e le misure di sviluppo e prova in fascio<k>/ (k il fascio
    delle candidate). Si può rifare: con più gruppi la media cambia, e si rimisura solo dove cambiano le previsioni (la FER
    è lenta).

    Lo sviluppo così misurato è ottimista, perché b e peso vengono da lì. Per confrontarlo con quello di un sistema senza
    riclassificazione c'è «sviluppo_incrociato»: lo sviluppo diviso in due metà per famiglie di parole, e su ciascuna metà
    l'esattezza con b e peso scelti, nello stesso modo, sull'altra.

    Per i sistemi che lo vogliono (con_probabilita()) lo stesso anche con il criterio della probabilità, dagli stessi file:
    in fascio<k>-p/, con il segno «~p» in coda al nome."""
    probabilita = probabilita or con_probabilita()
    sistemi = {}
    for radice, _, file in os.walk(cartella):
        if 'griglia.json' in file:
            with open(os.path.join(radice, 'griglia.json'), encoding='utf-8') as f:
                g = json.load(f)
            sistemi.setdefault((g['banco'], g['divisione'], g['tipo']), []).append((radice, g))
    criteri = [(banco, divisione, tipo, gg, p) for (banco, divisione, tipo), gg in sorted(sistemi.items())
               for p in ([False, True] if probabilita(banco, tipo) else [False])]
    for banco, divisione, tipo, gg, di_probabilita in criteri:
        pesi, segno = (GRIGLIA_PROBABILITA, SEGNO_PROBABILITA) if di_probabilita else (GRIGLIA_PESI, '')
        _, serie = dati.leggi(cartella_dati, banco, divisione)
        parti = {p: [s for s in serie if s.parte == p] for p in ('dev', 'test', 'altre')
                 if p != 'altre' or all(os.path.exists(os.path.join(d, 'riflessi_altre.tsv.gz')) for d, _ in gg)}
        segmenti = {s.chiave: sum(len(f) + 1 for f in s.figlie.values()) for v in parti.values() for s in v}
        famiglia = dati.famiglie(cartella_dati, banco)
        prima = {s.chiave: hashlib.sha256(famiglia[s.chiave].encode()).digest()[0] < 128 for s in parti['dev']}
        riflessi = {radice: {p: leggi_riflessi(os.path.join(radice, f'riflessi_{p}.tsv.gz'),
                                               segmenti if di_probabilita else None) for p in parti} for radice, _ in gg}
        ottimi = {radice: g['ottimo'] if not di_probabilita else
                  ottimo([(s.proto, riflessi[radice]['dev'].get(s.chiave, [])) for s in parti['dev']], pesi)[1]
                  for radice, g in gg}
        b, w = media_degli_ottimi(list(ottimi.values()))
        incrociate = dict.fromkeys(riflessi, 0)
        for scelta in (True, False):
            di_scelta = [s for s in parti['dev'] if prima[s.chiave] == scelta]
            bm, wm = media_degli_ottimi([ottimo([(s.proto, r['dev'].get(s.chiave, [])) for s in di_scelta], pesi)[1]
                                         for r in riflessi.values()]) if di_scelta else (b, w)
            for radice, r in riflessi.items():
                incrociate[radice] += sum(scegli(r['dev'].get(s.chiave, []), bm, wm) == s.proto
                                          for s in parti['dev'] if prima[s.chiave] != scelta)
        for radice, g in sorted(gg):
            uscita = os.path.join(radice, f'fascio{g["fascio"]}' + ('-p' if di_probabilita else ''))
            os.makedirs(uscita, exist_ok=True)
            r = {k: g[k] for k in ('banco', 'divisione', 'tipo', 'membri', 'base', 'riflesso', 'fascio')}
            r.update({'tipo': tipo + segno, 'ottimo': ottimi[radice], 'candidate': b, 'peso': round(w, 6), 'gruppi_per_i_pesi': len(gg), 'codice': versione_codice(),
                      'sviluppo_incrociato': incrociate[radice] / len(parti['dev']), 'misure': {}})
            finale, vecchie = os.path.join(uscita, 'risultati.json'), {}
            if os.path.exists(finale):
                with open(finale, encoding='utf-8') as f:
                    vecchie = json.load(f)['misure']
            for p, v in parti.items():
                prev = [scegli(riflessi[radice][p].get(s.chiave, []), b, w) for s in v]
                testo = ''.join(f'{s.chiave}\t{" ".join(x)}\n' for s, x in zip(v, prev))
                file = os.path.join(uscita, f'previsioni_{p}.tsv')
                if p in vecchie and os.path.exists(file):
                    with open(file, encoding='utf-8') as f:
                        if f.read() == testo:
                            r['misure'][p] = vecchie[p]
                            continue
                    os.remove(finale)                   # se ci si ferma a metà, niente misure di previsioni diverse
                    vecchie = {}
                r['misure'][p] = misure.misura([(s.proto, x) for s, x in zip(v, prev)], ipa=dati.BANCHI[banco]['ipa'])
                with open(file, 'w', encoding='utf-8') as f:
                    f.write(testo)
            scrivi_json(finale, r)
        registro(f'{banco}/{divisione} {tipo}{segno}: {len(gg)} gruppi, candidate {b}, peso dei riflessi {w:.4f}')
    return sistemi


def allena(conf, banco, divisione, seme, cartella_dati, uscita, dispositivo='cpu', registro=print):
    """Un allenamento con un seme: scrive in uscita/ la configurazione, le previsioni e le misure di sviluppo e prova.
    Con «compito»: «riflessi» nella configurazione il modello impara il contrario, dalla protoforma alle figlie (il
    modello dei riflessi della riclassificazione), e le misure sono sulle forme delle figlie. Nell'allenamento,
    «lotto_per_serie» conta il lotto in serie (con tutte le loro figlie) invece che in esempi, e «perdita»:
    «somma_per_esempio» somma l'entropia incrociata sui segmenti e la divide per gli esempi del lotto (come Jambu)
    invece di farne la media sui segmenti. Il DPD e la coerenza (dpd.py) compongono da sé i loro lotti, contati in serie;
    del DPD si misura anche la rete dei riflessi, dalla protoforma giusta («riflessi» nei risultati)."""
    random.seed(seme)
    torch.manual_seed(seme)
    torch.use_deterministic_algorithms(True, warn_only=True)
    lingue, serie = dati.leggi(cartella_dati, banco, divisione)
    parti = {p: v for p in ('train', 'dev', 'test', 'altre') if (v := [s for s in serie if s.parte == p])}
    simboli = {t for s in parti['train'] for t in s.proto} | {t for s in parti['train'] for f in s.figlie.values() for t in f}
    if banco == 'pie':                                  # lo stesso vocabolario per ogni configurazione, così stanno insieme
        simboli |= {t for s in parti['train'] for f in s.intermedie.values() for t in f}
        simboli |= {f'<bersaglio:{s.bersaglio}>' for s in parti['train']}
    voc = Vocabolario(simboli | {f'<lingua:{l}>' for l in lingue})
    riflessi = conf.get('compito') == 'riflessi'
    es, oro, chiavi = {}, {}, {}
    for p, v in parti.items():
        es[p], oro[p], chiavi[p] = esempi_di(v, lingue, voc, riflessi)
    lung_max = max(len(x) for x in oro['train']) + 5
    modello = costruisci_modello(conf, len(voc), len(lingue), voc.simboli)
    if conf['modello'].get('xavier', True):
        xavier(modello)
    modello = modello.to(dispositivo)
    a = conf['allenamento']
    ott = torch.optim.Adam(modello.parameters(), lr=a['lr'], betas=(a.get('beta1', 0.9), a.get('beta2', 0.98)),
                           eps=a.get('eps', 1e-8), weight_decay=a.get('weight_decay', 0.0))
    per_serie = a.get('lotto_per_serie', False)
    gruppi = {}                                         # gli esempi di ogni serie, per i lotti contati in serie
    for j, c in enumerate(chiavi['train']):
        gruppi.setdefault(c.split('\t')[0], []).append(j)
    gruppi = list(gruppi.values())
    passi_epoca = math.ceil((len(gruppi) if per_serie else len(es['train'])) / a['lotto'])
    somma_per_esempio = a.get('perdita') == 'somma_per_esempio'
    riscaldamento, epoche = max(1, a.get('riscaldamento', 1)), a['epoche']

    def fattore(e):
        """Il passo all'epoca e (da 0): sale nel riscaldamento, poi scende linearmente fino a zero all'ultima epoca
        (come get_polynomial_decay_schedule_with_warmup nei lavori di riferimento); «costante» lo tiene fermo."""
        if e < riscaldamento:
            return (e + 1) / riscaldamento
        if a.get('discesa', 'lineare') == 'costante':
            return 1.0
        return max(1e-4, 1 - (e - riscaldamento) / max(1, epoche - riscaldamento))
    perdita = nn.CrossEntropyLoss(ignore_index=PAD, reduction='sum' if somma_per_esempio else 'mean')
    ordine = random.Random(seme)
    campione = Campione(parti['train'], lingue, voc, a.get('campione'), riflessi) if banco == 'pie' else None
    insiemi = {p: Insieme(v, dispositivo) for p, v in es.items() if campione is None or p != 'train'}
    e_dpd = conf['modello']['tipo'] == 'dpd'
    if e_dpd:
        from . import dpd
        serie_dpd = dpd.Serie(parti['train'], lingue, voc, dispositivo)

    def perdite_dpd(epoca):
        """Le perdite dei lotti di un'epoca del DPD, una alla volta: la successiva si calcola dopo il passo."""
        indici = list(range(len(serie_dpd)))
        ordine.shuffle(indici)
        for i in range(0, len(indici), a['lotto']):
            yield dpd.perdita(modello, serie_dpd, indici[i:i + a['lotto']], a, epoca - 1)

    def perdite(lotti):
        for src, lin, tgt, lung in lotti:
            logits = modello(src, lin, tgt[:, :-1], lung)
            l = perdita(logits.reshape(-1, logits.size(-1)), tgt[:, 1:].reshape(-1))
            yield l / src.size(0) if somma_per_esempio else l
    migliore, stato_migliore, inizio, durate = None, None, time.time(), []
    for epoca in range(1, epoche + 1):
        t0 = time.time()
        for g in ott.param_groups:
            g['lr'] = a['lr'] * fattore(epoca - 1)
        modello.train()
        if campione is not None:
            es['train'], gruppi = campione.epoca(ordine)
            insiemi['train'] = Insieme(es['train'], dispositivo)
            passi_epoca = math.ceil((len(gruppi) if per_serie else len(es['train'])) / a['lotto'])
        if e_dpd:
            passi = perdite_dpd(epoca)
        elif per_serie:
            ordine.shuffle(gruppi)
            passi = perdite(insiemi['train'].lotti_di([[j for g in gruppi[i:i + a['lotto']] for j in g]
                                                       for i in range(0, len(gruppi), a['lotto'])]))
        else:
            indici = list(range(len(es['train'])))
            ordine.shuffle(indici)
            tr = insiemi['train']
            passi = perdite(tr.lotti(indici, a['lotto']) if campione is None else
                            tr.lotti_di(per_lunghezza(indici, a['lotto'], tr.lung_src, ordine)))
        somma = torch.zeros((), dtype=torch.float64, device=dispositivo)   # letta una volta per epoca, non a ogni passo
        for l in passi:
            ott.zero_grad()
            l.backward()
            if a.get('clip', 1.0):                      # null: nessun taglio dei gradienti, come Lu et al.
                nn.utils.clip_grad_norm_(modello.parameters(), a.get('clip', 1.0))
            ott.step()
            somma += l.detach().double()
        totale = somma.item()
        if epoca % a.get('valuta_ogni', 1) == 0 or epoca == epoche:
            prev = decodifica(modello, insiemi['dev'], voc, dispositivo, lung_max)
            m = misure.misura(list(zip(oro['dev'], prev)))
            chiave = (m['TED'], totale)
            if migliore is None or chiave < migliore[0]:
                migliore = (chiave, epoca, m)
                stato_migliore = copy.deepcopy(modello.state_dict())
            if epoca % a.get('registra_ogni', 10) == 0:
                registro(f'  epoca {epoca}: perdita {totale / passi_epoca:.3f}, sviluppo ACC {m["ACC"]:.3f} TED {m["TED"]:.3f}'
                         f' (migliore all’epoca {migliore[1]}: TED {migliore[2]["TED"]:.3f})')
        durate.append(time.time() - t0)
    modello.load_state_dict(stato_migliore)
    os.makedirs(uscita, exist_ok=True)
    salva_pesi(os.path.join(uscita, 'modello.pt'), modello, conf, voc, lingue, lung_max)
    tipiche = sorted(durate[1:] or durate)                      # la prima epoca paga l'avvio
    risultati = {'banco': banco, 'divisione': divisione, 'seme': seme, 'conf': conf, 'epoca_migliore': migliore[1],
                 'secondi': round(time.time() - inizio, 1), 'secondi_per_epoca': round(tipiche[len(tipiche) // 2], 3),
                 'dispositivo': str(dispositivo), 'codice': versione_codice(),
                 'parametri': sum(p.numel() for p in modello.parameters()), 'misure': {}}
    for p in [p for p in parti if p != 'train']:
        prev = decodifica(modello, insiemi[p], voc, dispositivo, lung_max)
        risultati['misure'][p] = misure.misura(list(zip(oro[p], prev)), ipa=dati.BANCHI[banco]['ipa'])
        with open(os.path.join(uscita, f'previsioni_{p}.tsv'), 'w', encoding='utf-8') as f:
            for c, x in zip(chiavi[p], prev):
                f.write(f'{c}\t{" ".join(x)}\n')
    if e_dpd and modello.p2d is not None:
        risultati['riflessi'] = {p: misura_riflessi(modello, voc, lingue, parti[p], dispositivo,
                                                    max(len(f) for s in parti['train'] for f in s.figlie.values()) + 5)
                                 for p in ('dev', 'test')}
    with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
        json.dump(risultati, f, ensure_ascii=False, indent=1, sort_keys=True)
    return risultati


def _media_dev(v):
    m = sum(v) / len(v)
    return m, ((sum((x - m) ** 2 for x in v) / (len(v) - 1)) ** 0.5 if len(v) > 1 else 0.0)


def _cella(rr, parte, k):
    v = [r['misure'][parte][k] for r in rr if r['misure'][parte].get(k) is not None]
    if not v:
        return '–'
    m, sd = _media_dev(v)
    return (f'{100 * m:.2f}% ± {100 * sd:.2f}' if k == 'ACC' else f'{m:.3f} ± {sd:.3f}').replace('.', ',')


def _percento(x):
    return f'{100 * x:.2f}%'.replace('.', ',')


def _numero(x, formato):
    return format(x, formato).replace('.', ',')


def _semi_di(r):
    """I semi dei modelli di un insieme (senza quello dei riflessi): due sistemi sugli stessi semi si confrontano a coppie."""
    return tuple(sorted({s for _, s in (r.get('base') or r)['membri']}))


def riassumi(cartella, stato_arte=None):
    """Le tabelle dei risultati, media ± deviazione standard: gli allenamenti per banco, divisione e configurazione (sui
    semi), gli insiemi e i modelli con il fascio per sistema e ampiezza del fascio (sui gruppi). Poi, per ogni banco, il
    sistema scelto sullo sviluppo con la regola fissata prima dei risultati (la media più alta dell'ACC di sviluppo, a
    pari merito la TED di sviluppo più bassa) e la sua prova, confrontata con lo stato dell'arte se c'è (il t di Welch
    dalle medie e dalle deviazioni standard). In una gara tra riclassificati e no («sviluppo»: «incrociato») per i
    riclassificati vale lo sviluppo a metà incrociate di concludi(), e si scrive la classifica."""
    from . import statistica
    if stato_arte is None:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'conf', 'stato_arte.json')
        stato_arte = {}
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                stato_arte = json.load(f)
    allenamenti, insiemi, riflessi = {}, {}, {}
    for radice, _, file in os.walk(cartella):
        if 'risultati.json' in file:
            with open(os.path.join(radice, 'risultati.json'), encoding='utf-8') as f:
                r = json.load(f)
            if r['banco'] == 'pie':                     # le pieghe si leggono insieme (pieghe.py)
                continue
            if 'membri' in r:
                insiemi.setdefault((r['banco'], r['divisione'], r['tipo'], r['fascio']), []).append(r)
            elif r['conf'].get('compito') == 'riflessi':
                riflessi.setdefault((r['banco'], r['divisione'], r['conf']['nome'], 1), []).append(r)
            else:
                allenamenti.setdefault((r['banco'], r['divisione'], r['conf']['nome'], 1), []).append(r)
    righe = ['| banco | divisione | modello | semi | sviluppo ACC | ACC | TED | TER | FER | epoca migliore |',
             '|---|---|---|---|---|---|---|---|---|---|']
    for (b, d, n, _), rr in sorted(allenamenti.items()):
        ep = sorted(r['epoca_migliore'] for r in rr)
        righe.append(f'| {b} | {d} | {n} | {len(rr)} | {_cella(rr, "dev", "ACC")} | {_cella(rr, "test", "ACC")} | '
                     f'{_cella(rr, "test", "TED")} | {_cella(rr, "test", "TER")} | {_cella(rr, "test", "FER")} | '
                     f'{ep[len(ep) // 2]} |')
    if riflessi:
        righe += ['', '| banco | divisione | modello dei riflessi | semi | sviluppo ACC | ACC | TED | epoca migliore |',
                  '|---|---|---|---|---|---|---|---|']
        for (b, d, n, _), rr in sorted(riflessi.items()):
            ep = sorted(r['epoca_migliore'] for r in rr)
            righe.append(f'| {b} | {d} | {n} | {len(rr)} | {_cella(rr, "dev", "ACC")} | {_cella(rr, "test", "ACC")} | '
                         f'{_cella(rr, "test", "TED")} | {ep[len(ep) // 2]} |')
    if insiemi:
        righe += ['', '| banco | divisione | sistema | fascio | gruppi | sviluppo ACC | ACC | TED | TER | FER |',
                  '|---|---|---|---|---|---|---|---|---|---|']
        for (b, d, n, k), rr in sorted(insiemi.items()):
            righe.append(f'| {b} | {d} | {n} | {k} | {len(rr)} | {_cella(rr, "dev", "ACC")} | {_cella(rr, "test", "ACC")} | '
                         f'{_cella(rr, "test", "TED")} | {_cella(rr, "test", "TER")} | {_cella(rr, "test", "FER")} |')
    # le gare: dove lo stato dell'arte le elenca (fissate prima dei risultati), si sceglie dentro ciascuna tra i suoi
    # sistemi, e un sistema che non è in nessuna gara resta solo nelle tabelle; altrove si sceglie tra tutti
    scelte, classifiche = {}, {}
    for (b, d, n, k), rr in list(allenamenti.items()) + list(insiemi.items()):
        gare = stato_arte.get(b, {}).get(d, {}).get('gare')
        dove = ([(i, g['nome']) for i, g in enumerate(gare) if n in g['sistemi'] and k in g.get('fasci', [k])]
                if gare else [(0, '')])
        dev_ted = _media_dev([r['misure']['dev']['TED'] for r in rr])[0]
        for i, gara in dove:
            incrociato = bool(gare) and gare[i].get('sviluppo') == 'incrociato'
            dev_acc = _media_dev([r['sviluppo_incrociato'] if incrociato and 'sviluppo_incrociato' in r
                                  else r['misure']['dev']['ACC'] for r in rr])[0]
            chiave = (dev_acc, -dev_ted)
            if incrociato:
                classifiche.setdefault((b, d, i, gara), []).append((chiave, n))
            if (b, d, i, gara) not in scelte or chiave > scelte[(b, d, i, gara)][0]:
                scelte[(b, d, i, gara)] = (chiave, n, k, rr)
    if scelte:
        righe += ['', '**Scelta sullo sviluppo** (la media più alta dell’ACC di sviluppo, a pari merito la TED più bassa; '
                      'dove ci sono le gare fissate prima, tra i sistemi di ciascuna):', '']
    for (b, d, i, gara), ((dev_acc, _), n, k, rr) in sorted(scelte.items()):
        acc = [r['misure']['test']['ACC'] for r in rr]
        m, sd = _media_dev(acc)
        unita = 'gruppi' if len(rr[0].get('membri') or []) > 1 else 'semi'
        testo = (f'- {b}/{d}{", " + gara if gara else ""}: {n}, fascio {k}, su {len(rr)} {unita}: sviluppo '
                 f'{_percento(dev_acc)}, prova {_percento(m)} ± {_numero(100 * sd, ".2f")}')
        # i riferimenti della gara (numeri pubblicati, o un nostro allenamento di partenza: «base»); senza, quello del banco
        banco = stato_arte.get(b, {}).get(d, {})
        riferimenti = next((g['riferimenti'] for g in banco.get('gare', []) if g['nome'] == gara and 'riferimenti' in g),
                           [banco] if 'ACC' in banco else [])
        for rif in riferimenti if len(acc) > 1 else []:
            if 'base' in rif:
                di_base = [r['misure']['test']['ACC'] for r in allenamenti.get((b, d, rif['base'], 1), [])]
                if len(di_base) < 2:
                    continue
                mb, sb = _media_dev(di_base)
                rif = {'sistema': rif['base'], 'ACC': mb, 'dev_std': sb, 'n': len(di_base)}
            t, _, p = statistica.welch(m, sd, len(acc), rif['ACC'], rif['dev_std'], rif['n'])
            testo += (f'; contro {rif["sistema"]} ({_percento(rif["ACC"])} ± {_numero(100 * rif["dev_std"], ".2f")} su '
                      f'{rif["n"]}): {_numero(100 * (m - rif["ACC"]), "+.2f")} punti, t di Welch {_numero(t, ".2f")}, '
                      f'p {_numero(p, ".2g")}')
        righe.append(testo)
        if (b, d, i, gara) in classifiche:
            righe.append('  - la classifica sullo sviluppo (dei riclassificati, quello a metà incrociate): ' + ' · '.join(
                f'{nome} {_percento(acc_dev)}' for (acc_dev, _), nome in sorted(classifiche[(b, d, i, gara)], reverse=True)))
    # i confronti appaiati fissati prima: un sistema contro la sua base sugli stessi semi (la riclassificazione contro
    # le candidate che riordina, un insieme con e senza un modello), con il t di Student per dati appaiati
    confronti = [(b, d, c) for b, dd in stato_arte.items() if b != 'pie' for d, v in dd.items()
                 for c in v.get('confronti', [])]       # quelli del banco «pie» li fa pieghe.py
    testi = []
    for b, d, c in confronti:
        sis = insiemi.get((b, d, c['sistema'], c['fascio']), [])
        basi = {_semi_di(r): r for r in insiemi.get((b, d, c['base'], c.get('fascio_base', c['fascio'])), [])}
        coppie = [(r['misure']['test']['ACC'], basi[_semi_di(r)]['misure']['test']['ACC'])
                  for r in sis if _semi_di(r) in basi]
        if len(coppie) > 1:
            m, t, _, p = statistica.appaiato([x - y for x, y in coppie])
            testi.append(f'- {b}/{d}, {c["nome"]}: {c["sistema"]} (fascio {c["fascio"]}) contro {c["base"]} (fascio '
                         f'{c.get("fascio_base", c["fascio"])}), su '
                         f'{len(coppie)} gruppi appaiati: prova {_percento(sum(x for x, _ in coppie) / len(coppie))} '
                         f'contro {_percento(sum(y for _, y in coppie) / len(coppie))}, {_numero(100 * m, "+.2f")} '
                         f'punti, t appaiato {_numero(t, ".2f")}, p {_numero(p, ".2g")}')
    if testi:
        righe += ['', '**Confronti appaiati** (fissati prima dei risultati):', ''] + testi
    return '\n'.join(righe)
