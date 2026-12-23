"""I pesi da un pod a un altro (scripts/pesi.py): quali servono, la consegna con le impronte, la presa per HTTP."""
import contextlib
import functools
import http.server
import importlib.util
import os
import shutil
import tempfile
import threading
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location('pesi', os.path.join(RADICE, 'scripts', 'pesi.py'))
pesi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pesi)


class Pesi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.lavori = os.path.join(self.tmp, 'lavori.txt')
        with open(self.lavori, 'w', encoding='utf-8') as f:
            f.write('wikihan ufficiale conf/gru_lu.json 7\n'                    # un allenamento non chiede pesi
                    'insiemi wikihan ufficiale conf/gru_lu.json+conf/transformer_kim.json 20-21 1 10\n'
                    'riclassifica wikihan ufficiale conf/gru_lu.json 20-21 1 10 conf/riflessi_jambu.json 0-1\n')
        self.vecchio, self.nuovo, self.consegna = (os.path.join(self.tmp, x) for x in ('vecchio', 'nuovo', 'consegna/pesi'))
        self.attesi = [f'wikihan/ufficiale/{n}/seme{s}/modello.pt' for n, s in
                       (('gru_lu', 20), ('gru_lu', 21), ('riflessi_jambu', 0), ('riflessi_jambu', 1), ('transformer_kim', 20),
                        ('transformer_kim', 21))]

    def scrivi(self, cartella, percorso, contenuto):
        p = os.path.join(cartella, percorso)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(contenuto)

    @contextlib.contextmanager
    def servita(self):
        class Muto(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Muto, directory=os.path.dirname(self.consegna)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        try:
            yield f'http://127.0.0.1:{s.server_address[1]}/pesi'
        finally:
            s.shutdown()
            s.server_close()

    def test_servono(self):
        self.assertEqual(pesi.servono([self.lavori]), self.attesi)
        veri = pesi.servono([os.path.join(RADICE, 'lavori', 'blocco4c.txt')])
        self.assertEqual(len(veri), 80)                                         # 20 T, 20 G, 20 DPD e 20 dei riflessi

    def test_consegna_e_presa(self):
        for i, p in enumerate(self.attesi[:5]):                                 # l'ultimo sul vecchio pod non c'è
            self.scrivi(self.vecchio, p, bytes([i]) * 1000)
        self.scrivi(self.vecchio, 'wikihan/ufficiale/gru_lu/seme99/modello.pt', b'non serve')
        self.scrivi(self.nuovo, self.attesi[0], b'gia qui')
        self.assertEqual(pesi.consegna([self.lavori], self.vecchio, self.consegna), 5)
        self.assertEqual(pesi.consegna([self.lavori], self.vecchio, self.consegna), 5)          # si può rifare
        self.assertFalse(os.path.exists(os.path.join(self.consegna, 'wikihan/ufficiale/gru_lu/seme99')))
        with self.servita() as da:
            self.assertEqual(pesi.prendi([self.lavori], self.nuovo, da), (4, 1, [self.attesi[5]]))
            self.assertEqual(pesi.prendi([self.lavori], self.nuovo, da), (0, 5, [self.attesi[5]]))
        for i, p in enumerate(self.attesi[:5]):
            with open(os.path.join(self.nuovo, p), 'rb') as f:
                self.assertEqual(f.read(), b'gia qui' if i == 0 else bytes([i]) * 1000)
        self.assertEqual([x for _, _, f in os.walk(self.nuovo) for x in f if x != 'modello.pt'], [])

    def test_se_ci_sono_tutti_non_si_chiede_niente(self):
        for p in self.attesi:
            self.scrivi(self.nuovo, p, b'qui')
        self.assertEqual(pesi.prendi([self.lavori], self.nuovo, 'http://127.0.0.1:1/nessuno'), (0, 6, []))

    def test_impronta_sbagliata(self):
        self.scrivi(self.vecchio, self.attesi[1], b'giusto')
        pesi.consegna([self.lavori], self.vecchio, self.consegna)
        os.remove(os.path.join(self.consegna, self.attesi[1]))
        self.scrivi(self.consegna, self.attesi[1], b'un altro')
        with self.servita() as da, self.assertRaises(SystemExit):
            pesi.prendi([self.lavori], self.nuovo, da)
        self.assertFalse(os.path.exists(os.path.join(self.nuovo, self.attesi[1])))

    def test_senza_pesi(self):
        self.assertEqual(pesi.consegna([self.lavori], self.vecchio, self.consegna), 0)
        self.assertFalse(os.path.exists(self.consegna))


if __name__ == '__main__':
    unittest.main()
