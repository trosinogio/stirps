"""I modelli neurali imparano: su un banco minimo (la protoforma è la forma della prima figlia rovesciata) arrivano a
ricostruire bene l'addestramento. I pesi salvati ridanno le stesse previsioni; la ricerca a fascio di un insieme trova
le candidate della ricerca esaustiva; la decodifica avida di un modello solo è quella di genera(). Si saltano se
PyTorch non c'è."""
import gzip
import json
import math
import os
import shutil
import tempfile
import unittest

try:
    import torch
    from ricostruzione import dati, neurale
except ImportError:
    neurale = None

PAROLE = ['abc', 'bca', 'cab', 'acb', 'bac', 'cba', 'aab', 'bba']
TRANSFORMER = {'tipo': 'transformer', 'dim': 32, 'teste': 2, 'strati_cod': 1, 'strati_dec': 1, 'ff': 64, 'dropout': 0.0}
GRU = {'tipo': 'gru', 'dim_emb': 32, 'dim': 32, 'dropout': 0.0}


def banco_minimo(cartella):
    with open(os.path.join(cartella, 'minimo.tsv'), 'w', encoding='utf-8') as f:
        f.write('chiave\tdivisione\tprotoforma\tA\tB\n')
        for i, p in enumerate(PAROLE):
            f.write(f'k{i}\t{"train" if i < 6 else ("dev" if i == 6 else "test")}\t{" ".join(reversed(p))}\t'
                    f'{" ".join(p)}\t{" ".join(p)}x\n')
    dati.BANCHI['minimo'] = {'file': 'minimo.tsv', 'divisioni': {'ufficiale': 'divisione'}, 'ipa': False}


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Impara(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dati = tempfile.mkdtemp()
        cls.risultati = tempfile.mkdtemp()
        banco_minimo(cls.dati)
        cls.uscite = {}
        for nome, modello in (('transformer', TRANSFORMER), ('gru', GRU)):
            conf = {'nome': nome, 'modello': modello,
                    'allenamento': {'lr': 0.005, 'lotto': 6, 'epoche': 150, 'riscaldamento': 1, 'registra_ogni': 1000}}
            uscita = os.path.join(cls.risultati, 'minimo', 'ufficiale', nome, 'seme0')
            cls.uscite[nome] = (uscita, neurale.allena(conf, 'minimo', 'ufficiale', 0, cls.dati, uscita,
                                                       registro=lambda x: None))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dati, ignore_errors=True)
        shutil.rmtree(cls.risultati, ignore_errors=True)

    def test_impara(self):
        for nome, (uscita, r) in self.uscite.items():
            self.assertTrue(os.path.exists(os.path.join(uscita, 'previsioni_test.tsv')))
            self.assertLessEqual(r['misure']['dev']['TED'], 1.0, nome)

    def test_pesi(self):
        """I pesi salvati, ricaricati, ridanno le previsioni (avide) dell'allenamento."""
        lingue, serie = dati.leggi(self.dati, 'minimo', 'ufficiale')
        for nome, (uscita, _) in self.uscite.items():
            modello, c = neurale.carica(os.path.join(uscita, 'modello.pt'))
            self.assertEqual(c['lingue'], lingue)
            voc = neurale.Vocabolario(c['simboli'])
            self.assertEqual(voc.simboli, c['simboli'])
            for p in ('dev', 'test'):
                parte = [s for s in serie if s.parte == p]
                ins = neurale.Insieme([(neurale.ingresso(s, lingue, voc), None) for s in parte], 'cpu')
                prev, _ = neurale.decodifica_insieme([modello], ins, voc, c['lung_max'])
                with open(os.path.join(uscita, f'previsioni_{p}.tsv'), encoding='utf-8') as f:
                    attese = [r.rstrip('\n').split('\t')[1] for r in f]
                self.assertEqual([' '.join(x) for x in prev], attese, nome)

    def test_insieme_e_riassunto(self):
        """L'insieme dei due modelli, avido e a fascio: misure, previsioni, candidate; il riassunto li mette insieme
        agli allenamenti e sceglie sullo sviluppo."""
        uscita = os.path.join(self.risultati, 'minimo', 'ufficiale', 'insiemi', 'transformer_x1+gru_x1', 'semi0')
        pesi = [os.path.join(u, 'modello.pt') for u, _ in self.uscite.values()]
        esiti = neurale.valuta_insieme(pesi, 'minimo', 'ufficiale', self.dati, uscita, (1, 3),
                                       tipo='transformer_x1+gru_x1', membri=[['transformer', 0], ['gru', 0]])
        self.assertEqual(sorted(esiti), [1, 3])
        for k in (1, 3):
            self.assertTrue(os.path.exists(os.path.join(uscita, f'fascio{k}', 'risultati.json')))
            self.assertEqual(esiti[k]['misure']['test']['n'], 1)
        self.assertFalse(os.path.exists(os.path.join(uscita, 'fascio1', 'candidate_test.tsv.gz')))
        with gzip.open(os.path.join(uscita, 'fascio3', 'candidate_dev.tsv.gz'), 'rt', encoding='utf-8') as f:
            righe = [r.rstrip('\n').split('\t') for r in f]
        self.assertEqual([r[1] for r in righe], [str(i) for i in range(1, len(righe) + 1)])
        self.assertTrue(1 <= len(righe) <= 3)
        punteggi = [float(r[2]) for r in righe]
        self.assertEqual(punteggi, sorted(punteggi, reverse=True))
        testo = neurale.riassumi(self.risultati, stato_arte={})
        self.assertIn('| minimo | ufficiale | gru | 1 |', testo)
        self.assertIn('| minimo | ufficiale | transformer_x1+gru_x1 | 3 | 1 |', testo)
        self.assertIn('Scelta sullo sviluppo', testo)


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Gare(unittest.TestCase):
    """Dove lo stato dell'arte elenca le gare fissate prima, il riassunto sceglie dentro ciascuna, e un sistema fuori
    dalle gare (anche se va meglio sullo sviluppo) non cambia la scelta; senza gare sceglie tra tutti."""

    def setUp(self):
        self.risultati = tempfile.mkdtemp()
        for sistema, dev in (('x', 0.60), ('y', 0.50), ('z', 0.70)):
            for g in range(2):
                uscita = os.path.join(self.risultati, 'b', 'd', 'insiemi', sistema, f'semi{g}', 'fascio5')
                os.makedirs(uscita)
                misure = {p: {'ACC': dev + g / 100, 'TED': 1.0} for p in ('dev', 'test')}
                with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
                    json.dump({'banco': 'b', 'divisione': 'd', 'tipo': sistema, 'fascio': 5, 'membri': [['m', g]] * 2,
                               'misure': misure}, f)

    def tearDown(self):
        shutil.rmtree(self.risultati, ignore_errors=True)

    def test_gare(self):
        rif = {'sistema': 'R', 'ACC': 0.5, 'dev_std': 0.01, 'n': 20,
               'gare': [{'nome': 'A', 'sistemi': ['x', 'y']}, {'nome': 'B', 'sistemi': ['y']}]}
        testo = neurale.riassumi(self.risultati, stato_arte={'b': {'d': rif}})
        scelte = [r for r in testo.splitlines() if r.startswith('- b/d')]
        self.assertEqual([r.split(':')[0] + ':' + r.split(':')[1].split(',')[0] for r in scelte],
                         ['- b/d, A: x', '- b/d, B: y'])
        self.assertTrue(all('t di Welch' in r for r in scelte))
        senza = [r for r in neurale.riassumi(self.risultati, stato_arte={}).splitlines() if r.startswith('- b/d')]
        self.assertEqual(len(senza), 1)
        self.assertTrue(senza[0].startswith('- b/d: z, fascio 5, su 2 gruppi'))


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Fascio(unittest.TestCase):
    """Su modelli non allenati (pesi a caso, distribuzioni piatte): il caso più difficile per una ricerca."""

    def setUp(self):
        torch.manual_seed(0)
        self.n_voc = 9
        t = neurale.ModelloTransformer(self.n_voc, 2, 16, 2, 1, 1, 32, 0.0)
        g = neurale.ModelloGRU(self.n_voc, 2, 16, 16, 1, 0.0, 16)
        for m in (t, g):
            neurale.xavier(m)
            m.eval()
        self.t, self.g = t, g
        self.src = torch.tensor([[5, 6, 7, neurale.SEP, 6, 8, neurale.SEP], [7, 5, neurale.SEP, 8, 8, 6, neurale.SEP]])
        self.lin = torch.tensor([[1, 1, 1, 1, 2, 2, 2], [1, 1, 1, 2, 2, 2, 2]])

    @torch.no_grad()
    def punteggio(self, modelli, i, seq):
        """La log-probabilità di una sequenza (con la fine) per l'insieme, con forward() e l'ingresso forzato: un
        calcolo diverso da quello a passi della ricerca."""
        tgt_in = torch.tensor([[neurale.INIZIO] + seq[:-1]])
        lps = [m(self.src[i:i + 1], self.lin[i:i + 1], tgt_in).log_softmax(-1)[0] for m in modelli]
        lp = torch.logsumexp(torch.stack(lps), 0) - math.log(len(lps))
        return sum(lp[j, tok].item() for j, tok in enumerate(seq))

    def esaustiva(self, modelli, i, alfa):
        """Tutte le sequenze di uno o due segmenti più la fine (la forma vuota no: vale solo se non c'è altro)."""
        altri = [t for t in range(self.n_voc) if t != neurale.FINE]
        cand = [[a, neurale.FINE] for a in altri] + [[a, b, neurale.FINE] for a in altri for b in altri]
        valutate = [(self.punteggio(modelli, i, s) / len(s) ** alfa, s[:-1]) for s in cand]
        return sorted(valutate, key=lambda c: -c[0])

    def test_fascio_esaustivo(self):
        """Con un fascio più largo di tutte le sequenze possibili, la ricerca trova le stesse prime candidate, nello
        stesso ordine, della ricerca esaustiva: per un modello solo e per un insieme di due, con e senza la
        normalizzazione per lunghezza."""
        for modelli in ([self.g], [self.t], [self.t, self.g]):
            for alfa in (0.0, neurale.ALFA):
                trovate = neurale.cerca(modelli, self.src, self.lin, None, 3, 400, alfa)
                for i in range(2):
                    attese = self.esaustiva(modelli, i, alfa)[:5]
                    self.assertEqual([c[2] for c in trovate[i][:5]], [s for _, s in attese])
                    for (n, _, _), (m, _) in zip(trovate[i][:5], attese):
                        self.assertAlmostEqual(n, m, places=4)

    def test_avido_come_genera(self):
        for m in (self.t, self.g):
            self.assertTrue(torch.equal(neurale.avido([m], self.src, self.lin, None, 6), m.genera(self.src, self.lin, 6)))

    def test_due_copie(self):
        """Un insieme di due copie dello stesso modello decodifica come il modello."""
        for m in (self.t, self.g):
            self.assertTrue(torch.equal(neurale.avido([m, m], self.src, self.lin, None, 6),
                                        neurale.avido([m], self.src, self.lin, None, 6)))
            uno = neurale.cerca([m], self.src, self.lin, None, 6, 4)
            due = neurale.cerca([m, m], self.src, self.lin, None, 6, 4)
            self.assertEqual([[c[2] for c in x] for x in uno], [[c[2] for c in x] for x in due])
            for x, y in zip(uno, due):
                for a, b in zip(x, y):
                    self.assertAlmostEqual(a[0], b[0], places=4)


if __name__ == '__main__':
    unittest.main()
