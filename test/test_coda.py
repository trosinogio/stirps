"""La coda della GPU: i lavori dal file, il cancello sul banco di riferimento, i processi insieme, i lavori già fatti
saltati, un fallimento ritentato una volta. Al posto degli allenamenti, un comando finto che scrive risultati.json."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

from ricostruzione import coda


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
            f.write('# commento\n\nwikihan ufficiale conf/a.json 0-1   # due semi\nlatino famiglia conf/b.json 3\n')
        self.assertEqual(coda.leggi_lavori(p), [coda.Lavoro('wikihan', 'ufficiale', 'conf/a.json', 0),
                                                coda.Lavoro('wikihan', 'ufficiale', 'conf/a.json', 1),
                                                coda.Lavoro('latino', 'famiglia', 'conf/b.json', 3)])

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


if __name__ == '__main__':
    unittest.main()
