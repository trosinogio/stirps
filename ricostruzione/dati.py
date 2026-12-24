"""La lettura dei banchi di prova in un formato solo: serie con una protoforma e le forme delle figlie, liste di
segmenti, e la parte (train, dev, test) secondo la divisione scelta.

Il banco «pie» (indoeuropeo.py) ha una prova a rotazione: nella divisione «piega<k>» si prova sul blocco k, si sceglie sul
blocco D e si addestra sul resto; «sviluppo» addestra su tutto tranne D e non ha prova, per le prove preliminari. Le sue
serie dicono anche il tipo («prova», «pie», «aiuto»), la lingua da ricostruire (bersaglio, None per l'indoeuropeo) e le
forme delle protolingue intermedie. La parte «altre» sono le parole indoeuropee del blocco k con un ramo solo: non
decidono niente. La parte «fuori» non si usa: parenti delle parole di prova o di sviluppo."""
import csv
import os

from . import indoeuropeo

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
    'pie': {'file': indoeuropeo.FILE, 'divisioni': {d: d for d in ['sviluppo'] + [f'piega{k}' for k in range(indoeuropeo.PIEGHE)]},
            'ipa': False},
}
FISSE = {'chiave', 'famiglia', 'divisione', 'div_famiglia', 'div_casuale', 'protoforma'}


class Serie:
    __slots__ = ('chiave', 'parte', 'proto', 'figlie', 'tipo', 'bersaglio', 'intermedie')

    def __init__(self, chiave, parte, proto, figlie, tipo=None, bersaglio=None, intermedie=None):
        self.chiave, self.parte, self.proto, self.figlie = chiave, parte, proto, figlie
        self.tipo, self.bersaglio, self.intermedie = tipo, bersaglio, intermedie or {}


def famiglie(cartella, banco):
    """{chiave: famiglia} di un banco; dove la colonna non c'è (WikiHan) ogni serie fa da sé."""
    with open(os.path.join(cartella, BANCHI[banco]['file']), encoding='utf-8', newline='') as f:
        return {r['chiave']: r.get('famiglia', r['chiave']) for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)}


def leggi_pie(cartella, divisione):
    """Il banco «pie» in una divisione: (lingue, prima le attestate e poi le protolingue intermedie, [Serie])."""
    prova = divisione[len('piega'):] if divisione.startswith('piega') else None
    lingue = indoeuropeo.FIGLIE + indoeuropeo.INTERMEDIE
    serie = []
    for r in indoeuropeo.leggi_righe(cartella):
        b, di_prova = r['blocco'], r['tipo'] == 'prova'
        forme = {l: r[l].split(' ') for l in lingue if r[l] != '-'}
        figlie = {l: f for l, f in forme.items() if l in indoeuropeo.RAMO}
        if b == 'D':
            parte = 'dev' if di_prova else 'fuori'
        elif b == prova:
            parte = 'test' if di_prova else 'altre' if r['tipo'] == 'pie' and figlie else 'fuori'
        else:
            parte = 'train'
        serie.append(Serie(r['chiave'], parte, r['protoforma'].split(' '), figlie, r['tipo'],
                           None if r['bersaglio'] == indoeuropeo.PROTO else r['bersaglio'],
                           {l: f for l, f in forme.items() if l not in figlie}))
    return lingue, serie


def leggi(cartella, banco, divisione):
    """Le serie di un banco di prova: (lingue figlie, [Serie]); figlie è {lingua: segmenti} senza le mancanti."""
    if banco == 'pie':
        return leggi_pie(cartella, divisione)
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
