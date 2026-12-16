"""I segmenti di una forma: le unità su cui si misurano le distanze e su cui lavorano i modelli.

Un segmento è un carattere di base con i segni che lo modificano: i diacritici (é, r̥, ḱ), le lettere modificatrici
(kʷ, tʰ, aː), i pedici dei laringali (h₁, h₂, h₃) e, con la legatura, il carattere che segue (t͡ɕ). Una sequenza di
lettere di tono (˥˧) è un segmento solo. Le forme si confrontano in NFC.

L'IPA di Wiktionary porta l'accento e le sillabe ([ˈɡraː.tiːs]): pulisci_ipa() toglie parentesi, accenti e confini
di sillaba prima di dividere, come fanno i banchi di prova della ricostruzione.
"""
import re
import unicodedata

TONI = set('˥˦˧˨˩')
LEGATURE = {'\u0361', '\u035c'}          # t͡ɕ, k͜p
PEDICI = set('₀₁₂₃₄₅₆₇₈₉')
SEGNI_IPA = re.compile(r'[ˈˌ.‿|‖]')        # accento, confine di sillaba, legamento, pause


def _attaccato(c):
    """Il carattere va con il segmento precedente: un diacritico, una lettera modificatrice (non un tono), un pedice."""
    if c in PEDICI:
        return True
    cat = unicodedata.category(c)
    return cat in ('Mn', 'Me') or (cat == 'Lm' and c not in TONI)


def segmenta(forma):
    """La lista dei segmenti di una forma, ciascuno in NFC."""
    segmenti = []
    lega = False
    for c in unicodedata.normalize('NFD', forma.strip()):
        if c.isspace():
            lega = False
            continue
        if segmenti and (lega or _attaccato(c) or (c in TONI and segmenti[-1][-1] in TONI)):
            segmenti[-1] += c
        else:
            segmenti.append(c)
        lega = c in LEGATURE
    return [unicodedata.normalize('NFC', s) for s in segmenti]


def pulisci_ipa(trascrizione):
    """[ˈɡraː.tiːs] → ɡraːtiːs: senza parentesi, accenti e confini di sillaba."""
    t = trascrizione.strip().strip('/[]')
    return SEGNI_IPA.sub('', t)
