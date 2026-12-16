import unittest

from ricostruzione.misure import distanza, misura
from ricostruzione.segmenti import pulisci_ipa, segmenta


class Segmenti(unittest.TestCase):
    def test_indoeuropeo(self):
        self.assertEqual(segmenta('ph₂tḗr'), ['p', 'h₂', 't', 'ḗ', 'r'])
        self.assertEqual(segmenta('kʷetwóres')[:2], ['kʷ', 'e'])
        self.assertEqual(segmenta('ǵr̥h₂nóm'), ['ǵ', 'r̥', 'h₂', 'n', 'ó', 'm'])

    def test_ipa(self):
        self.assertEqual(segmenta('t͡ɕʰy̯ɛn˨˩'), ['t͡ɕʰ', 'y̯', 'ɛ', 'n', '˨˩'])
        self.assertEqual(segmenta(pulisci_ipa('[ˈɡraː.tiːs]')), ['ɡ', 'r', 'aː', 't', 'iː', 's'])

    def test_nfc(self):
        self.assertEqual(segmenta('città'), ['c', 'i', 't', 't', 'à'])
        self.assertEqual(segmenta('citta\u0300'), segmenta('città'))


class Misure(unittest.TestCase):
    def test_distanza(self):
        self.assertEqual(distanza(list('kitten'), list('sitting')), 3)
        self.assertEqual(distanza([], list('abc')), 3)

    def test_misura(self):
        m = misura([(list('abc'), list('abc')), (list('abcd'), list('abd'))])
        self.assertEqual((m['n'], m['ACC'], m['TED']), (2, 0.5, 0.5))
        self.assertAlmostEqual(m['TER'], 1 / 7)
        self.assertAlmostEqual(m['NED'], (0 + 1 / 4) / 2)


if __name__ == '__main__':
    unittest.main()
