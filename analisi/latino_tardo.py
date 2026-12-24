"""Quanti errori sul latino sono la forma del latino tardo da cui le lingue romanze vengono davvero (*cerculus* per
*circulus*). Vale solo il verso del mutamento: i > e, u > o, ae e oe > e, y > i o e, la h che cade, il neutro in -um passato
a -us. Descrittivo: non entra in nessuna scelta e non sostituisce l'esattezza.
uso: python analisi/latino_tardo.py <risultati>"""
import csv
import glob
import os
import re
import sys

DATI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dati')


def schema(protoforma):
    """La protoforma come espressione regolare che ammette solo gli esiti del latino tardo, uno o più insieme."""
    o = protoforma.replace(' ', '')
    fine = '(?:um|us)' if o.endswith('um') else ''
    x = re.escape(o[:-2] if fine else o)
    x = re.sub('ae|oe', lambda m: f'(?:{m[0]}|e)', x)
    x = re.sub(r'(?<!\?:)(?<![|])i', '[ie]', x)
    return re.compile(x.replace('u', '[uo]').replace('y', '[yie]').replace('h', 'h?') + fine + r'\Z')


def leggi_oro():
    oro = {'dev': {}, 'test': {}}
    with open(os.path.join(DATI, 'latino.tsv'), encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            if r['div_famiglia'] in oro:
                oro[r['div_famiglia']][r['chiave']] = r['protoforma'].replace(' ', '')
    return oro


def previsioni(file):
    with open(file, encoding='utf-8') as f:
        return {k: v.replace(' ', '') for k, v in ((x.rstrip('\n').split('\t') + [''])[:2] for x in f)}


if __name__ == '__main__':
    base = os.path.join(sys.argv[1], 'latino', 'famiglia')
    oro = leggi_oro()
    schemi = {p: {k: schema(o) for k, o in v.items()} for p, v in oro.items()}
    sistemi = [(n, f'{n}/seme*') for n in ('gru_lu', 'lat_gru_lu', 'lat_trans_pi')]
    sistemi += [(n, f'insiemi/{n}/*/fascio10') for n in sorted(os.listdir(os.path.join(base, 'insiemi'))) if '+' in n]
    for nome, dove in sistemi:
        riga = []
        for p in ('dev', 'test'):
            file = glob.glob(os.path.join(base, dove, f'previsioni_{p}.tsv'))
            esatte = tarde = 0
            for f in file:
                q = previsioni(f)
                esatte += sum(q.get(k, '') == o for k, o in oro[p].items())
                tarde += sum(bool(schemi[p][k].match(q.get(k, ''))) for k in oro[p])
            n = len(file) * len(oro[p])
            riga.append(f'{p}: esatte {100 * esatte / n:.1f}%, con le forme tarde {100 * tarde / n:.1f}% '
                        f'({100 * (tarde - esatte) / (n - esatte):.0f}% degli errori)')
        print(f'{len(file):3d}  {"  ".join(riga)}  {nome}')
