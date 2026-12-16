// Le parole di un testo, per l'analisi (analizza_testo()): sequenze di lettere, con l'apostrofo dell'elisione attaccato
// alla parola che lo precede (l', dell', po'), contate per forma in minuscolo
import { frasi, parola, type Etichettatore } from './contesto';

export const MAX_CARATTERI = 20000;
export const MAX_FORME = 5000;

export function contaForme(testo: string): { forme: string[]; conteggi: number[] } {
  const conta = new Map<string, number>();
  for (const m of testo.slice(0, MAX_CARATTERI).replace(/’/g, "'").matchAll(/\p{L}+'?/gu)) {
    const f = m[0].toLowerCase();
    conta.set(f, (conta.get(f) ?? 0) + 1);
  }
  const voci = [...conta.entries()].sort((a, b) => b[1] - a[1]).slice(0, MAX_FORME);
  return { forme: voci.map(([f]) => f), conteggi: voci.map(([, n]) => n) };
}

// Le forme di un testo diviso in frasi (lib/contesto.ts), per chiedere al database le loro classi (classi_forme())
export function formeDelTesto(testo: string): { frasi: string[][]; forme: string[] } {
  const fr = frasi(testo.slice(0, MAX_CARATTERI));
  const forme = [...new Set(fr.flat().filter(parola).map((f) => f.toLowerCase()))];
  return { frasi: fr, forme };
}

// Le parole contate per forma e parte del discorso nel contesto (sono: AUX; la: DET o PRON): la stessa forma con due
// etichette sono due righe, e il database sceglie per ciascuna le voci compatibili (voci_analisi())
export function contaFormeNelContesto(fr: string[][], et: Etichettatore, classi: Map<string, string[]>):
    { forme: string[]; pos: string[]; conteggi: number[] } {
  const conta = new Map<string, number>();
  for (const frase of fr) {
    const tag = et.etichetta(frase, classi);
    frase.forEach((f, i) => {
      if (!parola(f)) return;
      const k = `${f.toLowerCase()}\t${tag[i]}`;
      conta.set(k, (conta.get(k) ?? 0) + 1);
    });
  }
  const voci = [...conta.entries()].sort((a, b) => b[1] - a[1]).slice(0, MAX_FORME);
  return {
    forme: voci.map(([k]) => k.split('\t')[0]),
    pos: voci.map(([k]) => k.split('\t')[1]),
    conteggi: voci.map(([, n]) => n),
  };
}
