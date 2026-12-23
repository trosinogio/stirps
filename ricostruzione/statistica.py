"""Il confronto tra due sistemi dalle loro medie, deviazioni standard e numeri di allenamenti: il t di Welch, con il
valore p a due code dalla distribuzione t di Student (la funzione beta incompleta regolarizzata, con la frazione
continua di Lentz), senza dipendere da SciPy. Dei lavori pubblicati si conoscono solo media, deviazione standard e
numero di allenamenti: per questo il confronto parte da lì. Tra due sistemi nostri si confrontano anche le parole
(bootstrap_famiglie): i semi dicono quanto cambia un allenamento, non quanto cambierebbe la misura con altre parole."""
import math
import random


def _frazione_continua(a, b, x, passi=300, eps=1e-14):
    piccolo = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1.0 / (d if abs(d) > piccolo else piccolo)
    h = d
    for m in range(1, passi):
        for num in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                    -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1.0 + num * d
            d = 1.0 / (d if abs(d) > piccolo else piccolo)
            c = 1.0 + num / c
            c = c if abs(c) > piccolo else piccolo
            h *= d * c
        if abs(d * c - 1.0) < eps:
            break
    return h


def beta_incompleta(a, b, x):
    """I_x(a, b), la funzione beta incompleta regolarizzata."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    fattore = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return fattore * _frazione_continua(a, b, x) / a
    return 1.0 - fattore * _frazione_continua(b, a, 1.0 - x) / b


def p_due_code(t, gradi):
    """Il valore p a due code di un t di Student con quei gradi di libertà."""
    return beta_incompleta(gradi / 2.0, 0.5, gradi / (gradi + t * t))


def appaiato(differenze):
    """(media, t, gradi di libertà, p a due code) del t di Student per dati appaiati: le differenze tra due sistemi
    misurati sugli stessi gruppi (lo stesso insieme con e senza la riclassificazione)."""
    n = len(differenze)
    m = sum(differenze) / n
    sd = (sum((d - m) ** 2 for d in differenze) / (n - 1)) ** 0.5 if n > 1 else 0.0
    if sd == 0:
        return m, (0.0 if m == 0 else math.copysign(math.inf, m)), n - 1, (1.0 if m == 0 else 0.0)
    t = m / (sd / math.sqrt(n))
    return m, t, n - 1, p_due_code(t, n - 1)


def bootstrap_famiglie(a, b, famiglia, giri=10000, seme=0):
    """La differenza tra due sistemi sulle stesse parole, e quanto regge con altre parole. a e b: {parola: quota di
    allenamenti che la ricostruiscono esatta}; famiglia: {parola: famiglia}. Si riestraggono le famiglie intere, perché
    le parole di una famiglia vanno insieme (cantus, cantare). (differenza delle medie, estremo basso e alto
    dell'intervallo al 95%, valore p a due code)."""
    gruppi = {}
    for k in sorted(a):
        g = gruppi.setdefault(famiglia[k], [0.0, 0])
        g[0] += a[k] - b[k]
        g[1] += 1
    gruppi = list(gruppi.values())
    caso, medie = random.Random(seme), []
    for _ in range(giri):
        estratti = caso.choices(gruppi, k=len(gruppi))
        medie.append(sum(d for d, _ in estratti) / sum(n for _, n in estratti))
    medie.sort()
    sotto = (sum(m <= 0 for m in medie) + 1) / (giri + 1)
    sopra = (sum(m >= 0 for m in medie) + 1) / (giri + 1)
    return (sum(d for d, _ in gruppi) / sum(n for _, n in gruppi), medie[int(0.025 * giri)], medie[int(0.975 * giri) - 1],
            min(1.0, 2 * min(sotto, sopra)))


def welch(m1, s1, n1, m2, s2, n2):
    """(t, gradi di libertà di Welch-Satterthwaite, p a due code) per la differenza delle medie m1 - m2, con le
    deviazioni standard campionarie s1, s2 su n1, n2 allenamenti."""
    v1, v2 = s1 * s1 / n1, s2 * s2 / n2
    if v1 + v2 == 0:
        return (0.0 if m1 == m2 else math.copysign(math.inf, m1 - m2)), math.inf, (1.0 if m1 == m2 else 0.0)
    t = (m1 - m2) / math.sqrt(v1 + v2)
    gradi = (v1 + v2) ** 2 / (v1 * v1 / (n1 - 1) + v2 * v2 / (n2 - 1))
    return t, gradi, p_due_code(t, gradi)
