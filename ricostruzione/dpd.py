"""Il DPD di Lu, Xie, Mortensen (ACL 2024, «Semisupervised Neural Proto-Language Reconstruction»), rifatto da zero dalla
lettura dell'articolo e del loro repository (cmu-llab/dpd, senza licenza: il codice non si copia), per il solo caso con
tutte le protoforme date.

Una rete sola impara insieme la ricostruzione, dalle figlie alla protoforma, e i riflessi, dalla protoforma a ogni figlia,
con gli stessi embedding dei segmenti. Un ponte (tre strati densi) porta gli stati del decodificatore della ricostruzione
all'ingresso della rete dei riflessi: così anche la ricostruzione sente se dalla sua protoforma si ridanno le figlie. La
perdita è una somma pesata:

- ricostruzione: l'entropia incrociata sulla protoforma;
- riflessi dall'oro: l'entropia incrociata su ogni figlia, partendo dalla protoforma giusta;
- riflessi dalla previsione, partendo dal ponte: se la ricostruzione è giusta in ogni segmento, la stessa entropia; se è
  sbagliata, la CRINGE (Adolphs et al. 2022), che abbassa il segmento vero della figlia sotto un altro dei più probabili:
  da una protoforma sbagliata non si devono ridare le figlie;
- ponte: uno meno il coseno tra la sua uscita e l'embedding del segmento previsto.

La coerenza (ΠM, il modello Π di Laine e Aila 2017), con o senza il DPD: di ogni serie si fanno due versioni disturbate,
con le figlie in ordine casuale e ogni tanto una in meno, e si avvicinano le due distribuzioni previste; il suo peso cresce
nelle prime epoche.

Come nel loro codice, e a volte diversamente dall'articolo: la «previsione» è il segmento più probabile a ogni posto con la
protoforma giusta forzata, non una decodifica libera; dal ponte i riflessi leggono anche i posti dopo la fine, senza
maschera; la coerenza confronta le probabilità, non i logit, e manda gradiente a tutte e due le versioni; le perdite dei
riflessi e del ponte sono medie sui tensori riempiti (i posti vuoti e le figlie mancanti contano nel denominatore).
Diverso dal loro codice: l'ingresso è il nostro (il segno della lingua, i segmenti, il separatore) e la prima epoca non ha
passo zero.

Dopo l'allenamento il modello si usa come gli altri (insiemi, fascio): decodifica la rete della ricostruzione. La rete dei
riflessi può riclassificare le candidate, anche le sue.
"""
import math

import torch
from torch import nn
from torch.nn import functional as F

from .neurale import FINE, INIZIO, PAD, SEP, ModelloGRU, ModelloTransformer


class ModelloDPD(nn.Module):
    """m: la sezione «modello» della configurazione. rete: «transformer» o «gru»; dim_emb: gli embedding condivisi (nel
    Transformer anche la dimensione delle reti); dim: gli stati della GRU; riflessi: le differenze della rete dei
    riflessi (dropout, e dim per la GRU), o null per la sola ricostruzione (la coerenza senza DPD)."""

    def __init__(self, n_voc, n_lingue, m):
        super().__init__()
        self.rete, e, strati, ff = m['rete'], m['dim_emb'], m.get('strati', 2), m.get('ff', 512)
        tabella = nn.Embedding(n_voc, e, padding_idx=PAD)

        def rete(dim, dropout, lingua):
            if self.rete == 'transformer':
                return ModelloTransformer(n_voc, n_lingue, e, m.get('teste', 8), strati, strati, ff, dropout,
                                          lingua=lingua, tabella=tabella, stile_dpd=True)
            return ModelloGRU(n_voc, n_lingue, e, dim, strati, dropout, ff, tabella=tabella, lingua=lingua)
        self.d2p = rete(m.get('dim'), m['dropout'], True)
        rifl = m.get('riflessi')
        self.p2d = rete(rifl.get('dim'), rifl['dropout'], False) if rifl else None
        if rifl:
            h = e if self.rete == 'transformer' else m['dim']
            self.ponte = nn.Sequential(nn.Linear(h, 1024), nn.ReLU(), nn.Linear(1024, 512), nn.ReLU(),
                                       nn.Linear(512, e, bias=False))

    # la decodifica è quella della ricostruzione
    def forward(self, src, lin, tgt_in, lung=None):
        return self.d2p(src, lin, tgt_in, lung)

    def stato_iniziale(self, src, lin, lung=None):
        return self.d2p.stato_iniziale(src, lin, lung)

    def logp(self, stato, y):
        return self.d2p.logp(stato, y)

    def genera(self, src, lin, lung_max, lung=None):
        return self.d2p.genera(src, lin, lung_max, lung)

    def segmenti(self, ids):
        """Gli embedding condivisi dei segmenti."""
        return (self.d2p.emb if self.rete == 'transformer' else self.d2p.emb.segmento)(ids)

    def riflessi_forzati(self, ids_oro, lung_oro, ponte, tgt_in):
        """Le due letture della rete dei riflessi in una volta: dalla protoforma giusta (ids_oro: segno della lingua,
        inizio, segmenti, fine; lung_oro le lunghezze, sulla CPU) e dal ponte (gli stessi primi due segni, poi le sue
        uscite, senza maschera). I logit delle due, una dopo l'altra."""
        p = self.p2d
        oro = p.vettori(ids_oro)
        x = torch.cat([oro, torch.cat([oro[:, :2], ponte], 1)])
        vuoti = ids_oro.eq(PAD)
        maschera = torch.cat([vuoti, torch.zeros_like(vuoti)])
        lung = torch.cat([lung_oro, torch.full_like(lung_oro, ids_oro.size(1))])
        return p.forzata_da_vettori(x, maschera, tgt_in.repeat(2, 1), lung)


def ingresso_riflesso(proto, lingua, i, voc):
    """L'ingresso della rete dei riflessi del DPD: il segno della lingua, l'inizio, la protoforma, la fine."""
    ids = [voc[f'<lingua:{lingua}>'], INIZIO] + [voc[t] for t in proto] + [FINE]
    return ids, [i] * len(ids)


class Serie:
    """Le serie di addestramento figlia per figlia, per disturbare l'ingresso a ogni passo e prevedere ogni figlia. Stanno
    sulla CPU, dove si compongono i lotti (poche migliaia di numeri), e vanno sul dispositivo un lotto alla volta."""

    def __init__(self, serie, lingue, voc, dispositivo):
        self.dispositivo, self.n_lingue = dispositivo, len(lingue)
        figlie = [[[voc[f'<lingua:{l}>']] + [voc[t] for t in s.figlie[l]] + [SEP] if l in s.figlie else []
                   for l in lingue] for s in serie]
        self.lung_figlie = torch.tensor([[len(f) for f in s] for s in figlie])
        self.figlie = self._riempi(figlie, int(self.lung_figlie.max()))
        uscite = [[[INIZIO] + f[1:-1] + [FINE] if f else [] for f in s] for s in figlie]
        self.lung_uscite = torch.tensor([[len(f) for f in s] for s in uscite])
        self.uscite = self._riempi(uscite, int(self.lung_uscite.max()))
        proto = [[INIZIO] + [voc[t] for t in s.proto] + [FINE] for s in serie]
        self.lung_proto = torch.tensor([len(p) for p in proto])
        self.proto = self._riempi([proto], int(self.lung_proto.max()))[0]
        self.segni = torch.tensor([voc[f'<lingua:{l}>'] for l in lingue])

    @staticmethod
    def _riempi(righe, lung):
        return torch.tensor([[x + [PAD] * (lung - len(x)) for x in r] for r in righe], dtype=torch.long)

    def __len__(self):
        return len(self.lung_proto)

    def ingresso(self, idx, disturba):
        """(src, lin, lunghezze) delle serie idx. Se disturba, le figlie vanno in ordine casuale, e con probabilità
        n / (2 · n_max) se ne toglie una a caso (n le figlie della serie, n_max le più numerose nel lotto; almeno una
        resta): è quello che fa in pratica il codice di Lu et al., che mescola anche i posti vuoti."""
        lung = self.lung_figlie[idx]
        n, k = lung.shape
        ordine = torch.arange(k).expand(n, k)
        if disturba:
            presenti = lung.gt(0)
            quante = presenti.sum(1)
            ordine = torch.rand(n, k).masked_fill(~presenti, 2.0).argsort(1)          # le presenti a caso, poi le assenti
            lung = lung.gather(1, ordine)
            toglie = (torch.rand(n) < 0.5 * quante / quante.max()) & quante.gt(1)
            lung[toglie, quante[toglie] - 1] = 0                                      # l'ultima presente, già a caso
        m = self.figlie.size(2)
        piatte = self.figlie[idx].gather(1, ordine.unsqueeze(-1).expand(n, k, m)).reshape(n, k * m)
        lingue = (ordine + 1).unsqueeze(-1).expand(n, k, m).reshape(n, k * m)
        vuoti = (torch.arange(m).expand(n, k, m) >= lung.unsqueeze(-1)).reshape(n, k * m)
        totale = lung.sum(1)
        scelti = vuoti.to(torch.uint8).argsort(dim=1, stable=True)[:, :int(totale.max())]  # i pieni a sinistra, in ordine
        fuori = vuoti.gather(1, scelti)
        return (piatte.gather(1, scelti).masked_fill(fuori, PAD), lingue.gather(1, scelti).masked_fill(fuori, 0), totale)


def affianca(a, b, vuoto=PAD):
    """Due tensori (righe, posti) uno sotto l'altro, riempiti alla stessa lunghezza."""
    m = max(a.size(1), b.size(1))
    return torch.cat([F.pad(x, (0, m - x.size(1)), value=vuoto) for x in (a, b)])


def peso_coerenza(epoca, rampa, scala):
    """Il peso della coerenza all'epoca (da 0): sale fino a scala nelle prime rampa epoche."""
    return scala * math.exp(-5 * (1 - min(epoca, rampa) / rampa) ** 2)


def cringe(logit, veri, k):
    """La CRINGE per ogni segmento: il vero (il negativo) contro uno degli altri k più probabili, estratto secondo le loro
    probabilità. logit (…, vocabolario), veri (…): log(1 + e^(logit del vero − logit dell'estratto))."""
    primi, chi = logit.topk(k + 1, dim=-1)
    via = chi.eq(veri.unsqueeze(-1))
    via[..., -1] |= ~via.any(-1)                        # se il vero non è tra i primi k + 1, cade l'ultimo
    with torch.no_grad():                               # l'estrazione (il trucco di Gumbel)
        caso = -torch.log(-torch.log(torch.rand_like(primi).clamp_(1e-10, 1 - 1e-7)))
        estratto = (primi + caso).masked_fill(via, float('-inf')).argmax(-1, keepdim=True)
    return F.softplus(logit.gather(-1, veri.unsqueeze(-1)) - primi.gather(-1, estratto)).squeeze(-1)


def perdita(modello, serie, idx, a, epoca):
    """La perdita di un lotto. idx: le serie (una lista); a: la sezione «allenamento» della configurazione, con «pesi»
    (ricostruzione, riflessi_oro, riflessi_previsti, ponte, cringe, cringe_k) per il DPD e «coerenza» (rampa, scala) per
    ΠM; epoca: da 0."""
    disp, coerenza = serie.dispositivo, a.get('coerenza')
    idx = torch.tensor(idx)
    src, lin, lung = serie.ingresso(idx, bool(coerenza))
    n = len(idx)
    proto = serie.proto[idx][:, :int(serie.lung_proto[idx].max())]
    if coerenza:
        src2, lin2, lung2 = serie.ingresso(idx, True)
        src, lin, lung = affianca(src, src2), affianca(lin, lin2, 0), torch.cat([lung, lung2])
    src, lin, proto_d = src.to(disp), lin.to(disp), proto.to(disp)
    entra, esce = proto_d[:, :-1], proto_d[:, 1:]
    logit, stati = modello.d2p.forzata(src, lin, entra.repeat(2, 1) if coerenza else entra, lung)
    v = logit.size(-1)
    ricostruzione = F.cross_entropy(logit[:n].reshape(-1, v), esce.reshape(-1), ignore_index=PAD)
    if coerenza:
        una, altra = logit.softmax(-1).chunk(2)
        ricostruzione = ricostruzione + (peso_coerenza(epoca, coerenza['rampa'], coerenza['scala'])
                                         * (una - altra).square().sum() / (n * v))
    if modello.p2d is None:
        return ricostruzione

    p = a['pesi']
    pieni = esce.ne(PAD)
    previsti = logit[:n].argmax(-1).masked_fill(~pieni, PAD)
    giuste = previsti.eq(esce).all(1)
    ponte = modello.ponte(stati[:n])
    lontano = 1 - F.cosine_similarity(ponte, modello.segmenti(previsti).detach(), dim=-1)
    perdita_ponte = (lontano * pieni).sum() / (n * esce.size(1))

    lung_uscite = serie.lung_uscite[idx]
    r, k = lung_uscite.gt(0).nonzero(as_tuple=True)     # una riga per ogni figlia attestata, anche quella tolta
    uscite = serie.uscite[idx][r, k][:, :int(lung_uscite.max())]
    ids_oro, lung_oro = torch.cat([serie.segni[k].unsqueeze(1), proto[r]], 1), serie.lung_proto[idx][r] + 1
    uscite, ids_oro, r = uscite.to(disp), ids_oro.to(disp), r.to(disp)
    veri = uscite[:, 1:]
    lr = modello.riflessi_forzati(ids_oro, lung_oro, ponte[r], uscite[:, :-1])
    entropia = F.cross_entropy(lr.reshape(-1, v), veri.repeat(2, 1).reshape(-1), ignore_index=PAD,
                               reduction='none').reshape(2, *veri.shape)
    celle = n * serie.n_lingue * veri.size(1)
    giuste_r = giuste[r].unsqueeze(1)
    sbagliate = veri.ne(PAD) & veri.ne(FINE) & ~giuste_r
    contro = (cringe(lr[len(r):], veri, p['cringe_k']) * sbagliate).sum()
    return (p['ricostruzione'] * ricostruzione + p['riflessi_oro'] * entropia[0].sum() / celle
            + p['riflessi_previsti'] * ((entropia[1] * giuste_r).sum() + p['cringe'] * contro) / celle
            + p['ponte'] * perdita_ponte)
