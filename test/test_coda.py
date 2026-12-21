"""La coda della GPU: i lavori dal file, il cancello sul banco di riferimento, i processi insieme, i lavori già fatti
saltati, un fallimento ritentato una volta. Al posto degli allenamenti, un comando finto che scrive risultati.json."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from ricostruzione import coda, statistica


def scrivi_risultato(cartella, acc):
    os.makedirs(cartella, exist_ok=True)
    with open(os.path.join(cartella, 'risultati.json'), 'w', encoding='utf-8') as f:
        json.dump({'misure': {'test': {'ACC': acc, 'TED': 1.0}}}, f)


class Coda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.risultati = os.path.join(self.tmp, 'risultati')
        self.conf = os.path.join(self.tmp, 'finto.json')
        with open(self.conf, 'w', encoding='utf-8') as f:
            json.dump({'nome': 'finto', 'allenamento': {'epoche': 10},
                       'riferimento': {'banco': 'wikihan', 'divisione': 'ufficiale', 'ACC': 0.5488, 'dev_std': 0.0107}}, f)

    def test_semi_e_lavori(self):
        self.assertEqual(coda.semi('0-2,5'), [0, 1, 2, 5])
        p = os.path.join(self.tmp, 'lavori.txt')
        with open(p, 'w', encoding='utf-8') as f:
            f.write('# commento\n\nwikihan ufficiale conf/a.json 0-1   # due semi\nlatino famiglia conf/b.json 3\n'
                    'insiemi wikihan ufficiale conf/a.json+conf/b.json 20-23 2 1,5\n')
        self.assertEqual(coda.leggi_lavori(p), [
            coda.Lavoro('wikihan', 'ufficiale', 'conf/a.json', 0), coda.Lavoro('wikihan', 'ufficiale', 'conf/a.json', 1),
            coda.Lavoro('latino', 'famiglia', 'conf/b.json', 3),
            coda.Gruppo('wikihan', 'ufficiale', ('conf/a.json', 'conf/b.json'), (20, 21), (1, 5)),
            coda.Gruppo('wikihan', 'ufficiale', ('conf/a.json', 'conf/b.json'), (22, 23), (1, 5))])
        with open(p, 'w', encoding='utf-8') as f:
            f.write('insiemi wikihan ufficiale conf/a.json 20-24 2 1\n')                 # 5 semi in gruppi da 2
        self.assertRaises(ValueError, coda.leggi_lavori, p)
        g = coda.Gruppo('wikihan', 'ufficiale', ('conf/a.json', 'conf/b.json'), (20, 21), (1, 5))
        self.assertEqual(coda.cartella('R', g, coda.nome_gruppo(['a', 'b'], 2)),
                         os.path.join('R', 'wikihan', 'ufficiale', 'insiemi', 'a_x2+b_x2', 'semi20-21'))
        self.assertEqual(coda.membri(g)[1:3], [coda.Lavoro('wikihan', 'ufficiale', 'conf/a.json', 21),
                                               coda.Lavoro('wikihan', 'ufficiale', 'conf/b.json', 20)])

    def test_copia_senza_pesi(self):
        a = os.path.join(self.tmp, 'a')
        for d in ('x/seme0', 'x/insiemi/y/semi0/fascio1'):
            scrivi_risultato(os.path.join(a, d), 0.5)
        for f in ('x/seme0/modello.pt', 'x/seme0/modello.pt.tmp'):
            open(os.path.join(a, f), 'w').close()
        coda.copia_risultati(a, os.path.join(self.tmp, 'b'))
        self.assertEqual(sorted(os.listdir(os.path.join(self.tmp, 'b', 'x', 'seme0'))), ['risultati.json'])
        self.assertEqual(coda.conta_allenamenti(os.path.join(self.tmp, 'b')), 1)

    def test_cancello(self):
        conf = coda.leggi_conf(self.conf)
        altro = coda.Lavoro('latino', 'famiglia', self.conf, 0)
        self.assertTrue(coda.cancello(conf, coda.Lavoro('wikihan', 'ufficiale', self.conf, 0), self.risultati)[0])
        for s in range(9):
            scrivi_risultato(os.path.join(self.risultati, 'wikihan', 'ufficiale', 'finto', f'seme{s}'), 0.55)
        self.assertIsNone(coda.cancello(conf, altro, self.risultati)[0])            # 9 semi: non basta
        scrivi_risultato(os.path.join(self.risultati, 'wikihan', 'ufficiale', 'finto', 'seme9'), 0.55)
        self.assertTrue(coda.cancello(conf, altro, self.risultati)[0])              # 55% contro la soglia 53,81%
        for s in range(10):
            scrivi_risultato(os.path.join(self.risultati, 'wikihan', 'ufficiale', 'finto', f'seme{s}'), 0.53)
        self.assertFalse(coda.cancello(conf, altro, self.risultati)[0])
        self.assertTrue(coda.cancello({'nome': 'x'}, altro, self.risultati)[0])     # senza riferimento

    def test_processori(self):
        self.assertGreaterEqual(coda.processori(), 1)

    def test_consegna(self):
        """L'archivio da ritirare: i risultati senza i pesi, e si estrae com'era."""
        a = os.path.join(self.tmp, 'pod', 'risultati')
        scrivi_risultato(os.path.join(a, 'wikihan', 'x', 'seme0'), 0.5)
        open(os.path.join(a, 'wikihan', 'x', 'seme0', 'modello.pt'), 'w').close()
        archivio = coda.prepara_consegna(a, os.path.join(self.tmp, 'consegna'))
        estratti = coda.scarica_consegna('file://' + archivio, os.path.join(self.tmp, 'qui'))
        self.assertEqual(sorted(os.listdir(os.path.join(estratti, 'wikihan', 'x', 'seme0'))), ['risultati.json'])
        self.assertEqual(coda.conta_allenamenti(estratti), 1)

    def test_senza_credenziali(self):
        self.assertEqual(coda.senza_credenziali('fatal: https://utente:ghp_segreto@github.com/a/b.git'),
                         'fatal: https://***@github.com/a/b.git')

    def test_esegui(self):
        segno = os.path.join(self.tmp, 'gia_fallito')

        def finto(lavoro, risultati, dati, dispositivo, fili, epoche=None):
            uscita, s = coda.cartella(risultati, lavoro, 'finto'), segno + str(lavoro.seme)
            fallisce = lavoro.seme == 1 or lavoro.seme == 2
            codice = (f'import json, os, sys\n'
                      f'if {fallisce} and ({lavoro.seme} == 2 or not os.path.exists({s!r})):\n'
                      f'    open({s!r}, "w").close(); sys.exit(3)\n'
                      f'os.makedirs({uscita!r}, exist_ok=True)\n'
                      f'json.dump({{"misure": {{"test": {{"ACC": 0.5, "TED": 1.0}}}}}}, open({uscita!r} + "/risultati.json", "w"))\n')
            return [sys.executable, '-c', codice]

        lavori = [coda.Lavoro('wikihan', 'ufficiale', self.conf, s) for s in range(4)]
        with mock.patch.object(coda, 'comando', finto):
            conti = coda.esegui(lavori, 2, self.risultati, self.tmp, registro=lambda x: None, attesa=0.05)
            self.assertEqual((conti['fatti'], conti['falliti']), (3, 1))           # il seme 1 al secondo tentativo
            self.assertTrue(os.path.exists(segno + '1'))
            conti = coda.esegui(lavori, 2, self.risultati, self.tmp, registro=lambda x: None, attesa=0.05)
            self.assertEqual((conti['già fatti'], conti['falliti']), (3, 1))
            altri = [coda.Lavoro('latino', 'famiglia', self.conf, 0)]              # il cancello: 3 semi su 10
            conti = coda.esegui(altri, 2, self.risultati, self.tmp, registro=lambda x: None, attesa=0.05)
            self.assertEqual(conti['fermati dal cancello'], 1)

    def test_insiemi(self):
        """Un insieme parte solo quando ci sono i pesi dei suoi membri; un allenamento senza pesi si rifà solo se
        serve a un insieme ancora da fare; un insieme senza i membri, e senza chi li allena, fallisce."""
        diario = os.path.join(self.tmp, 'diario')

        def finto(lavoro, risultati, dati, dispositivo, fili, epoche=None):
            if isinstance(lavoro, coda.Gruppo):
                uscita = coda.cartella(risultati, lavoro, coda.nome_gruppo(['finto'], len(lavoro.semi)))
                pesi = [coda.pesi(risultati, m, 'finto') for m in coda.membri(lavoro)]
                codice = (f'import json, os, sys\n'
                          f'open({diario!r}, "a").write("insieme\\n")\n'
                          f'if not all(os.path.exists(p) for p in {pesi!r}): sys.exit(5)\n'
                          f'for k in {list(lavoro.fasci)!r}:\n'
                          f'    os.makedirs({uscita!r} + f"/fascio{{k}}", exist_ok=True)\n'
                          f'    json.dump({{"misure": {{"test": {{"ACC": 0.6, "TED": 0.9}}}}}}, '
                          f'open({uscita!r} + f"/fascio{{k}}/risultati.json", "w"))\n')
            else:
                uscita = coda.cartella(risultati, lavoro, 'finto')
                codice = (f'import json, os, time\n'
                          f'open({diario!r}, "a").write("allenamento\\n")\n'
                          f'time.sleep(0.3)\n'
                          f'os.makedirs({uscita!r}, exist_ok=True)\n'
                          f'open({uscita!r} + "/modello.pt", "w").close()\n'
                          f'json.dump({{"misure": {{"test": {{"ACC": 0.5, "TED": 1.0}}}}}}, open({uscita!r} + "/risultati.json", "w"))\n')
            return [sys.executable, '-c', codice]

        def diario_e_azzera():
            if not os.path.exists(diario):
                return []
            with open(diario, encoding='utf-8') as f:
                righe = f.read().split()
            os.remove(diario)
            return righe

        g = coda.Gruppo('wikihan', 'ufficiale', (self.conf,), (0, 1), (1, 5))
        lavori = [coda.Lavoro('wikihan', 'ufficiale', self.conf, 0), coda.Lavoro('wikihan', 'ufficiale', self.conf, 1), g]
        corri = lambda: coda.esegui(lavori, 3, self.risultati, self.tmp, registro=lambda x: None, attesa=0.05)
        with mock.patch.object(coda, 'comando', finto):
            conti = corri()                     # tre posti: l'insieme aspetta comunque i due allenamenti
            self.assertEqual((conti['fatti'], conti['falliti']), (3, 0))
            self.assertEqual(diario_e_azzera(), ['allenamento', 'allenamento', 'insieme'])
            for s in (0, 1):                    # un pod nuovo: i risultati ripresi dal ramo, i pesi no
                os.remove(coda.pesi(self.risultati, lavori[s], 'finto'))
            self.assertEqual(corri()['già fatti'], 3)                               # l'insieme è fatto: niente da rifare
            shutil.rmtree(coda.cartella(self.risultati, g, 'finto_x2'))
            conti = corri()                     # l'insieme è da rifare: servono di nuovo i pesi
            self.assertEqual((conti['fatti'], conti['falliti']), (3, 0))
            self.assertEqual(sorted(diario_e_azzera()), ['allenamento', 'allenamento', 'insieme'])
            orfano = coda.Gruppo('wikihan', 'ufficiale', (self.conf,), (7,), (1,))
            conti = coda.esegui([orfano], 2, self.risultati, self.tmp, registro=lambda x: None, attesa=0.05)
            self.assertEqual(conti['falliti'], 1)
            self.assertEqual(diario_e_azzera(), [])


class Statistica(unittest.TestCase):
    def test_t_di_student(self):
        for t, gradi in ((2.228139, 10), (12.706205, 1), (1.959964, 1e6)):    # i quantili al 97,5% delle tavole
            self.assertAlmostEqual(statistica.p_due_code(t, gradi), 0.05, places=4)
            self.assertAlmostEqual(statistica.p_due_code(-t, gradi), 0.05, places=4)
        self.assertAlmostEqual(statistica.p_due_code(0.0, 7), 1.0)

    def test_welch(self):
        t, gradi, p = statistica.welch(54.53, 1.2665, 20, 54.88, 1.07, 20)     # il GRU del blocco 1 e Lu et al.
        self.assertAlmostEqual(t, -0.944, places=2)
        self.assertTrue(36 < gradi < 38)
        self.assertAlmostEqual(p, 0.35, places=2)
        self.assertEqual(statistica.welch(1.0, 0.0, 5, 1.0, 0.0, 5)[2], 1.0)


if __name__ == '__main__':
    unittest.main()
