"""Le misure della ricostruzione, come nei lavori di riferimento (Kim et al. 2023; Lu, Wang, Mortensen 2024):

- ACC: la quota di protoforme ricostruite esattamente;
- TED: la distanza di edit media in segmenti (token edit distance), per forma;
- TER: la somma delle distanze diviso la lunghezza totale delle forme d'oro (token error rate);
- NED: la distanza divisa per la lunghezza della forma più lunga, in media;
- FER: il tasso d'errore sui tratti fonologici (PanPhon), solo per le forme in IPA e solo se PanPhon è installato;
- BCFS: il B-cubed F di LingRex sulle corrispondenze, solo se LingRex è installato.

Le forme sono liste di segmenti (segmenti.py, o quelli del banco di prova). Le misure facoltative restano None.
"""


def distanza(a, b):
    """La distanza di Levenshtein tra due liste di segmenti."""
    if len(a) < len(b):
        a, b = b, a
    prima = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        ora = [i]
        for j, y in enumerate(b, 1):
            ora.append(min(prima[j] + 1, ora[j - 1] + 1, prima[j - 1] + (x != y)))
        prima = ora
    return prima[-1]


def misura(coppie, ipa=False):
    """coppie: [(oro, previsione)], liste di segmenti. Un dizionario con le misure."""
    n = len(coppie)
    if not n:
        return {'n': 0}
    d = [distanza(o, p) for o, p in coppie]
    out = {
        'n': n,
        'ACC': sum(o == p for o, p in coppie) / n,
        'TED': sum(d) / n,
        'TER': sum(d) / max(1, sum(len(o) for o, _ in coppie)),
        'NED': sum(x / max(1, len(o), len(p)) for x, (o, p) in zip(d, coppie)) / n,
        'FER': None,
        'BCFS': None,
    }
    if ipa:
        try:
            import panphon.distance
            out['FER'] = panphon.distance.Distance().feature_error_rate([''.join(p) for _, p in coppie],
                                                                       [''.join(o) for o, _ in coppie])
        except ImportError:
            pass
    try:
        from lingrex.reconstruct import eval_by_bcubes
        out['BCFS'] = eval_by_bcubes([[o, p] for o, p in coppie])
    except ImportError:
        pass
    return out


def prepara():
    """LingRex (per la BCFS) usa LingPy, che al primo uso prepara i suoi modelli e li scrive in una cache senza
    protezioni: su una macchina nuova più processi insieme la leggono a metà, e muoiono con «EOFError: Ran out of input»
    (3 dei primi 4 allenamenti del blocco 5). Si chiama una volta, da un processo solo, prima di lanciarne tanti."""
    misura([(['a'], ['a'])])


def formatta(m):
    """Una riga di tabella: ACC in percentuale, le distanze con tre decimali."""
    def f(k, pct=False):
        v = m.get(k)
        if v is None:
            return '–'
        return f'{100 * v:.1f}%'.replace('.', ',') if pct else f'{v:.3f}'.replace('.', ',')
    return (str(m['n']), f('ACC', True), f('TED'), f('TER'), f('NED'), f('FER'), f('BCFS'))
