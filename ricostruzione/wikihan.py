"""WikiHan (Chang, Cui, Kim, Mortensen 2022: cinese medio dalle varietà sinitiche, dati di Wiktionary, CC0) con la
divisione e la segmentazione dei lavori di riferimento: i file train/dev/test di
github.com/cmu-llab/reranked-reconstruction (data/chinese_wikihan2022), commit fissato in COMMIT.

Quei file sono pickle. Un pickle può eseguire codice quando si carica: Lettore accetta solo i tipi di base (dizionari,
liste, stringhe, numeri) e rifiuta qualunque classe, così il file si legge senza eseguire niente.
"""
import os
import pickle

COMMIT = '9b6e18256eff86a8eccf91a2294f3bad9da55f51'
PROTO = 'Middle Chinese (Baxter and Sagart 2014)'
VARIETA = ['Cantonese', 'Gan', 'Hakka', 'Jin', 'Mandarin', 'Hokkien', 'Wu', 'Xiang']
CONSENTITE = {('builtins', n) for n in ('dict', 'list', 'tuple', 'set', 'frozenset', 'str', 'int', 'float', 'bool')}


class Lettore(pickle.Unpickler):
    def find_class(self, modulo, nome):
        if (modulo, nome) in CONSENTITE:
            return super().find_class(modulo, nome)
        raise pickle.UnpicklingError(f'classe non consentita in un pickle di dati: {modulo}.{nome}')


def converti(cartella_reranked, uscita):
    """dati/wikihan.tsv: chiave, divisione, protoforma e una colonna per varietà, segmenti separati da spazi."""
    righe = []
    for parte in ('train', 'dev', 'test'):
        with open(os.path.join(cartella_reranked, 'data', 'chinese_wikihan2022', f'{parte}.pickle'), 'rb') as f:
            _, dati = Lettore(f).load()
        for chiave in sorted(dati):
            v = dati[chiave]
            proto = v['protoform'][PROTO]
            righe.append([chiave, parte, ' '.join(proto)]
                         + [' '.join(v['daughters'][l]) if l in v['daughters'] else '-' for l in VARIETA])
    os.makedirs(uscita, exist_ok=True)
    with open(os.path.join(uscita, 'wikihan.tsv'), 'w', encoding='utf-8') as f:
        f.write('\t'.join(['chiave', 'divisione', 'protoforma'] + VARIETA) + '\n')
        for r in righe:
            f.write('\t'.join(r) + '\n')
    return len(righe)
