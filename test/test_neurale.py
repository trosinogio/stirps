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
from unittest import mock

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

    def test_fasci_e_confronti(self):
        """Una gara con i suoi fasci non sceglie un sistema con un altro fascio; un confronto appaia i gruppi del
        sistema riclassificato con quelli della sua base (le stesse membra) e dà il t appaiato."""
        for g in range(2):
            for sistema, fascio, acc, extra in (('x', 10, 0.9, {}), ('xr', 10, 0.55 + g / 50,
                                                                     {'base': {'membri': [['m', g]] * 2}})):
                uscita = os.path.join(self.risultati, 'b', 'd', 'insiemi', sistema, f'semi{g}', f'fascio{fascio}')
                os.makedirs(uscita)
                with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
                    json.dump({'banco': 'b', 'divisione': 'd', 'tipo': sistema, 'fascio': fascio,
                               'membri': [['m', g]] * 2 + [['r', g]], 'misure': {p: {'ACC': acc, 'TED': 1.0}
                                                                                 for p in ('dev', 'test')}, **extra}, f)
        rif = {'sistema': 'R', 'ACC': 0.5, 'dev_std': 0.01, 'n': 20,
               'gare': [{'nome': 'A', 'sistemi': ['x', 'y'], 'fasci': [5]}],
               'confronti': [{'nome': 'C', 'sistema': 'xr', 'fascio': 10, 'base': 'y', 'fascio_base': 5}]}
        testo = neurale.riassumi(self.risultati, stato_arte={'b': {'d': rif}})
        self.assertIn('- b/d, A: x, fascio 5', testo)
        confronto = [r for r in testo.splitlines() if r.startswith('- b/d, C:')]
        self.assertEqual(len(confronto), 1)
        self.assertIn('su 2 gruppi appaiati', confronto[0])            # xr 55% e 57%, y 50% e 51%: +5,5 punti
        self.assertIn('+5,50 punti, t appaiato', confronto[0])

    def test_riferimenti_della_gara(self):
        """Una gara può avere i suoi riferimenti: un numero pubblicato, o un nostro allenamento di partenza, preso dai suoi
        semi; il banco può non avere un numero pubblicato."""
        for g, acc in enumerate((0.40, 0.42)):
            uscita = os.path.join(self.risultati, 'b', 'd', 'partenza', f'seme{g}')
            os.makedirs(uscita)
            with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
                json.dump({'banco': 'b', 'divisione': 'd', 'conf': {'nome': 'partenza'}, 'epoca_migliore': 1,
                           'misure': {p: {'ACC': acc, 'TED': 1.0} for p in ('dev', 'test')}}, f)
        gara = {'nome': 'A', 'sistemi': ['x'], 'riferimenti': [{'sistema': 'P', 'ACC': 0.5, 'dev_std': 0.01, 'n': 10},
                                                                {'base': 'partenza'}, {'base': 'mai_vista'}]}
        testo = neurale.riassumi(self.risultati, stato_arte={'b': {'d': {'gare': [gara]}}})
        scelta = next(r for r in testo.splitlines() if r.startswith('- b/d, A: x'))
        self.assertIn('contro P (50,00% ± 1,00 su 10): +10,50 punti', scelta)
        self.assertIn('contro partenza (41,00% ± 1,41 su 2): +19,50 punti', scelta)
        self.assertNotIn('mai_vista', scelta)

    def test_sviluppo_incrociato(self):
        """In una gara tra riclassificati e no vale, dei riclassificati, lo sviluppo a metà incrociate: xr ha l'80% con b e
        peso scelti sulle stesse parole, ma il 55% incrociato, e vince x (60%). Senza la richiesta vale l'altro. Due sistemi
        fatti con modelli diversi ma con gli stessi semi si confrontano a coppie."""
        for g in range(2):
            uscita = os.path.join(self.risultati, 'b', 'd', 'insiemi', 'xr', f'semi{g}', 'fascio5')
            os.makedirs(uscita)
            with open(os.path.join(uscita, 'risultati.json'), 'w', encoding='utf-8') as f:
                json.dump({'banco': 'b', 'divisione': 'd', 'tipo': 'xr', 'fascio': 5, 'membri': [['m', g], ['n', g], ['r', 7]],
                           'base': {'membri': [['m', g], ['n', g]]}, 'sviluppo_incrociato': 0.55,
                           'misure': {p: {'ACC': 0.8, 'TED': 1.0} for p in ('dev', 'test')}}, f)
        gara = {'nome': 'A', 'sistemi': ['x', 'xr']}
        confronto = {'nome': 'C', 'sistema': 'xr', 'fascio': 5, 'base': 'y'}
        testo = neurale.riassumi(self.risultati, stato_arte={'b': {'d': {'gare': [gara], 'confronti': [confronto]}}})
        self.assertIn('- b/d, A: xr, fascio 5', testo)
        self.assertNotIn('classifica', testo)
        self.assertIn('+29,50 punti', next(r for r in testo.splitlines() if r.startswith('- b/d, C:')))      # y: 50% e 51%
        testo = neurale.riassumi(self.risultati, stato_arte={'b': {'d': {'gare': [{**gara, 'sviluppo': 'incrociato'}]}}})
        self.assertIn('- b/d, A: x, fascio 5, su 2 gruppi: sviluppo 60,50%', testo)
        self.assertIn('x 60,50% · xr 55,00%', testo)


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


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Riclassificazione(unittest.TestCase):
    """Il modello dei riflessi (dalla protoforma alle figlie, con le opzioni di Jambu) e la riclassificazione in due
    tempi: la griglia per gruppo, poi la media degli ottimi e le misure."""

    @classmethod
    def setUpClass(cls):
        cls.dati = tempfile.mkdtemp()
        cls.risultati = tempfile.mkdtemp()
        banco_minimo(cls.dati)
        cls.conf = {'nome': 'rifl', 'compito': 'riflessi',
                    'modello': {**TRANSFORMER, 'prenorm': True, 'embedding_separati': True, 'lingua': False,
                                'dropout_attenzione': 0.1},
                    'allenamento': {'lr': 0.005, 'eps': 1e-9, 'lotto': 2, 'lotto_per_serie': True,
                                    'perdita': 'somma_per_esempio', 'epoche': 30, 'riscaldamento': 1,
                                    'registra_ogni': 1000}}
        cls.uscita = os.path.join(cls.risultati, 'minimo', 'ufficiale', 'rifl', 'seme0')
        cls.r = neurale.allena(cls.conf, 'minimo', 'ufficiale', 0, cls.dati, cls.uscita, registro=lambda x: None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dati, ignore_errors=True)
        shutil.rmtree(cls.risultati, ignore_errors=True)

    def test_parametri_dei_modelli_di_prima(self):
        """Senza le opzioni nuove i pesi hanno i nomi e le forme di prima: i modelli già allenati si caricano."""
        import hashlib
        radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for nome, impronta in (('transformer_kim', '89421e885631ce24'), ('gru_lu', 'b1c31b275861a658')):
            with open(os.path.join(radice, 'conf', f'{nome}.json'), encoding='utf-8') as f:
                m = neurale.costruisci_modello(json.load(f), 50, 8)
            nomi = sorted((n, tuple(v.shape)) for n, v in m.state_dict().items())
            self.assertEqual(hashlib.sha256(repr(nomi).encode()).hexdigest()[:16], impronta, nome)

    def test_modello_dei_riflessi(self):
        """Un esempio per figlia attestata, le previsioni con la lingua nella chiave, i pesi che si ricaricano."""
        lingue, serie = dati.leggi(self.dati, 'minimo', 'ufficiale')
        voc = neurale.Vocabolario({'a', 'b', 'c', 'x', '<lingua:A>', '<lingua:B>'})
        es, oro, chiavi = neurale.esempi_di([serie[0]], lingue, voc, riflessi=True)
        self.assertEqual(chiavi, ['k0\tA', 'k0\tB'])
        self.assertEqual(oro, [['a', 'b', 'c'], ['a', 'b', 'cx']])            # B è A con «x» attaccata all'ultimo segmento
        self.assertEqual(es[1][0], ([voc['<lingua:B>'], voc['c'], voc['b'], voc['a'], neurale.SEP], [2] * 5))
        self.assertEqual(self.r['misure']['dev']['n'], 2)                   # la serie di sviluppo ha due figlie
        with open(os.path.join(self.uscita, 'previsioni_dev.tsv'), encoding='utf-8') as f:
            self.assertEqual([r.split('\t')[:2] for r in f], [['k6', 'A'], ['k6', 'B']])
        modello, c = neurale.carica(os.path.join(self.uscita, 'modello.pt'))
        self.assertIsNotNone(modello.emb_uscita)
        self.assertIsNone(modello.lingua)

    def test_scegli(self):
        c = [(-0.1, 0, 2, ['a']), (-0.5, 2, 2, ['b'])]
        self.assertEqual(neurale.scegli(c, 1, 4.2), ['a'])                  # solo la prima candidata
        self.assertEqual(neurale.scegli(c, 2, 0.3), ['a'])                  # -0,1 contro -0,2
        self.assertEqual(neurale.scegli(c, 2, 0.6), ['b'])                  # -0,1 contro 0,1
        self.assertEqual(neurale.scegli([(-0.1, 1, 2, ['a']), (-0.1, 1, 2, ['b'])], 2, 1.0), ['a'])
        self.assertEqual(neurale.scegli([], 5, 1.0), [])

    def test_riclassifica_e_concludi(self):
        """La prima metà su candidate scritte qui (la forma giusta seconda): griglia e riflessi per due gruppi; la
        seconda fissa b dalla media degli ottimi (arrotondata, la metà in su) e il peso dalla media, e scrive le
        misure di ogni gruppo."""
        _, serie = dati.leggi(self.dati, 'minimo', 'ufficiale')
        pesi = os.path.join(self.uscita, 'modello.pt')
        uscite = []
        for g in (0, 1):
            cand = os.path.join(self.risultati, 'minimo', 'ufficiale', 'insiemi', 'base_x1', f'semi{g}', 'fascio3')
            os.makedirs(cand)
            file = {}
            for p in ('dev', 'test'):
                file[p] = os.path.join(cand, f'candidate_{p}.tsv.gz')
                with gzip.open(file[p], 'wt', encoding='utf-8') as f:
                    for s in serie:
                        if s.parte == p:
                            f.write(f'{s.chiave}\t1\t-0.10000\t-0.20000\tc c c\n')
                            f.write(f'{s.chiave}\t2\t-0.30000\t-0.60000\t{" ".join(s.proto)}\n')
            uscita = os.path.join(self.risultati, 'minimo', 'ufficiale', 'insiemi', 'base_x1+rifl', f'semi{g}')
            r = neurale.riclassifica(file, pesi, 'minimo', 'ufficiale', self.dati, uscita, tipo='base_x1+rifl',
                                     membri=[['base', g], ['rifl', 0]], base={'tipo': 'base_x1', 'membri': [['base', g]]},
                                     riflesso=['rifl', 0])
            self.assertEqual(len(r['griglia']), len(neurale.GRIGLIA_CANDIDATE) * len(neurale.GRIGLIA_PESI))
            self.assertEqual(r['fascio'], 3)
            self.assertEqual(r['ottimo'], max(r['griglia'], key=lambda x: (x[2], -x[0], -x[1])))
            with gzip.open(os.path.join(uscita, 'riflessi_dev.tsv.gz'), 'rt', encoding='utf-8') as f:
                righe = [x.rstrip('\n').split('\t') for x in f]
            self.assertEqual([x[:2] + x[5:6] for x in righe], [['k6', '1', '2'], ['k6', '2', '2']])
            uscite.append(uscita)
        for uscita, ottimo in zip(uscite, ([2, 0.3, 1.0], [4, 0.9, 1.0])):  # gli ottimi dei due gruppi, scritti qui
            with open(os.path.join(uscita, 'griglia.json'), encoding='utf-8') as f:
                g = json.load(f)
            g['ottimo'] = ottimo
            neurale.scrivi_json(os.path.join(uscita, 'griglia.json'), g)
            with gzip.open(os.path.join(uscita, 'riflessi_test.tsv.gz'), 'wt', encoding='utf-8') as f:
                f.write('k7\t1\t-0.10000\t-0.20000\t0\t2\t-9.0\tc c c\n')  # la giusta ridà le due figlie
                f.write(f'k7\t2\t-0.30000\t-0.60000\t2\t2\t-1.0\t{" ".join(serie[7].proto)}\n')
        neurale.concludi(self.risultati, self.dati, registro=lambda x: None)
        for uscita in uscite:
            with open(os.path.join(uscita, 'fascio3', 'risultati.json'), encoding='utf-8') as f:
                r = json.load(f)
            self.assertEqual((r['candidate'], r['peso'], r['gruppi_per_i_pesi']), (3, 0.6, 2))
            self.assertEqual(r['misure']['test']['ACC'], 1.0)               # -0,1 contro -0,3 + 0,6
            self.assertEqual(r['base']['tipo'], 'base_x1')
        with mock.patch.object(neurale.misure, 'misura', side_effect=AssertionError):
            neurale.concludi(self.risultati, self.dati, registro=lambda x: None)            # niente di nuovo da misurare
        with gzip.open(os.path.join(uscite[0], 'riflessi_test.tsv.gz'), 'wt', encoding='utf-8') as f:
            f.write('k7\t1\t-0.10000\t-0.20000\t2\t2\t-9.0\tc c c\n')
        neurale.concludi(self.risultati, self.dati, registro=lambda x: None)                # cambia solo il primo gruppo
        esatte = []
        for uscita in uscite:
            with open(os.path.join(uscita, 'fascio3', 'risultati.json'), encoding='utf-8') as f:
                esatte.append(json.load(f)['misure']['test']['ACC'])
        self.assertEqual(esatte, [0.0, 1.0])
        testo = neurale.riassumi(self.risultati, stato_arte={})
        self.assertIn('| minimo | ufficiale | rifl | 1 |', testo)          # nella tabella dei modelli dei riflessi
        self.assertIn('| minimo | ufficiale | base_x1+rifl | 3 | 2 |', testo)

    def test_sviluppo_a_meta_incrociate(self):
        """Lo sviluppo incrociato rifatto qui alla lettera: le famiglie intere in una metà o nell'altra, b e peso (la media
        degli ottimi dei gruppi) da una metà, l'esattezza sull'altra."""
        import hashlib
        import random
        cartella, risultati = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, cartella, True)
        self.addCleanup(shutil.rmtree, risultati, True)
        with open(os.path.join(cartella, 'fam.tsv'), 'w', encoding='utf-8') as f:
            f.write('chiave\tfamiglia\tdivisione\tprotoforma\tA\n')
            for i in range(60):
                f.write(f'k{i}\tf{i // 3}\tdev\tg\tg\n')
        dati.BANCHI['fam'] = {'file': 'fam.tsv', 'divisioni': {'d': 'divisione'}, 'ipa': False}
        self.addCleanup(dati.BANCHI.pop, 'fam')
        caso, gruppi = random.Random(3), []
        for g in range(3):
            uscita = os.path.join(risultati, 'fam', 'd', 'insiemi', 's', f'semi{g}')
            os.makedirs(uscita)
            candidate, giuste = {}, {b: {w: 0 for w in neurale.GRIGLIA_PESI} for b in neurale.GRIGLIA_CANDIDATE}
            for i in range(60):
                punti = sorted((round(-caso.random(), 5) for _ in range(10)), reverse=True)
                buona = caso.randrange(12)                      # il posto della forma giusta, a volte fuori dalle dieci
                candidate[i] = [(p, caso.randrange(3) if j != buona else 2, 'g' if j == buona else 'x')
                                for j, p in enumerate(punti)]
            for p in ('dev', 'test'):
                with gzip.open(os.path.join(uscita, f'riflessi_{p}.tsv.gz'), 'wt', encoding='utf-8') as f:
                    for i, cc in candidate.items() if p == 'dev' else ():
                        for j, (n, ridate, seg) in enumerate(cc, 1):
                            f.write(f'k{i}\t{j}\t{n:.5f}\t-1.0\t{ridate}\t2\t-1.0\t{seg}\n')
            neurale.scrivi_json(os.path.join(uscita, 'griglia.json'), {
                'banco': 'fam', 'divisione': 'd', 'tipo': 's', 'membri': [['m', g], ['r', g]], 'base': None, 'riflesso': None,
                'fascio': 10, 'ottimo': [2, 0.3, 0.5]})
            gruppi.append(candidate)

        def esatta(cc, b, w):
            punti = [n + w * r / 2 for n, r, _ in cc[:b]]
            return cc[punti.index(max(punti))][2] == 'g'
        prima = [i for i in range(60) if hashlib.sha256(f'f{i // 3}'.encode()).digest()[0] < 128]
        seconda = [i for i in range(60) if i not in prima]
        self.assertTrue(prima and seconda)
        attese = [0] * 3
        for qui, altrove in ((prima, seconda), (seconda, prima)):
            ottimi = []
            for candidate in gruppi:
                voci = [(sum(esatta(candidate[i], b, w) for i in qui), -b, -w) for b in neurale.GRIGLIA_CANDIDATE
                        for w in neurale.GRIGLIA_PESI]
                ottimi.append(max(voci))
            b = int(sum(-o[1] for o in ottimi) / 3 + 0.5)
            w = sum(-o[2] for o in ottimi) / 3
            for g, candidate in enumerate(gruppi):
                attese[g] += sum(esatta(candidate[i], b, w) for i in altrove)
        neurale.concludi(risultati, cartella, registro=lambda x: None)
        for g in range(3):
            with open(os.path.join(risultati, 'fam', 'd', 'insiemi', 's', f'semi{g}', 'fascio10', 'risultati.json'),
                      encoding='utf-8') as f:
                r = json.load(f)
            self.assertAlmostEqual(r['sviluppo_incrociato'], attese[g] / 60)
            self.assertEqual((r['candidate'], r['peso']), (2, 0.3))     # b e peso del sistema restano dagli ottimi interi


if __name__ == '__main__':
    unittest.main()
