"""Il banco «pie» (indoeuropeo.py, dati.leggi_pie) e la prova a rotazione (pieghe.py): le grafie, i blocchi senza parenti tra
addestramento e prova, sui dati veri nel repository, e le misure con le cinque pieghe insieme."""
import collections
import json
import os
import tempfile
import unittest

from ricostruzione import dati, indoeuropeo as ie, pieghe

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dati')


class Grafie(unittest.TestCase):
    def test_protoforma(self):
        for lemma, attesa in (('(h₁)s-ér-ih₂', 'h₁ s é r i h₂'), ('tr̥tyós ~ *tritós', 't r̥ t y ó s'), ('ḱu̯ṓ', 'ḱ w ṓ'),
                              ('Hyudʰ-tó-s', 'H y u dʰ t ó s'), ('ml̥h₃-tόs', 'm l̥ h₃ t ó s')):       # l'ultima ό è greca
            self.assertEqual(' '.join(ie.protoforma(lemma)), attesa)
        for lemma in ('kʷís#Determiner', 'dhau', 'gʷₑnestā', 'gew-γυῖον (guîon, “hand”)', 'pl̥keh'):       # segni dubbi, h nuda
            self.assertIsNone(ie.protoforma(lemma), lemma)

    def test_figlie(self):
        casi = (('hit', 'a-ša-a-an-za', 'ašānza'), ('hit', 'wa-a-tar', 'wātar'), ('hit', 'GÌR-aš', None), ('hit', '𒁹𒅖', None),
                ('ae', '𐬬𐬆𐬭𐬆𐬰𐬌𐬌𐬈𐬌𐬙𐬌', 'vərəziieiti'), ('ae', 'baraⁱti', 'baraiti'), ('peo', 'n-a-v /\u2060nāva\u2060/', 'nāva'),
                ('gmy', 'a-ne-mo', 'anemo'), ('la', 'Remus', None), ('la', '-bra', None), ('iir-pro', 'Hánǰas', 'Hánǰas'),
                ('gem-pro', 'Tīwaz', None), ('sla-pro', 'mьrzěti', 'mĭrzěti'), ('ru', 'овен', None))
        for lingua, forma, attesa in casi:
            f = ie.figlia(lingua, forma)
            self.assertEqual(f and ''.join(f), attesa, (lingua, forma))

    def test_posti(self):
        tutte = {l: (l, ['x']) for l in ie.FIGLIE}
        scelte = ie.posti(tutte)
        per_ramo = collections.Counter(ie.RAMO[l] for l in scelte)
        self.assertEqual(per_ramo['germanico'], 4)
        self.assertTrue({'got', 'non', 'ang', 'goh', 'lt', 'cu', 'sa', 'ae'} <= set(scelte))
        self.assertEqual(per_ramo['tocario'], 2)            # senza un limite entrano tutte


class Blocchi(unittest.TestCase):
    def riga(self, chiave, famiglia, tipo, *parenti):
        return {'chiave': chiave, 'famiglia': famiglia, 'tipo': tipo, 'parenti': set(parenti) | {chiave}}

    def test_i_parenti_stanno_insieme(self):
        """Una serie d'aiuto della famiglia di una parola di prova, o che ne ha una figlia, sta nel suo blocco; le altre sono
        sempre in addestramento."""
        righe = [self.riga(f'pie{i}', f'f{i}', 'prova', f'la{i}') for i in range(40)]
        righe += [self.riga(f'gem{i}', f'f{i}', 'aiuto', f'got{i}') for i in range(40)]          # la stessa famiglia
        righe += [self.riga(f'itc{i}', f'altra{i}', 'aiuto', f'la{i}') for i in range(40)]       # la stessa figlia
        righe += [self.riga('sla', 'estranea', 'aiuto', 'cu')]
        b = ie.blocchi(righe)
        self.assertEqual(b[:40], b[40:80])
        self.assertEqual(b[:40], b[80:120])
        self.assertEqual(b[120], '-')
        self.assertLessEqual(set(b[:40]), {'D', '0', '1', '2', '3', '4'})
        self.assertGreater(len(set(b[:40])), 3)

    def test_il_banco_vero(self):
        """Nei dati del repository: ogni parola di prova una volta sola, lo sviluppo sempre lo stesso e mai nella prova, e in
        nessuna piega una famiglia sta da due parti."""
        righe = list(ie.leggi_righe(DATI))
        famiglia = {r['chiave']: r['famiglia'] for r in righe}
        di_prova = {r['chiave'] for r in righe if r['tipo'] == 'prova'}
        self.assertTrue(all(int(r['rami']) > 1 for r in righe if r['tipo'] == 'prova'))
        viste, sviluppi = collections.Counter(), set()
        for k in range(ie.PIEGHE):
            _, serie = dati.leggi(DATI, 'pie', f'piega{k}')
            parti = collections.defaultdict(set)
            for s in serie:
                parti[s.parte].add(s.chiave)
            viste.update(parti['test'])
            sviluppi.add(frozenset(parti['dev']))
            fam = {p: {famiglia[c] for c in v} for p, v in parti.items()}
            self.assertFalse(fam['train'] & (fam['test'] | fam['dev'] | fam['altre']))
            self.assertFalse(fam['test'] & fam['dev'])
            self.assertTrue(all(set(s.figlie) <= set(ie.RAMO) for s in serie if s.parte in ('dev', 'test')))
            self.assertTrue(all(s.bersaglio is None for s in serie if s.parte in ('dev', 'test', 'altre')))
        self.assertEqual(len(sviluppi), 1)
        self.assertEqual(set(viste.values()), {1})
        self.assertEqual(set(viste) | next(iter(sviluppi)), di_prova)
        _, serie = dati.leggi(DATI, 'pie', 'sviluppo')
        self.assertEqual({s.parte for s in serie}, {'train', 'dev', 'fuori'})
        with open(os.path.join(DATI, 'manifesto.json'), encoding='utf-8') as f:
            m = json.load(f)['pie']
        self.assertEqual((m['righe'], m['per_tipo']['prova']), (len(righe), len(di_prova)))


class Pieghe(unittest.TestCase):
    def test_lasca(self):
        self.assertEqual(pieghe.lasca('p h₂ t ḗ r'.split()), pieghe.lasca('p H t ē r'.split()))
        self.assertEqual(pieghe.lasca('p h₂ t ḗ r'.split()), pieghe.lasca('p h̥₂ t ē r'.split()))
        self.assertNotEqual(pieghe.lasca('p h₂ t ḗ r'.split()), pieghe.lasca('p h₂ t é r'.split()))

    def scrivi(self, radice, piega, nome, seme, giuste, banco, fascio=None):
        d = os.path.join(radice, 'pie', f'piega{piega}', *((nome, f'seme{seme}') if fascio is None else
                                                          ('insiemi', nome.removesuffix('~p'), f'semi{seme}', fascio)))
        os.makedirs(d)
        for p in ('dev', 'test'):
            with open(os.path.join(d, f'previsioni_{p}.tsv'), 'w', encoding='utf-8') as f:
                for c in banco.parole[p][piega]:
                    f.write(f'{c}\t{" ".join(banco.oro[c]) if giuste(c) else "x"}\n')
        with open(os.path.join(d, 'risultati.json'), 'w', encoding='utf-8') as f:
            f.write('{}')

    def test_le_cinque_insieme(self):
        """L'esattezza è sulle parole di tutte le pieghe; un gruppo a cui ne manca una non entra; il confronto conta solo se
        passano tutte e due le prove."""
        banco = pieghe.Banco(DATI)
        parole = [c for v in banco.parole['test'].values() for c in v]
        meta = set(sorted(parole)[::2])
        with tempfile.TemporaryDirectory() as tmp:
            for seme in range(3):
                for k in range(ie.PIEGHE):
                    di_troppo = set(sorted(parole)[seme:seme + 1 + seme])
                    self.scrivi(tmp, k, 'tanto', seme, lambda c: c in meta | di_troppo, banco)
                    self.scrivi(tmp, k, 'poco', seme, lambda c: c in di_troppo, banco)
                    self.scrivi(tmp, k, 'sistema~p', seme, lambda c: True, banco, 'fascio10-p')
            for k in range(3):
                self.scrivi(tmp, k, 'monco', 0, lambda c: True, banco)
            tutti, banco = pieghe.tabella(tmp, DATI)
            self.assertEqual(set(tutti), {('tanto', 1), ('poco', 1), ('sistema~p', 10)})
            self.assertEqual({m['test']['ACC'] for m in tutti[('sistema~p', 10)].values()}, {1.0})
            self.assertAlmostEqual(tutti[('tanto', 1)]['0']['test']['ACC'], len(meta | set(sorted(parole)[:1])) / len(parole))
            r = pieghe.confronto(tutti[('tanto', 1)], tutti[('poco', 1)], banco, giri=500)
            self.assertTrue(r['conta'])
            self.assertEqual(r['prova'], 't appaiato')
            self.assertGreater(r['basso'], 0.3)
            r = pieghe.confronto(tutti[('tanto', 1)], tutti[('tanto', 1)], banco, giri=200)
            self.assertFalse(r['conta'])
            testo = pieghe.riassumi(tmp, DATI, [{'nome': 'prova', 'a': 'sistema~p:10', 'b': 'poco'}])
            self.assertIn('**conta**', testo)
            self.assertIn('| sistema~p | 10 | 3 |', testo)


if __name__ == '__main__':
    unittest.main()
