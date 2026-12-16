import gzip
import os
import pickle
import tempfile
import unittest
from collections import OrderedDict

from ricostruzione import serie, wikihan


def scrivi(cartella, nome, righe):
    with gzip.open(os.path.join(cartella, nome), 'wt', encoding='utf-8') as f:
        for r in righe:
            f.write('\t'.join(r) + '\n')


class Serie(unittest.TestCase):
    """Un pacchetto minimo: latino pater con riflessi italiano, spagnolo, francese (attraverso il francese antico) e
    un romeno legato solo dai discendenti dichiarati, che non conta."""

    def setUp(self):
        self.cartella = tempfile.mkdtemp()
        v = lambda k, l, lemma, r='f': [k, l, lemma, '1', r, '\\N', 's.', '']
        scrivi(self.cartella, 'lessemi.tsv.gz', [
            v('ine:p', 'ine-pro', 'ph₂tḗr', 't'), v('la:pater', 'la', 'pater'), v('la:solo', 'la', 'solus'),
            v('it:padre', 'it', 'padre'), v('es:padre', 'es', 'padre'), v('fro:pere', 'fro', 'pere'),
            v('fr:pere', 'fr', 'père'), v('ro:x', 'ro', 'x'), v('it:solo', 'it', 'solo')])
        ip = lambda k, e, et='Wiktionary': [k, e, et, 'accolta', '3', 'etimo', '']
        scrivi(self.cartella, 'ipotesi.tsv.gz', [
            ip('h1', 'la:pater'), ip('h2', 'it:padre'), ip('h3', 'es:padre'), ip('h4', 'fro:pere'), ip('h5', 'fr:pere'),
            ip('h6', 'ro:x', 'Wiktionary (discendente dichiarato)'), ip('h7', 'it:solo')])
        r = lambda h, e, et, t='eredita': [h + '#0', h, e, et, t, '1', '\\N', '\\N', '3']
        scrivi(self.cartella, 'relazioni.tsv.gz', [
            r('h1', 'la:pater', 'ine:p'), r('h2', 'it:padre', 'la:pater'), r('h3', 'es:padre', 'la:pater'),
            r('h4', 'fro:pere', 'la:pater'), r('h5', 'fr:pere', 'fro:pere'), r('h6', 'ro:x', 'la:pater'),
            r('h7', 'it:solo', 'la:solo')])
        scrivi(self.cartella, 'pronunce.tsv.gz', [])

    def test_riflessi(self):
        p = serie.Pacchetto(self.cartella)
        righe, _, _ = serie.costruisci(p, 'latino', serie.COMPITI['latino'])
        self.assertEqual(len(righe), 1, 'solus ha un solo riflesso: non entra')
        chiave, famiglia, df, dc, proto, ro, fr, it, es, pt = righe[0]
        self.assertEqual((chiave, famiglia, proto), ('la:pater', 'ine:p', 'p a t e r'))
        self.assertEqual((ro, fr, it, es, pt), ('-', 'p è r e', 'p a d r e', 'p a d r e', '-'))

    def test_divisione_fissa(self):
        self.assertEqual(serie.parte('latino|ine:p'), serie.parte('latino|ine:p'))
        conte = {}
        for i in range(2000):
            conte[serie.parte(str(i))] = conte.get(serie.parte(str(i)), 0) + 1
        self.assertTrue(1500 < conte['train'] < 1700 and 150 < conte['dev'] < 250, conte)


class WikiHan(unittest.TestCase):
    def test_lettore_rifiuta_le_classi(self):
        f = tempfile.NamedTemporaryFile(delete=False)
        pickle.dump(OrderedDict(a=1), f)
        f.close()
        with open(f.name, 'rb') as g, self.assertRaises(pickle.UnpicklingError):
            wikihan.Lettore(g).load()

    def test_lettore_accetta_i_tipi_di_base(self):
        f = tempfile.NamedTemporaryFile(delete=False)
        pickle.dump((['x'], {'k': {'protoform': {'p': ['a']}, 'daughters': {}}}), f)
        f.close()
        with open(f.name, 'rb') as g:
            self.assertEqual(wikihan.Lettore(g).load()[0], ['x'])


if __name__ == '__main__':
    unittest.main()
