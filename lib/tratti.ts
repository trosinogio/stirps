// Le forme ricostruite in fila e l'origine incerta, per la pagina di una voce (scala «Da dove viene», «In breve» e
// linea del tempo).
//
// Tratti: in molte catene due o più forme ricostruite della stessa protolingua stanno in fila (*h₂weh₁- «soffiare» →
// *h₂wḗh₁ti «soffiare» → *h₂wéh₁n̥ts «soffiante»): sono derivazioni dentro la protolingua, non radici diverse. Un tratto
// è lineare: ogni forma dopo la prima ha un solo figlio nella catena, e ogni forma prima dell'ultima un solo genitore;
// una fila che si ramifica (composti tra forme ricostruite, *-éh₁ti + *-sḱéti) si riunisce solo fino al bivio.
// La funzione di una forma viene dalla sua parte del discorso; senza parte del discorso non si indovina niente.
import type { NodoCatena, Scheda } from './tipi';

export type MappeCatena = { sopra: Map<number, NodoCatena[]>; figli: Map<number, Set<number>> };

/** sopra: per ogni parola, i suoi etimi nella catena; figli: per ogni nodo, le parole che ne vengono nella catena */
export function mappeCatena(cat: NodoCatena[]): MappeCatena {
  const sopra = new Map<number, NodoCatena[]>(), figli = new Map<number, Set<number>>();
  for (const c of cat) {
    if (!sopra.has(c.esito)) sopra.set(c.esito, []);
    if (!sopra.get(c.esito)!.some((x) => x.id === c.id)) sopra.get(c.esito)!.push(c);
    if (!figli.has(c.id)) figli.set(c.id, new Set());
    figli.get(c.id)!.add(c.esito);
  }
  return { sopra, figli };
}

/** Il tratto che comincia da c: c e le forme ricostruite della stessa lingua sopra di lui, finché la fila è lineare */
export function tratto(c: NodoCatena, { sopra, figli }: MappeCatena): NodoCatena[] {
  const fila = [c];
  let cur = c;
  while (cur.ricostruito) {
    const su = sopra.get(cur.id) ?? [];
    if (su.length !== 1) break;
    const p = su[0];
    if (!p.ricostruito || p.lingua !== cur.lingua || (figli.get(p.id)?.size ?? 0) !== 1 || fila.some((x) => x.id === p.id)) break;
    fila.push(p);
    cur = p;
  }
  return fila;
}

/** I nodi che stanno in un tratto di almeno due forme */
export function nodiInTratti(cat: NodoCatena[], mappe = mappeCatena(cat)): Set<number> {
  const dentro = new Set<number>();
  for (const c of cat) {
    if (dentro.has(c.id)) continue;
    const fila = tratto(c, mappe);
    if (fila.length > 1) for (const x of fila) dentro.add(x.id);
  }
  return dentro;
}

export type Funzione = 'radice' | 'verbale' | 'derivato' | 'tema' | 'ricostruita' | 'suff.' | 'avv.' | 'num.' | 'pron.'
  | 'prep.' | 'det.' | 'cong.' | 'inter.' | 'loc.' | 'np';
const ALTRE: Funzione[] = ['suff.', 'avv.', 'num.', 'pron.', 'prep.', 'det.', 'cong.', 'inter.', 'loc.', 'np'];

/** La funzione di una forma ricostruita dalla sua parte del discorso: radice, forma verbale, derivato (tema se il lemma
 *  finisce con un trattino); senza parte del discorso solo «forma ricostruita» */
export function funzione(n: { pos?: string | null; lemma: string }): Funzione {
  const p = n.pos ?? '';
  if (p === 'rad.') return 'radice';
  if (p === 'v.') return 'verbale';
  if (p === 'agg.' || p === 's.' || p.startsWith('s.')) return n.lemma.trim().endsWith('-') ? 'tema' : 'derivato';
  return (ALTRE as string[]).includes(p) ? (p as Funzione) : 'ricostruita';
}

/** La certezza di un passaggio: la più bassa tra quella dell'arco (lungo la catena) e quella della sua ipotesi */
export function certezzaNodo(c: NodoCatena): number {
  return Math.min(c.confidenza_catena ?? 3, c.confidenza_ipotesi ?? 4);
}

/** L'origine è incerta quando la catena accolta ha certezza 1 e ci sono altre strade: ipotesi alternative della voce,
 *  o più capostipiti. Con certezza 2 o più la pagina resta com'è. */
export function origineIncerta(sc: Scheda, cime: number) {
  const minimo = sc.catena.length ? Math.min(...sc.catena.map(certezzaNodo)) : 4;
  const alternative = sc.ipotesi.filter((i) => i.stato === 'alternativa' || i.stato === 'minoritaria');
  // le parole la cui etimologia accolta è dubbia: l'esito dei passaggi con un'ipotesi di certezza 1, o con l'arco di
  // certezza 1 (la certezza lungo la catena scende a 1 proprio lì: l'esito, per la sua strada migliore, sta più in alto)
  const lungo = new Map<number, number>([[sc.lessema.id, 4]]);
  for (const c of sc.catena) lungo.set(c.id, Math.max(lungo.get(c.id) ?? 0, c.confidenza_catena ?? 3));
  const dubbi = new Set(sc.catena.filter((c) => (c.confidenza_ipotesi ?? 4) <= 1
    || ((c.confidenza_catena ?? 3) <= 1 && (lungo.get(c.esito) ?? 0) > 1)).map((c) => c.esito));
  return { minimo, alternative, dubbi, incerta: minimo <= 1 && (alternative.length > 0 || cime > 1) };
}
