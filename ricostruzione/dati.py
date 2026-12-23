"""La lettura dei banchi di prova in un formato solo: serie con una protoforma e le forme delle figlie, liste di
segmenti, e la parte (train, dev, test) secondo la divisione scelta."""
import csv
import os

# i banchi di prova: file, colonna della divisione per ciascuna divisione, se le forme sono in IPA
BANCHI = {
    'wikihan': {'file': 'wikihan.tsv', 'divisioni': {'ufficiale': 'divisione'}, 'ipa': True},
    'latino': {'file': 'latino.tsv', 'divisioni': {'famiglia': 'div_famiglia', 'casuale': 'div_casuale'}, 'ipa': False},
    'latino_ipa': {'file': 'latino_ipa.tsv', 'divisioni': {'famiglia': 'div_famiglia', 'casuale': 'div_casuale'},
                   'ipa': True},
    'germanico': {'file': 'germanico.tsv', 'divisioni': {'famiglia': 'div_famiglia', 'casuale': 'div_casuale'},
                  'ipa': False},
    'slavo': {'file': 'slavo.tsv', 'divisioni': {'famiglia': 'div_famiglia', 'casuale': 'div_casuale'}, 'ipa': False},
    'indoeuropeo': {'file': 'indoeuropeo.tsv', 'divisioni': {'famiglia': 'div_famiglia', 'casuale': 'div_casuale'},
                    'ipa': False},
}
FISSE = {'chiave', 'famiglia', 'divisione', 'div_famiglia', 'div_casuale', 'protoforma'}


class Serie:
    __slots__ = ('chiave', 'parte', 'proto', 'figlie')

    def __init__(self, chiave, parte, proto, figlie):
        self.chiave, self.parte, self.proto, self.figlie = chiave, parte, proto, figlie


def famiglie(cartella, banco):
    """{chiave: famiglia} di un banco; dove la colonna non c'è (WikiHan) ogni serie fa da sé."""
    with open(os.path.join(cartella, BANCHI[banco]['file']), encoding='utf-8', newline='') as f:
        return {r['chiave']: r.get('famiglia', r['chiave']) for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)}


def leggi(cartella, banco, divisione):
    """Le serie di un banco di prova: (lingue figlie, [Serie]); figlie è {lingua: segmenti} senza le mancanti."""
    conf = BANCHI[banco]
    colonna = conf['divisioni'][divisione]
    with open(os.path.join(cartella, conf['file']), encoding='utf-8', newline='') as f:
        r = csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
        intestazione = next(r)
        lingue = [c for c in intestazione if c not in FISSE]
        idx = {c: i for i, c in enumerate(intestazione)}
        serie = []
        for riga in r:
            figlie = {l: riga[idx[l]].split(' ') for l in lingue if riga[idx[l]] != '-'}
            serie.append(Serie(riga[idx['chiave']], riga[idx[colonna]], riga[idx['protoforma']].split(' '), figlie))
    return lingue, serie
