"""Il banco «pie» (indoeuropeo.py, dati.leggi_pie) e la prova a rotazione (pieghe.py): le grafie, i blocchi senza parenti tra
addestramento e prova, sui dati veri nel repository, e le misure con le cinque pieghe insieme."""
import collections
import csv
import json
import os
import random
import tempfile
import unittest

from ricostruzione import dati, indoeuropeo as ie, pieghe

try:
    import torch
    from ricostruzione import byt5, neurale
except ImportError:
    neurale = None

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
    def riga(self, chiave, famiglia, tipo, *parenti, forma=None):
        return {'chiave': chiave, 'famiglia': famiglia, 'tipo': tipo, 'parenti': set(parenti) | {chiave},
                'bersaglio': 'gem-pro' if tipo == 'aiuto' else 'ine-pro', 'protoforma': (forma or f'{chiave} x').split(' ')}

    def test_i_parenti_stanno_insieme(self):
        """Una serie d'aiuto della famiglia di una parola di prova, o che ne ha una figlia, sta nel suo blocco; le altre sono
        sempre in addestramento."""
        righe = [self.riga(f'pie{i}', f'f{i}', 'prova', f'la{i}') for i in range(40)]
        righe += [self.riga(f'gem{i}', f'f{i}', 'aiuto', f'got{i}') for i in range(40)]          # la stessa famiglia
        righe += [self.riga(f'itc{i}', f'altra{i}', 'aiuto', f'la{i}') for i in range(40)]       # la stessa figlia
        righe += [self.riga('sla', 'estranea', 'aiuto', 'cu')]
        righe[0]['protoforma'] = 'w i H r ó s'.split()
        righe += [self.riga('variante', 'altra ancora', 'pie', forma='w i h₁ r ó s')]            # la stessa parola, altra notazione
        b = ie.blocchi(righe)
        self.assertEqual(b[121], b[0])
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
            forme = {p: {ie.lasca(s.proto) for s in serie if s.parte == p and s.bersaglio is None} for p in parti}
            self.assertFalse(forme['train'] & (forme['test'] | forme['dev']))          # nessuna copia in un'altra notazione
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


@unittest.skipIf(neurale is None, 'PyTorch non è installato')
class Addestramento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lingue, serie = dati.leggi(DATI, 'pie', 'piega0')
        cls.serie = [s for s in serie if s.parte == 'train']
        simboli = {t for s in cls.serie for f in [s.proto, *s.figlie.values(), *s.intermedie.values()] for t in f}
        simboli |= {f'<bersaglio:{s.bersaglio}>' for s in cls.serie} | {f'<lingua:{l}>' for l in cls.lingue}
        cls.voc = neurale.Vocabolario(simboli)

    def campione(self, conf, riflessi=False):
        return neurale.Campione(self.serie, self.lingue, self.voc, conf, riflessi)

    def test_punto_di_partenza(self):
        """Senza «campione»: le parole indoeuropee con almeno due figlie, intere e uguali a ogni epoca."""
        c, caso = self.campione(None), random.Random(0)
        attesi = [s for s in self.serie if s.bersaglio is None and len(s.figlie) > 1]
        es, _ = c.epoca(caso)
        self.assertEqual([e[0] for e in es], [neurale.ingresso(s, self.lingue, self.voc) for s in attesi])
        self.assertEqual(es, c.epoca(caso)[0])

    def test_tutti_i_dati(self):
        """Con «campione»: le parole nude hanno in ingresso il solo segno dell'indoeuropeo, le serie d'aiuto quello della loro
        protolingua; a ogni epoca cambiano, e nessuna protolingua riempie da sola l'aiuto."""
        c, caso = self.campione({'nude': 0.25, 'intermedie': 0.5, 'togli': 0.3, 'aiuto': 1.0}), random.Random(0)
        es, _ = c.epoca(caso)
        segno = {v: k for k, v in self.voc.indice.items() if k.startswith('<bersaglio')}
        primi = collections.Counter(segno.get(e[0][0][0], 'figlia') for e in es)
        n = len(c.fisse)
        self.assertEqual(primi['<bersaglio:None>'], round(0.25 * n))
        self.assertTrue(all(len(e[0][0]) == 1 for e in es if segno.get(e[0][0][0]) == '<bersaglio:None>'))
        self.assertEqual(primi['figlia'], n)
        aiuti = {k: v for k, v in primi.items() if k not in ('figlia', '<bersaglio:None>')}
        self.assertEqual(set(aiuti), {f'<bersaglio:{b}>' for b in ie.AIUTI})
        self.assertLess(max(aiuti.values()), 0.35 * sum(aiuti.values()))
        self.assertNotEqual(es, c.epoca(caso)[0])

    def test_riflessi(self):
        """Il modello dei riflessi impara solo figlie attestate; le coppie indoeuropee sono scritte come le legge la
        riclassificazione, le altre portano il segno della protolingua."""
        es, gruppi = self.campione({'aiuto': 1.0}, riflessi=True).epoca(random.Random(0))
        self.assertEqual(sorted(j for g in gruppi for j in g), list(range(len(es))))
        intermedie = {self.voc[f'<lingua:{l}>'] for l in ie.INTERMEDIE}
        self.assertFalse({e[0][0][0] for e in es} & intermedie)
        s = next(s for s in self.serie if s.bersaglio is None and 'la' in s.figlie)
        i = self.lingue.index('la') + 1
        self.assertIn(neurale.ingresso_riflesso(s.proto, 'la', i, self.voc), [e[0] for e in es])

    def test_lotti_per_lunghezza(self):
        lunghezze = [random.Random(i).randrange(1, 200) for i in range(1000)]
        indici = list(range(1000))
        lotti = neurale.per_lunghezza(indici, 32, lunghezze, random.Random(0))
        self.assertEqual(sorted(j for l in lotti for j in l), indici)
        posti = sum(max(lunghezze[j] for j in l) * len(l) for l in lotti)
        self.assertLess(posti, 1.3 * sum(lunghezze))

    def test_embedding_composto(self):
        """I segmenti che hanno un segno in comune ne condividono la parte; un modello con questi embedding si salva e si
        ricarica uguale."""
        e = neurale.EmbeddingComposto(self.voc.simboli, 8)
        neurale.xavier(e)
        a, b = self.voc['é'], self.voc['e']
        self.assertEqual((e.composizione[a] - e.composizione[b]).abs().sum().item(), 1.0)       # l'accento
        self.assertEqual(e(torch.tensor([neurale.PAD])).abs().sum().item(), 0.0)
        self.assertEqual(e.composizione[self.voc['<lingua:la>']].sum().item(), 0.0)
        conf = {'modello': {'tipo': 'gru', 'dim_emb': 12, 'dim': 10, 'dropout': 0.0, 'ff': 8, 'composto': True}}
        m = neurale.costruisci_modello(conf, len(self.voc), len(self.lingue), self.voc.simboli).eval()
        neurale.xavier(m)
        src, lin, tgt = neurale.lotto([(neurale.ingresso(s, self.lingue, self.voc), [neurale.INIZIO, 7, neurale.FINE])
                                       for s in self.serie[:5]], 'cpu')
        with tempfile.TemporaryDirectory() as tmp:
            neurale.salva_pesi(os.path.join(tmp, 'm.pt'), m, conf, self.voc, self.lingue, 9)
            n, _ = neurale.carica(os.path.join(tmp, 'm.pt'))
        self.assertTrue(torch.equal(m(src, lin, tgt[:, :-1]), n(src, lin, tgt[:, :-1])))

    def test_testo_di_byt5(self):
        s = dati.Serie('x', 'train', ['w'], {'la': ['v', 'i', 'r'], 'got': ['w', 'a', 'i', 'r']}, intermedie={'gem-pro': ['w']})
        self.assertEqual(byt5.testo(s, self.lingue), 'la: vir | got: wair')
        self.assertEqual(byt5.testo(s, self.lingue, {**s.figlie, **s.intermedie}), 'la: vir | got: wair | gem-pro: w')


class Pieghe(unittest.TestCase):
    def test_lasca(self):
        for f in (ie.lasca, ie.quasi):
            self.assertEqual(f('p h₂ t ḗ r'.split()), f('p H t ē r'.split()))
            self.assertEqual(f('p h₂ t ḗ r'.split()), f('p h̥₂ t ē r'.split()))
            self.assertNotEqual(f('p h₂ t ḗ r'.split()), f('p h₂ t é r'.split()))
        # la misura non confonde palatali e velari (*pérḱus «petto» e *pérkus «quercia»); la costruzione del banco sì
        self.assertNotEqual(ie.quasi('p é r ḱ u s'.split()), ie.quasi('p e r k u s'.split()))
        self.assertEqual(ie.lasca('p é r ḱ u s'.split()), ie.lasca('p e r k u s'.split()))

    def scrivi(self, radice, piega, nome, seme, giuste, banco, fascio=None, conf=None):
        d = os.path.join(radice, 'pie', f'piega{piega}', *((nome, f'seme{seme}') if fascio is None else
                                                          ('insiemi', nome.removesuffix('~p'), f'semi{seme}', fascio)))
        os.makedirs(d)
        for p in ('dev', 'test'):
            with open(os.path.join(d, f'previsioni_{p}.tsv'), 'w', encoding='utf-8') as f:
                for c in banco.parole[p][piega]:
                    f.write(f'{c}\t{" ".join(banco.oro[c]) if giuste(c) else "x"}\n')
        with open(os.path.join(d, 'risultati.json'), 'w', encoding='utf-8') as f:
            json.dump({'banco': 'pie', 'conf': conf or {}, 'misure': {'test': {'n': 10, 'ACC': 0.3, 'TED': 1.5}}}, f)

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
            for k in range(ie.PIEGHE):
                self.scrivi(tmp, k, 'riflessi', 0, lambda c: True, banco, conf={'nome': 'riflessi', 'compito': 'riflessi'})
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
            self.assertIn('ridà esatte il 30,00% delle figlie', testo)
            if neurale is not None:                         # il riassunto degli altri banchi lascia stare questo
                self.assertNotIn('pie', neurale.riassumi(tmp))



class Letture(unittest.TestCase):
    def test_una_riga_per_figlia_di_prova(self):
        with open(os.path.join(DATI, 'letture_pie.tsv'), encoding='utf-8', newline='') as f:
            righe = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
        lette = {(r['chiave'], r['lingua']) for r in righe}
        self.assertEqual(len(lette), len(righe))
        banco = {(r['chiave'], l) for r in ie.leggi_righe(DATI) if r['tipo'] == 'prova' for l in ie.FIGLIE if r[l] != '-'}
        self.assertEqual(lette, banco)
        for r in righe:
            self.assertIn(r['codice'], ('', *'RFADSPTI'))
            self.assertEqual(bool(r['motivo']), r['codice'] not in ('', 'R'))
            if r['fonte'] == 'nota':
                self.assertTrue(r['nota'])


if __name__ == '__main__':
    unittest.main()
