"""I modelli neurali imparano: su un banco minimo (la protoforma è la forma della prima figlia rovesciata) arrivano a
ricostruire bene l'addestramento. Si saltano se PyTorch non c'è."""
import os
import tempfile
import unittest

try:
    import torch  # noqa: F401
    from ricostruzione import dati, neurale
except ImportError:
    neurale = None


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Impara(unittest.TestCase):
    def setUp(self):
        self.cartella = tempfile.mkdtemp()
        parole = ['abc', 'bca', 'cab', 'acb', 'bac', 'cba', 'aab', 'bba']
        with open(os.path.join(self.cartella, 'minimo.tsv'), 'w', encoding='utf-8') as f:
            f.write('chiave\tdivisione\tprotoforma\tA\tB\n')
            for i, p in enumerate(parole):
                f.write(f'k{i}\t{"train" if i < 6 else ("dev" if i == 6 else "test")}\t{" ".join(reversed(p))}\t{" ".join(p)}\t{" ".join(p)}x\n')
        dati.BANCHI['minimo'] = {'file': 'minimo.tsv', 'divisioni': {'ufficiale': 'divisione'}, 'ipa': False}

    def prova(self, modello):
        conf = {'nome': 'prova', 'modello': modello,
                'allenamento': {'lr': 0.005, 'lotto': 6, 'epoche': 150, 'riscaldamento': 1, 'registra_ogni': 1000}}
        uscita = tempfile.mkdtemp()
        r = neurale.allena(conf, 'minimo', 'ufficiale', 0, self.cartella, uscita, registro=lambda x: None)
        self.assertTrue(os.path.exists(os.path.join(uscita, 'previsioni_test.tsv')))
        return r

    def test_transformer(self):
        r = self.prova({'tipo': 'transformer', 'dim': 32, 'teste': 2, 'strati_cod': 1, 'strati_dec': 1, 'ff': 64, 'dropout': 0.0})
        self.assertLessEqual(r['misure']['dev']['TED'], 1.0)

    def test_gru(self):
        r = self.prova({'tipo': 'gru', 'dim_emb': 32, 'dim': 32, 'dropout': 0.0})
        self.assertLessEqual(r['misure']['dev']['TED'], 1.0)


if __name__ == '__main__':
    unittest.main()
