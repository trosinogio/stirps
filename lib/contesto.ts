// La parte del discorso di ogni parola nel suo contesto, per l'analisi di un testo: un etichettatore a modello di Markov
// nascosto con trigrammi di etichette UD e un modello dei suffissi (lo schema di TnT), allenato da
// import/apprendi_contesto.py sui treebank Universal Dependencies italiani. Lo stesso calcolo di Etichettatore in quel
// file: stesse etichette, stessi pareggi (vince l'etichetta con l'indice più basso). Il modello sta in
// lib/modelli/contesto-it.json.gz solo se sulle frasi tenute da parte ha passato la soglia sull'omografo giusto; senza,
// l'analisi resta senza contesto.

export type Modello = {
  versione: number;
  etichette: string[];
  stati: string[];
  lam: [number, number, number];
  n: number;
  uni: number[];
  bi: [number, number, number][];
  tri: [number, number, number, number][];
  lessico: Record<string, [number, number][]>;
  suffissi: Record<'m' | 'M', { theta: number; pt: [number, number][]; s: Record<string, [number, number][]> }>;
  licenza?: string;
  attribuzione?: string;
  // la soglia sull'omografo giusto (apprendi_contesto.py, supera_soglia()): il modello si scrive solo se passa
  misura?: { passa: boolean; soglia: { sopra: number; dal_tetto: number }; 'omografo giusto': Record<string, Record<string, number>> };
};

const SUFFISSO = 6;
const PAROLA = /^\p{L}+'?$/u;

// La parola come la conta l'analisi: lettere, con l'apostrofo dell'elisione attaccato (l', dell', po')
export const parola = (f: string) => PAROLA.test(f);

// Le frasi di un testo, divise in parole, numeri e segni come nei treebank (l', della, dirlo restano parole intere)
export function frasi(testo: string): string[][] {
  const out: string[][] = [];
  for (const riga of testo.replace(/’/g, "'").split(/\n+/)) {
    let frase: string[] = [];
    for (const m of riga.matchAll(/\p{L}+'?|\p{N}+(?:[.,]\p{N}+)*|[^\s\p{L}\p{N}]/gu)) {
      frase.push(m[0]);
      if (/^[.!?…]$/.test(m[0])) {
        out.push(frase);
        frase = [];
      }
    }
    if (frase.length) out.push(frase);
  }
  return out;
}

// Le etichette UD compatibili con la parte del discorso di una voce del dizionario (come pos_compatibile() nel database)
export function compatibile(pos: string, et: string): boolean {
  return et.split('+').some((t) => {
    switch (t) {
      case 'NOUN': return pos.startsWith('s.');
      case 'PROPN': return pos === 'np' || pos.startsWith('s.');
      case 'VERB': case 'AUX': return pos === 'v.';
      case 'ADJ': return pos === 'agg.';
      case 'ADV': return pos === 'avv.';
      case 'ADP': return pos === 'prep.';
      case 'CCONJ': case 'SCONJ': return pos === 'cong.';
      case 'PRON': return pos === 'pron.' || pos === 'det.';
      case 'DET': return pos === 'det.' || pos === 'pron.' || pos === 'agg.';
      case 'NUM': return pos === 'num.' || pos === 'agg.';
      case 'INTJ': return pos === 'inter.';
      default: return false;
    }
  });
}

const chiave = (f: string) => (/^\p{N}/u.test(f) ? '<NUM>' : f.replace(/’/g, "'"));
const maiuscola = (f: string) => f.length > 0 && f[0] !== f[0].toLowerCase();

export class Etichettatore {
  private bi = new Map<number, number>();
  private tri = new Map<number, number>();
  private memo = new Map<number, number>();
  private S: number;
  private m: Modello;

  // (senza proprietà nel costruttore: node legge questo file togliendo i tipi, in scripts/collauda-contesto.mjs)
  constructor(m: Modello) {
    this.m = m;
    this.S = m.stati.length;
    for (const [a, b, k] of m.bi) this.bi.set(a * this.S + b, k);
    for (const [a, b, c, k] of m.tri) this.tri.set((a * this.S + b) * this.S + c, k);
  }

  private trans(a: number, b: number, c: number): number {
    const k = (a * this.S + b) * this.S + c;
    const v = this.memo.get(k);
    if (v !== undefined) return v;
    const [l1, l2, l3] = this.m.lam;
    const p1 = this.m.uni[c] / this.m.n;
    const p2 = this.m.uni[b] ? (this.bi.get(b * this.S + c) ?? 0) / this.m.uni[b] : 0;
    const ab = this.bi.get(a * this.S + b) ?? 0;
    const p3 = ab ? (this.tri.get(k) ?? 0) / ab : 0;
    const p = l1 * p1 + l2 * p2 + l3 * p3;
    const r = p > 0 ? Math.log(p) : -1e9;
    this.memo.set(k, r);
    return r;
  }

  // Le etichette possibili di una parola con log P(parola|etichetta), o il modello dei suffissi; per una parola che
  // l'allenamento non ha visto, se il dizionario ha le sue voci, solo le etichette compatibili con le loro classi
  emissioni(forma: string, classi?: Map<string, string[]>): [number, number][] {
    const w = chiave(forma);
    const lx = this.m.lessico;
    const tutta = w.length > 1 && w === w.toUpperCase() && w !== w.toLowerCase();
    const e = lx[w] ?? lx[w.toLowerCase()] ?? (tutta ? lx[w[0] + w.slice(1).toLowerCase()] : undefined);
    if (e) return e.map(([i, p]) => [i + 2, p]);
    const sm = this.m.suffissi[maiuscola(w) ? 'M' : 'm'];
    const wl = w.toLowerCase();
    let cand: [number, number][] | null = null;
    for (let i = Math.min(SUFFISSO, [...wl].length); i > 0; i--) {
      const v = sm.s[[...wl].slice(-i).join('')];
      if (v) { cand = v.map(([t, p]) => [t + 2, p]); break; }
    }
    if (!cand) cand = sm.pt.length ? sm.pt.map(([t]) => [t + 2, 0]) : this.m.etichette.map((_, i) => [i + 2, 0]);
    const pos = classi?.get(wl);
    if (pos?.length) {
      const ammesse = this.m.etichette.flatMap((t, i) => (pos.some((p) => compatibile(p, t)) ? [i] : []));
      if (ammesse.length) {
        const filtrate = cand.filter(([t]) => ammesse.includes(t - 2));
        cand = filtrate.length ? filtrate : ammesse.map((i) => [i + 2, 0]);
      }
    }
    return cand;
  }

  etichetta(forme: string[], classi?: Map<string, string[]>): string[] {
    if (!forme.length) return [];
    const S = this.S;
    // stato (etichetta precedente, etichetta) → punteggio e stato da cui viene; le chiavi in ordine, come in Python
    let prec = new Map<number, number>([[0, 0]]);
    const storia: Map<number, [number, number]>[] = [];
    for (const forma of forme) {
      const em = this.emissioni(forma, classi);
      const nuovo = new Map<number, [number, number]>();
      for (const k of [...prec.keys()].sort((x, y) => x - y)) {
        const a = Math.floor(k / S), b = k % S, sc = prec.get(k)!;
        for (const [c, pe] of em) {
          const v = sc + this.trans(a, b, c) + pe;
          const nk = b * S + c;
          const vecchio = nuovo.get(nk);
          if (!vecchio || v > vecchio[0]) nuovo.set(nk, [v, k]);
        }
      }
      storia.push(nuovo);
      prec = new Map([...nuovo].map(([k, [v]]) => [k, v]));
    }
    let migliore = -Infinity, fine = -1;
    for (const k of [...prec.keys()].sort((x, y) => x - y)) {
      const v = prec.get(k)! + this.trans(Math.floor(k / S), k % S, 1);
      if (fine < 0 || v > migliore) { migliore = v; fine = k; }
    }
    const out: number[] = [];
    let k = fine;
    for (let t = forme.length - 1; t >= 0; t--) {
      out.push(k % S);
      k = storia[t].get(k)![1];
    }
    return out.reverse().map((x) => this.m.stati[x]);
  }
}
