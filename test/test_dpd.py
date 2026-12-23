"""Il DPD: l'architettura ha i parametri dell'articolo; i lotti disturbati tengono le figlie intere; la perdita composta in
un colpo solo è quella calcolata una figlia alla volta; ogni termine manda gradiente dove deve; il modello impara, si
ricarica, decodifica come gli altri e riclassifica le sue candidate. Si salta se PyTorch non c'è."""
import json
import math
import os
import shutil
import tempfile
import unittest

try:
    import torch
    from torch.nn import functional as F
    from ricostruzione import coda, dati, dpd, neurale
    from test.test_neurale import banco_minimo
except ImportError:
    neurale = None

PESI = {'ricostruzione': 1.4, 'riflessi_oro': 0.4, 'riflessi_previsti': 0.8, 'ponte': 0.5, 'cringe': 0.3, 'cringe_k': 1}
RETI = {'transformer': {'tipo': 'dpd', 'rete': 'transformer', 'dim_emb': 16, 'teste': 2, 'strati': 1, 'ff': 32, 'dropout': 0.0,
                        'riflessi': {'dropout': 0.0}},
        'gru': {'tipo': 'dpd', 'rete': 'gru', 'dim_emb': 16, 'dim': 12, 'strati': 2, 'ff': 16, 'dropout': 0.0,
                'riflessi': {'dim': 20, 'dropout': 0.0}}}


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Perdita(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dati = tempfile.mkdtemp()
        banco_minimo(cls.dati)
        cls.lingue, serie = dati.leggi(cls.dati, 'minimo', 'ufficiale')
        cls.serie = [s for s in serie if s.parte == 'train']
        cls.serie[1].figlie = {'B': ['c', 'a', 'bx', 'a']}                  # una serie con una figlia sola, più lunga
        simboli = {t for s in cls.serie for f in [s.proto, *s.figlie.values()] for t in f}
        cls.voc = neurale.Vocabolario(simboli | {f'<lingua:{l}>' for l in cls.lingue})
        cls.dpd = dpd.Serie(cls.serie, cls.lingue, cls.voc, 'cpu')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dati, ignore_errors=True)

    def test_parametri_dell_articolo(self):
        """La tabella 22 di Lu, Xie, Mortensen (WikiHan, 229 simboli); cambia solo la tabella delle lingue, che nel loro
        formato d'ingresso ha 16 righe, nel nostro 9 (Transformer) o 11 (GRU)."""
        for atteso, righe, m in ((2665290, 7, {'rete': 'transformer', 'dim_emb': 128, 'riflessi': {'dropout': 0.2}}),
                                 (3938917, 7, {'rete': 'transformer', 'dim_emb': 320}),
                                 (2851584, 5, {'rete': 'gru', 'dim_emb': 128, 'dim': 64, 'riflessi': {'dim': 128, 'dropout': 0.2}}),
                                 (2917120, 5, {'rete': 'gru', 'dim_emb': 128, 'dim': 128, 'riflessi': {'dim': 64, 'dropout': 0.2}}),
                                 (1724288, 5, {'rete': 'gru', 'dim_emb': 320, 'dim': 128})):
            modello = dpd.ModelloDPD(229, 8, {'dropout': 0.2, **m})
            self.assertEqual(sum(p.numel() for p in modello.parameters()) + righe * m['dim_emb'], atteso)

    def test_ingresso(self):
        """Senza disturbo è l'ingresso degli altri modelli; con il disturbo le figlie restano intere, in un altro ordine, e
        ne manca al più una, tante volte quante deve."""
        idx = torch.arange(len(self.serie))
        src, lin, lung = self.dpd.ingresso(idx, False)
        for i, s in enumerate(self.serie):
            ids, ling = neurale.ingresso(s, self.lingue, self.voc)
            self.assertEqual((src[i, :lung[i]].tolist(), lin[i, :lung[i]].tolist()), (ids, ling))
            self.assertTrue(src[i, lung[i]:].eq(neurale.PAD).all() and lin[i, lung[i]:].eq(0).all())
        torch.manual_seed(1)
        tolte, ordini, giri = 0, set(), 400
        for _ in range(giri):
            src, lin, lung = self.dpd.ingresso(idx, True)
            for i, s in enumerate(self.serie):
                pezzi, riga = [], list(zip(src[i, :lung[i]].tolist(), lin[i, :lung[i]].tolist()))
                while riga:
                    fine = next(j for j, (t, _) in enumerate(riga) if t == neurale.SEP) + 1
                    self.assertEqual(len({l for _, l in riga[:fine]}), 1)
                    pezzi.append((riga[0][1], [t for t, _ in riga[:fine]]))
                    riga = riga[fine:]
                for l, ids in pezzi:
                    self.assertEqual(ids, neurale.ingresso(dati.Serie('', '', [], {self.lingue[l - 1]: s.figlie[self.lingue[l - 1]]}),
                                                           self.lingue, self.voc)[0])
                self.assertIn(len(s.figlie) - len(pezzi), (0, 1))
                self.assertGreaterEqual(len(pezzi), 1)
                if i == 0:
                    tolte += len(pezzi) == 1
                    ordini.add(tuple(l for l, _ in pezzi))
        self.assertAlmostEqual(tolte / giri, 0.5, delta=0.1)                # due figlie su due: 0,5 · 2 / 2
        self.assertEqual(ordini, {(1, 2), (2, 1), (1,), (2,)})

    def test_posizioni(self):
        lin = torch.tensor([[1, 1, 1, 2, 2, 0], [3, 3, 1, 1, 1, 1]])
        self.assertEqual(neurale.posizioni_per_figlia(lin).tolist(), [[0, 1, 2, 0, 1, 0], [0, 1, 0, 1, 2, 3]])

    def test_peso_coerenza(self):
        self.assertAlmostEqual(dpd.peso_coerenza(0, 14, 142.0), 142.0 * math.exp(-5))
        self.assertAlmostEqual(dpd.peso_coerenza(7, 14, 142.0), 142.0 * math.exp(-1.25))
        self.assertEqual(dpd.peso_coerenza(14, 14, 142.0), dpd.peso_coerenza(300, 14, 142.0))

    def test_cringe(self):
        """Con k = 1 l'estrazione non ha scelta: il più probabile che non sia il vero. Con k = 3 l'estratto è sempre uno dei
        tre più probabili diversi dal vero, con la frequenza delle loro probabilità."""
        torch.manual_seed(2)
        logit, veri = torch.randn(5, 7, 11), torch.randint(0, 11, (5, 7))
        uno = dpd.cringe(logit, veri, 1)
        for i in range(5):
            for j in range(7):
                x, y = logit[i, j].tolist(), veri[i, j].item()
                altro = max(v for t, v in enumerate(x) if t != y)
                self.assertAlmostEqual(uno[i, j].item(), math.log(1 + math.exp(x[y] - altro)), places=5)
        x = torch.tensor([2.0, 1.0, 0.0, -9.0, 3.0])
        for y, altri in ((4, [2.0, 1.0, 0.0]), (3, [3.0, 2.0, 1.0])):       # il vero tra i primi, e fuori dai primi
            v = dpd.cringe(x.expand(20000, 5), torch.full((20000,), y), 3)
            z = sum(math.exp(a) for a in altri)
            for a in altri:
                quota = (v - math.log(1 + math.exp(x[y].item() - a))).abs().lt(1e-5).float().mean().item()
                self.assertAlmostEqual(quota, math.exp(a) / z, delta=0.02)

    def ingenua(self, modello, idx):
        """La perdita del DPD senza coerenza, una serie e una figlia alla volta, con i riflessi in due letture separate."""
        n, k = len(idx), len(self.lingue)
        serie = [self.serie[i] for i in idx]
        lp = max(len(s.proto) for s in serie) + 1
        ld = max(len(f) for s in serie for f in s.figlie.values()) + 1
        src, lin, lung = self.dpd.ingresso(torch.tensor(idx), False)
        entropia, segmenti, oro, prev, ponte = 0.0, 0, 0.0, 0.0, 0.0
        # gli stati dopo la fine contano (i riflessi li leggono senza maschera): la protoforma si riempie fino a lp
        entra = torch.tensor([[neurale.INIZIO] + [self.voc[t] for t in s.proto] + [neurale.FINE]
                              + [neurale.PAD] * (lp - 1 - len(s.proto)) for s in serie])[:, :-1]
        for i, s in enumerate(serie):
            logit, stati = modello.d2p.forzata(src[i:i + 1, :lung[i]], lin[i:i + 1, :lung[i]], entra[i:i + 1], lung[i:i + 1])
            esce = [self.voc[t] for t in s.proto] + [neurale.FINE]
            lps = logit[0].log_softmax(-1)
            entropia -= sum(lps[t, y] for t, y in enumerate(esce))
            segmenti += len(esce)
            scelti = logit[0, :len(esce)].argmax(-1)
            giusta = scelti.tolist() == esce
            p = modello.ponte(stati[0])
            ponte = ponte + sum(1 - F.cosine_similarity(p[t], modello.segmenti(scelti[t]), dim=0) for t in range(len(esce)))
            for l, f in s.figlie.items():
                testa = [self.voc[f'<lingua:{l}>'], neurale.INIZIO]
                y = [self.voc[t] for t in f] + [neurale.FINE]
                y_in = torch.tensor([[neurale.INIZIO] + y[:-1]])
                ids = torch.tensor([testa + esce])
                a = modello.p2d.forzata(ids, torch.ones_like(ids), y_in, torch.tensor([ids.size(1)]))[0][0].log_softmax(-1)
                oro = oro - sum(a[t, v] for t, v in enumerate(y))
                x = torch.cat([modello.p2d.vettori(ids[0, :2]), p]).unsqueeze(0)
                b = modello.p2d.forzata_da_vettori(x, torch.zeros(1, x.size(1), dtype=torch.bool), y_in,
                                                   torch.tensor([x.size(1)]))[0]
                if giusta:
                    prev = prev - sum(b.log_softmax(-1)[t, v] for t, v in enumerate(y))
                else:
                    for t, v in enumerate(y[:-1]):
                        altri = b[t].clone()
                        altri[v] = float('-inf')
                        prev = prev + PESI['cringe'] * torch.log(1 + torch.exp(b[t, v] - altri.max()))
        return (PESI['ricostruzione'] * entropia / segmenti
                + (PESI['riflessi_oro'] * oro + PESI['riflessi_previsti'] * prev) / (n * k * ld)
                + PESI['ponte'] * ponte / (n * lp)), giusta

    def test_perdita_come_una_figlia_alla_volta(self):
        for nome, m in RETI.items():
            for passi in (0, 60):                       # tutte sbagliate all'inizio; poi in parte giuste
                torch.manual_seed(4)
                modello = dpd.ModelloDPD(len(self.voc), len(self.lingue), m)
                neurale.xavier(modello)
                ott, a = torch.optim.Adam(modello.parameters(), lr=0.01), {'pesi': PESI}
                for _ in range(passi):
                    ott.zero_grad()
                    dpd.perdita(modello, self.dpd, [0, 1, 2], a, 0).backward()
                    ott.step()
                modello.eval()
                for idx in ([0, 1, 2, 3, 4, 5], [1, 0], [5]):
                    insieme = dpd.perdita(modello, self.dpd, idx, a, 0)
                    self.assertAlmostEqual(insieme.item(), self.ingenua(modello, idx)[0].item(), places=4, msg=f'{nome} {passi} {idx}')

    def test_gradienti(self):
        """Ogni termine da solo: dove manda il gradiente. L'uscita della ricostruzione non sente i riflessi; la previsione e
        il ponte arrivano fino al codificatore della ricostruzione; l'oro resta nella rete dei riflessi."""
        attesi = {'ricostruzione': {'d2p', 'uscita'}, 'riflessi_oro': {'p2d'}, 'riflessi_previsti': {'d2p', 'ponte', 'p2d'},
                  'ponte': {'d2p', 'ponte'}}
        for nome, m in RETI.items():
            for termine, dove in attesi.items():
                torch.manual_seed(5)
                modello = dpd.ModelloDPD(len(self.voc), len(self.lingue), m)
                neurale.xavier(modello)
                pesi = {**{k: 0.0 for k in PESI}, termine: 1.0, 'cringe': 1.0, 'cringe_k': 2}
                dpd.perdita(modello, self.dpd, [0, 1, 2, 3], {'pesi': pesi}, 0).backward()
                forte = lambda ps: any(p.grad is not None and p.grad.abs().sum() > 0 for p in ps)
                uscita = modello.d2p.fuori if nome == 'transformer' else modello.d2p.classifica
                sente = {k for k, ps in (('d2p', modello.d2p.cod.parameters()), ('uscita', uscita.parameters()),
                                         ('ponte', modello.ponte.parameters()), ('p2d', modello.p2d.cod.parameters())) if forte(ps)}
                self.assertEqual(sente, dove, f'{nome} {termine}')
                tabella = modello.segmenti(torch.arange(len(self.voc)))     # condivisa: la stessa in tutte e due le reti
                p2d = modello.p2d.emb if nome == 'transformer' else modello.p2d.emb.segmento
                self.assertIs(p2d, modello.d2p.emb if nome == 'transformer' else modello.d2p.emb.segmento)
                self.assertEqual(tabella.shape[1], m['dim_emb'])

    def test_coerenza(self):
        """La coerenza da sola: senza dropout e senza disturbo utile due versioni uguali non pesano; disturbate sì, e il peso
        è quello dell'epoca. Senza «riflessi» la rete dei riflessi non c'è."""
        m = {**RETI['transformer'], 'riflessi': None}
        torch.manual_seed(6)
        modello = dpd.ModelloDPD(len(self.voc), len(self.lingue), m)
        self.assertIsNone(modello.p2d)
        neurale.xavier(modello)
        modello.eval()
        a = {'coerenza': {'rampa': 4, 'scala': 100.0}}
        sola = dpd.perdita(modello, self.dpd, [1], {}, 0).item()            # una figlia sola: il disturbo non cambia niente
        self.assertAlmostEqual(dpd.perdita(modello, self.dpd, [1], a, 9).item(), sola, places=5)
        torch.manual_seed(7)
        poco = dpd.perdita(modello, self.dpd, [0, 2, 3, 4], a, 0).item()
        torch.manual_seed(7)
        tanto = dpd.perdita(modello, self.dpd, [0, 2, 3, 4], a, 4).item()
        torch.manual_seed(7)
        niente = dpd.perdita(modello, self.dpd, [0, 2, 3, 4], {'coerenza': {'rampa': 4, 'scala': 0.0}}, 4).item()
        self.assertGreater(poco, niente)
        self.assertAlmostEqual((poco - niente) / (tanto - niente), math.exp(-5), places=3)


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Impara(unittest.TestCase):
    """Il DPD con la coerenza sul banco minimo, per tutte e due le reti: impara la ricostruzione e i riflessi delle serie di
    addestramento; un allenamento intero (qui corto) si ricarica, dà le candidate del fascio e le riclassifica con la sua
    rete dei riflessi."""

    @classmethod
    def setUpClass(cls):
        cls.dati, cls.risultati = tempfile.mkdtemp(), tempfile.mkdtemp()
        banco_minimo(cls.dati)
        cls.lingue, cls.serie = dati.leggi(cls.dati, 'minimo', 'ufficiale')
        cls.uscite, cls.modelli = {}, {}
        for nome, m in RETI.items():
            m = cls.modelli[nome] = {**m, 'dim_emb': 32, 'ff': 64, 'strati': 1}
            if nome == 'gru':
                m.update({'dim': 32, 'riflessi': {'dim': 32, 'dropout': 0.0}})
            conf = {'nome': f'dpd_{nome}', 'modello': m,
                    'allenamento': {'lr': 0.005, 'beta2': 0.999, 'lotto': 4, 'epoche': 8, 'riscaldamento': 1, 'clip': None,
                                    'registra_ogni': 1000, 'pesi': PESI, 'coerenza': {'rampa': 3, 'scala': 5.0}}}
            uscita = os.path.join(cls.risultati, 'minimo', 'ufficiale', conf['nome'], 'seme0')
            cls.uscite[nome] = (uscita, neurale.allena(conf, 'minimo', 'ufficiale', 0, cls.dati, uscita, registro=lambda x: None))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dati, ignore_errors=True)
        shutil.rmtree(cls.risultati, ignore_errors=True)

    def test_impara(self):
        tr = [s for s in self.serie if s.parte == 'train']
        simboli = {t for s in tr for f in [s.proto, *s.figlie.values()] for t in f}
        voc = neurale.Vocabolario(simboli | {f'<lingua:{l}>' for l in self.lingue})
        serie = dpd.Serie(tr, self.lingue, voc, 'cpu')
        for nome, m in self.modelli.items():
            torch.manual_seed(0)
            modello = dpd.ModelloDPD(len(voc), len(self.lingue), m)
            neurale.xavier(modello)
            ott = torch.optim.Adam(modello.parameters(), lr=0.005)
            for passo in range(200):
                ott.zero_grad()
                dpd.perdita(modello, serie, list(range(6)), {'pesi': PESI, 'coerenza': {'rampa': 10, 'scala': 5.0}}, passo).backward()
                ott.step()
            prev = neurale.decodifica(modello, [neurale.ingresso(s, self.lingue, voc) for s in tr], voc, 'cpu', 8)
            self.assertGreaterEqual(sum(p == s.proto for p, s in zip(prev, tr)), 5, nome)
            self.assertGreaterEqual(neurale.misura_riflessi(modello, voc, self.lingue, tr, 'cpu', 8)['ACC'], 0.75, nome)

    def test_si_ricarica(self):
        for nome, (uscita, r) in self.uscite.items():
            self.assertEqual(r['riflessi']['dev']['n'], 2)
            modello, c = neurale.carica(os.path.join(uscita, 'modello.pt'))
            self.assertEqual(sum(p.numel() for p in modello.parameters()), r['parametri'])
            voc = neurale.Vocabolario(c['simboli'])
            for parte in ('dev', 'test'):
                ss = [s for s in self.serie if s.parte == parte]
                prev = neurale.decodifica(modello, [neurale.ingresso(s, self.lingue, voc) for s in ss], voc, 'cpu', c['lung_max'])
                with open(os.path.join(uscita, f'previsioni_{parte}.tsv'), encoding='utf-8') as f:
                    self.assertEqual([x.rstrip('\n').split('\t')[1] for x in f], [' '.join(p) for p in prev])

    def test_si_riclassifica_da_solo(self):
        for nome, (uscita, _) in self.uscite.items():
            sistema = f'dpd_{nome}_x1'
            base = os.path.join(self.risultati, 'minimo', 'ufficiale', 'insiemi', sistema, 'semi0')
            pesi = os.path.join(uscita, 'modello.pt')
            neurale.valuta_insieme([pesi], 'minimo', 'ufficiale', self.dati, base, (4,), tipo=sistema, membri=[[f'dpd_{nome}', 0]])
            lavoro = coda.Riclassifica('minimo', 'ufficiale', ('x',), (0,), 4, 'x', 0)
            r = neurale.riclassifica(dict(zip(('dev', 'test'), coda.candidate(self.risultati, coda.base(lavoro), sistema, 4))), pesi,
                                     'minimo', 'ufficiale', self.dati,
                                     os.path.join(self.risultati, 'minimo', 'ufficiale', 'insiemi', f'{sistema}+dpd_{nome}', 'semi0'),
                                     tipo=f'{sistema}+dpd_{nome}', membri=[[f'dpd_{nome}', 0]] * 2,
                                     base={'tipo': sistema, 'membri': [[f'dpd_{nome}', 0]]}, riflesso=[f'dpd_{nome}', 0])
            self.assertEqual(len(r['griglia']), 70)
        neurale.concludi(self.risultati, self.dati, registro=lambda x: None)
        for nome in RETI:
            with open(os.path.join(self.risultati, 'minimo', 'ufficiale', 'insiemi', f'dpd_{nome}_x1+dpd_{nome}', 'semi0', 'fascio4',
                                   'risultati.json'), encoding='utf-8') as f:
                self.assertEqual(json.load(f)['misure']['test']['n'], 1)


if __name__ == '__main__':
    unittest.main()
