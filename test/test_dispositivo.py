"""Sulla scheda nessun calcolo mescola tensori della scheda e della CPU. Dove si collauda una scheda non c'è, e un errore così si
vedrebbe solo sul pod, che costa: qui la si finge, con tensori che dicono di stare su un altro dispositivo («meta») e fanno i
conti sulla CPU. Un'operazione che ne riceve di tutti e due si ferma, come farebbe CUDA, tranne dove CUDA li accetta (gli
indici e le lunghezze sulla CPU, gli scalari). Tutto il giro: allenamento, insieme con il fascio, riclassificazione."""
import contextlib
import os
import shutil
import tempfile
import unittest
from unittest import mock

try:
    import torch
    from torch.utils._mode_utils import no_dispatch
    from torch.utils._python_dispatch import TorchDispatchMode
    from torch.utils._pytree import tree_flatten, tree_map, tree_unflatten
    from ricostruzione import neurale
    from test import test_neurale as banco
except ImportError:
    neurale = None

if neurale is not None:
    SCHEDA, CPU = torch.device('meta'), torch.device('cpu')

    class SullaScheda(torch.Tensor):
        @staticmethod
        def __new__(cls, vero):
            t = torch.Tensor._make_wrapper_subclass(cls, vero.size(), strides=vero.stride(), dtype=vero.dtype,
                                                    storage_offset=vero.storage_offset(), device=SCHEDA)
            t.vero = vero
            return t

        __torch_function__ = torch._C._disabled_torch_function_impl

        @classmethod
        def __torch_dispatch__(cls, func, types, args=(), kwargs=None):
            return calcola(func, args, kwargs or {})

        def tolist(self):
            return self.vero.tolist()

    def calcola(func, args, kwargs):
        nome = func._schema.name.split('::')[1]
        foglie, forma = tree_flatten((args, kwargs))
        sopra = [x for x in foglie if isinstance(x, SullaScheda)]
        sotto = [x for x in foglie if isinstance(x, torch.Tensor) and not isinstance(x, SullaScheda) and x.dim()]
        ammessa = (nome in ('_pack_padded_sequence', '_pad_packed_sequence', 'copy_')
                   or nome in ('index', 'index_put_') and isinstance(args[0], SullaScheda))
        if sopra and sotto and not ammessa:
            raise RuntimeError(f'{func}: tensori su due dispositivi, {[tuple(x.shape) for x in sopra + sotto]}')
        verso = kwargs.get('device') or (SCHEDA if sopra else CPU)
        veri = [x.vero if isinstance(x, SullaScheda) else CPU if isinstance(x, torch.device) else x for x in foglie]
        a, k = tree_unflatten(veri, forma)
        out = func(*a, **k)
        if nome.endswith('_') and not nome.startswith('_'):                 # sul posto: resta l'oggetto di prima
            if torch.Tag.inplace_view in func.tags and sopra:               # e se cambia forma (transpose_) la cambia anche
                prima = torch._C._meta_in_tls_dispatch_include()            # lui, come in return_and_correct_aliasing
                torch._C._set_meta_in_tls_dispatch_include(True)
                try:
                    with no_dispatch():
                        func(*args, **kwargs)
                finally:
                    torch._C._set_meta_in_tls_dispatch_include(prima)
            return args[0]
        if verso == CPU:
            return out
        if nome in ('_pack_padded_sequence', '_pad_packed_sequence'):       # le lunghezze stanno sempre sulla CPU
            return SullaScheda(out[0]), out[1]
        return tree_map(lambda x: SullaScheda(x) if isinstance(x, torch.Tensor) else x, out)

    class FintaScheda(TorchDispatchMode):
        def __torch_dispatch__(self, func, types, args=(), kwargs=None):
            return calcola(func, args, kwargs or {})

    _tensor = torch.tensor

    def tensor(dati, *, device=None, **k):
        """torch.tensor() su «meta» non tiene i numeri: si fa sulla CPU e poi si sposta."""
        t = _tensor(dati, **k)
        return t.to(device) if device is not None else t

    @contextlib.contextmanager
    def finta_scheda():
        with FintaScheda(), mock.patch.object(torch, 'tensor', tensor):
            yield


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Dispositivo(unittest.TestCase):
    def setUp(self):
        self.dati, self.risultati = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dati, True)
        self.addCleanup(shutil.rmtree, self.risultati, True)
        banco.banco_minimo(self.dati)

    def test_la_finta_scheda_si_accorge(self):
        with finta_scheda():
            x, y = torch.ones(3).to(SCHEDA), torch.ones(3)
            self.assertEqual(((x + x) * 2).cpu().tolist(), [4.0, 4.0, 4.0])
            self.assertEqual(x[torch.tensor([0, 2])].tolist(), [1.0, 1.0])
            for sbaglio in (lambda: x + y, lambda: torch.cat([y, x]), lambda: y[x.long()]):
                with self.assertRaises(RuntimeError):
                    sbaglio()

    def test_tutto_il_giro(self):
        """Gli stessi allenamenti sulla CPU e sulla finta scheda: nessun miscuglio, e gli stessi numeri."""
        pesi = {'ricostruzione': 1.0, 'ponte': 0.5, 'riflessi_oro': 0.5, 'riflessi_previsti': 0.5, 'cringe': 0.3, 'cringe_k': 2}
        coerenza = {'rampa': 2, 'scala': 10.0}
        t = {'tipo': 'dpd', 'rete': 'transformer', 'dim_emb': 16, 'teste': 2, 'strati': 1, 'ff': 16, 'dropout': 0.0}
        g = {'tipo': 'dpd', 'rete': 'gru', 'dim_emb': 16, 'dim': 8, 'strati': 2, 'ff': 16, 'dropout': 0.0}
        modelli = {
            'dpd_t': ({**t, 'riflessi': {'dropout': 0.0}}, {'pesi': pesi, 'coerenza': coerenza}),
            'dpd_g': ({**g, 'riflessi': {'dropout': 0.0, 'dim': 8}}, {'pesi': pesi}),
            'pi_g': ({**g, 'riflessi': None}, {'coerenza': coerenza}),
            'tra': (banco.TRANSFORMER, {}),
            'gru': (banco.GRU, {}),
            'rifl': ({**banco.TRANSFORMER, 'prenorm': True, 'embedding_separati': True, 'lingua': False},
                     {'lotto_per_serie': True, 'perdita': 'somma_per_esempio'}),
        }
        esiti = {}
        for d, contesto in (('cpu', contextlib.nullcontext), ('meta', finta_scheda)):
            base = os.path.join(self.risultati, d, 'minimo', 'ufficiale')
            perdite = []
            with contesto():
                for nome, (m, a) in modelli.items():
                    conf = {'nome': nome, 'modello': m,
                            'allenamento': {'lr': 0.005, 'lotto': 4, 'epoche': 4, 'riscaldamento': 1, 'registra_ogni': 1, **a}}
                    if nome == 'rifl':
                        conf['compito'] = 'riflessi'
                    neurale.allena(conf, 'minimo', 'ufficiale', 0, self.dati, os.path.join(base, nome, 'seme0'), d,
                                   registro=perdite.append)
                gruppo = [n for n in modelli if n != 'rifl']
                uscita = os.path.join(base, 'insiemi', 'tutti', 'semi0')
                e = neurale.valuta_insieme([os.path.join(base, n, 'seme0', 'modello.pt') for n in gruppo], 'minimo', 'ufficiale',
                                           self.dati, uscita, (1, 3), dispositivo=d, tipo='tutti', membri=[[n, 0] for n in gruppo])
                candidate = {p: os.path.join(uscita, 'fascio3', f'candidate_{p}.tsv.gz') for p in ('dev', 'test')}
                griglie = [neurale.riclassifica(candidate, os.path.join(base, n, 'seme0', 'modello.pt'), 'minimo', 'ufficiale',
                                                self.dati, os.path.join(base, 'insiemi', f'tutti+{n}', 'semi0'), d)['griglia']
                           for n in ('dpd_t', 'dpd_g', 'rifl')]
            esiti[d] = (perdite, {k: r['misure'] for k, r in e.items()}, griglie,
                           {p: neurale.leggi_candidate(c) for p, c in candidate.items()})
        self.assertEqual(esiti['cpu'][0], esiti['meta'][0])               # le perdite di ogni epoca, a tre cifre
        self.assertEqual(esiti['cpu'][1:3], esiti['meta'][1:3])
        for p in ('dev', 'test'):
            a, b = esiti['cpu'][3][p], esiti['meta'][3][p]
            self.assertEqual({k: [x[2] for x in v] for k, v in a.items()}, {k: [x[2] for x in v] for k, v in b.items()})


if __name__ == '__main__':
    unittest.main()
