"""Le serie di parole affini dal pacchetto dati di Stirps (cartella dati/ di un commit di trosinogio/stirps).

Per ogni protoforma del compito (il latino per le lingue romanze, il protogermanico, il protoslavo, il
protoindoeuropeo) si scende lungo i soli passaggi ereditari che Wiktionary dichiara (relazioni di tipo «eredita», al
primo posto della catena, in un'ipotesi accolta con etichetta «Wiktionary»: non i legami che Stirps ricava da sé, come
i discendenti dichiarati o l'analisi della forma), anche attraverso le fasi intermedie (latino volgare, francese
antico, protoitalico), e si tiene per ogni lingua figlia il primo riflesso attestato. A pari profondità vince il lemma
che viene prima in ordine alfabetico, e la scheda conta questi casi. Una serie entra se ha riflessi in almeno MINIMO
lingue figlie.

Le forme: il lemma, o la traslitterazione di Stirps per le scritture non latine (greco, sanscrito, gotico, slavo
ecclesiastico, cuneiforme…); per il latino anche la versione in IPA (pronunce di Wiktionary, pulite), dove ci sono.
Restano fuori i nomi propri, le locuzioni, gli affissi e le radici (un lemma che comincia o finisce con il trattino).

La divisione è fissa e riproducibile: un'impronta SHA-256 decide la parte (80% addestramento, 10% sviluppo, 10%
prova). «casuale» divide le serie una per una, come i banchi di prova pubblicati; «famiglia» divide per famiglia di
parole (la cima della catena di etimi della protoforma: cantare e cantus stanno insieme), così il modello non vede in
addestramento i parenti stretti delle parole di prova.
"""
import gzip
import hashlib
import json
import os
import subprocess
from collections import Counter, defaultdict, deque

from .segmenti import pulisci_ipa, segmenta

# i compiti: la protolingua, se è attestata, le lingue figlie (l'ordine delle colonne), la profondità massima
COMPITI = {
    'latino': {'proto': 'la', 'attestata': True, 'figlie': ['ro', 'fr', 'it', 'es', 'pt'], 'profondita': 5, 'ipa': True},
    'germanico': {'proto': 'gem-pro', 'attestata': False, 'figlie': ['got', 'non', 'ang', 'goh', 'osx'],
                  'profondita': 5, 'ipa': False},
    'slavo': {'proto': 'sla-pro', 'attestata': False, 'figlie': ['cu', 'ru', 'uk', 'pl', 'cs', 'sh', 'bg', 'sl'],
              'profondita': 5, 'ipa': False},
    'indoeuropeo': {'proto': 'ine-pro', 'attestata': False,
                    'figlie': ['la', 'grc', 'sa', 'got', 'cu', 'sga', 'lt', 'hit', 'xcl', 'txb', 'ae', 'ang', 'non', 'goh'],
                    'profondita': 7, 'ipa': False},
}
MINIMO = 2
PARTI = ((80, 'train'), (90, 'dev'), (100, 'test'))
FILE = ('lessemi.tsv.gz', 'ipotesi.tsv.gz', 'relazioni.tsv.gz', 'pronunce.tsv.gz')


def righe(percorso):
    with gzip.open(percorso, 'rt', encoding='utf-8') as f:
        for r in f:
            yield r.rstrip('\n').split('\t')


def impronta(percorso):
    h = hashlib.sha256()
    with open(percorso, 'rb') as f:
        for blocco in iter(lambda: f.read(1 << 20), b''):
            h.update(blocco)
    return h.hexdigest()


def parte(testo):
    """La parte di una serie (o di una famiglia), dall'impronta del testo: sempre la stessa."""
    h = int(hashlib.sha256(testo.encode('utf-8')).hexdigest()[:8], 16) % 100
    return next(nome for soglia, nome in PARTI if h < soglia)


class Pacchetto:
    """Le voci, i passaggi ereditari dichiarati e le catene del pacchetto dati di Stirps."""

    def __init__(self, cartella, lingue_ipa=()):
        self.cartella = cartella
        self.voci = {}                     # chiave → (lingua, lemma, ricostruita, traslitterazione)
        for c in righe(os.path.join(cartella, 'lessemi.tsv.gz')):
            if len(c) >= 6:
                self.voci[c[0]] = (c[1], c[2], c[4] == 't', None if c[5] in ('\\N', '') else c[5])
        accolte = {}                       # ipotesi accolta → etichetta
        for c in righe(os.path.join(cartella, 'ipotesi.tsv.gz')):
            if len(c) >= 4 and c[3] == 'accolta':
                accolte[c[0]] = c[2]
        self.figli = defaultdict(list)     # etimo → esiti ereditari dichiarati da Wiktionary
        self.genitore = {}                 # esito → primo etimo della sua ipotesi accolta (per le famiglie)
        for c in righe(os.path.join(cartella, 'relazioni.tsv.gz')):
            if len(c) < 6 or c[5] != '1' or c[1] not in accolte:
                continue
            esito, etimo, tipo = c[2], c[3], c[4]
            self.genitore.setdefault(esito, etimo)
            if tipo == 'eredita' and accolte[c[1]] == 'Wiktionary':
                self.figli[etimo].append(esito)
        for k in self.figli:
            self.figli[k].sort()
        self.ipa = {}                      # chiave → prima trascrizione IPA, per le lingue richieste
        lingue_ipa = set(lingue_ipa)
        if lingue_ipa:
            for c in righe(os.path.join(cartella, 'pronunce.tsv.gz')):
                if len(c) < 2 or c[0].split(':')[1] not in lingue_ipa:
                    continue
                try:
                    i = json.loads(c[1]).get('i') or []
                except ValueError:
                    continue
                if i and i[0] and i[0][0]:
                    self.ipa[c[0]] = pulisci_ipa(i[0][0])

    def capo(self, chiave):
        """La cima della catena di etimi di una voce: la sua famiglia."""
        visti = set()
        k = chiave
        while k in self.genitore and k not in visti and len(visti) < 60:
            visti.add(k)
            k = self.genitore[k]
        return k

    def riflessi(self, sorgente, figlie, profondita):
        """Per ogni lingua figlia, il riflesso attestato più vicino (profondità, lemma, chiave) e i pareggi."""
        trovati, pari = {}, Counter()
        coda, visti = deque([(sorgente, 0)]), {sorgente}
        while coda:
            k, p = coda.popleft()
            if p >= profondita:
                continue
            for f in self.figli.get(k, ()):
                if f in visti or f not in self.voci:
                    continue
                visti.add(f)
                lingua, lemma, ricostruita, _ = self.voci[f]
                if lingua in figlie and not ricostruita:
                    cand = (p + 1, lemma, f)
                    prima = trovati.get(lingua)
                    if prima and prima[0] == cand[0] and prima[1] != cand[1]:
                        pari[lingua] += 1
                    if prima is None or cand < prima:
                        trovati[lingua] = cand
                    continue           # sotto un riflesso non si scende
                coda.append((f, p + 1))
        return trovati, pari

    def testo(self, chiave):
        """Il lemma, o la sua traslitterazione per le scritture non latine."""
        _, lemma, _, translit = self.voci[chiave]
        return translit or lemma


def valida(lemma):
    """Un lemma che entra in una serie: niente nomi propri, locuzioni, affissi, radici."""
    return (lemma and ' ' not in lemma and not lemma.startswith('-') and not lemma.endswith('-')
            and not lemma[:1].isupper() and '/' not in lemma)


def costruisci(pacchetto, nome, conf):
    """Le righe del compito (ortografia o traslitterazione) e, se il compito lo prevede, quelle in IPA."""
    figlie = conf['figlie']
    righe_orto, righe_ipa, pari_tot = [], [], Counter()
    for chiave in sorted(pacchetto.voci):
        lingua, lemma, ricostruita, _ = pacchetto.voci[chiave]
        if lingua != conf['proto'] or ricostruita == conf['attestata'] or not valida(lemma):
            continue
        trovati, pari = pacchetto.riflessi(chiave, set(figlie), conf['profondita'])
        trovati = {l: v for l, v in trovati.items() if valida(v[1])}
        if len(trovati) < MINIMO:
            continue
        pari_tot.update(pari)
        famiglia = pacchetto.capo(chiave)
        base = [chiave, famiglia, parte(f'{nome}|{famiglia}'), parte(f'{nome}|{chiave}')]
        righe_orto.append(base + [' '.join(segmenta(pacchetto.testo(chiave)))]
                          + [' '.join(segmenta(pacchetto.testo(trovati[l][2]))) if l in trovati else '-' for l in figlie])
        if conf['ipa'] and chiave in pacchetto.ipa:
            ipa = {l: pacchetto.ipa[trovati[l][2]] for l in figlie if l in trovati and trovati[l][2] in pacchetto.ipa}
            if len(ipa) >= MINIMO:
                righe_ipa.append(base + [' '.join(segmenta(pacchetto.ipa[chiave]))]
                                 + [' '.join(segmenta(ipa[l])) if l in ipa else '-' for l in figlie])
    return righe_orto, righe_ipa, pari_tot


def scrivi(percorso, figlie, righe_):
    with open(percorso, 'w', encoding='utf-8') as f:
        f.write('\t'.join(['chiave', 'famiglia', 'div_famiglia', 'div_casuale', 'protoforma'] + figlie) + '\n')
        for r in righe_:
            f.write('\t'.join(r) + '\n')


def conta(righe_):
    c = Counter()
    for r in righe_:
        c[('famiglia', r[2])] += 1
        c[('casuale', r[3])] += 1
    return {d: {p: c[(d, p)] for _, p in PARTI} for d in ('famiglia', 'casuale')}


def costruisci_tutto(cartella_stirps, uscita, compiti):
    """Le serie dei compiti scelti in uscita/, con il manifesto: impronte del pacchetto, commit, conteggi."""
    cartella = os.path.join(cartella_stirps, 'dati')
    lingue_ipa = {l for n in compiti if COMPITI[n]['ipa'] for l in [COMPITI[n]['proto']] + COMPITI[n]['figlie']}
    pacchetto = Pacchetto(cartella, lingue_ipa)
    try:
        commit = subprocess.run(['git', '-C', cartella_stirps, 'rev-parse', 'HEAD'], capture_output=True, text=True,
                                check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        commit = None
    manifesto = {'stirps_commit': commit, 'impronte': {f: impronta(os.path.join(cartella, f)) for f in FILE},
                 'minimo_figlie': MINIMO, 'compiti': {}}
    os.makedirs(uscita, exist_ok=True)
    for nome in compiti:
        conf = COMPITI[nome]
        orto, ipa, pari = costruisci(pacchetto, nome, conf)
        scrivi(os.path.join(uscita, f'{nome}.tsv'), conf['figlie'], orto)
        manifesto['compiti'][nome] = {**conf, 'serie': len(orto), 'parti': conta(orto),
                                      'famiglie': len({r[1] for r in orto}),
                                      'figlie_per_lingua': {l: sum(r[5 + i] != '-' for r in orto)
                                                            for i, l in enumerate(conf['figlie'])},
                                      'pareggi': dict(sorted(pari.items()))}
        if conf['ipa']:
            scrivi(os.path.join(uscita, f'{nome}_ipa.tsv'), conf['figlie'], ipa)
            manifesto['compiti'][nome]['serie_ipa'] = len(ipa)
            manifesto['compiti'][nome]['parti_ipa'] = conta(ipa)
    with open(os.path.join(uscita, 'manifesto.json'), 'w', encoding='utf-8') as f:
        json.dump(manifesto, f, ensure_ascii=False, indent=1, sort_keys=True)
    return manifesto
