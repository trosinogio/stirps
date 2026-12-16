// Il modello del contesto (lib/modelli/contesto-it.json, scritto da import/apprendi_contesto.py solo se sulla prova tenuta
// da parte ha passato la soglia), letto una volta per istanza del server. Senza modello l'analisi resta senza contesto.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { Etichettatore, type Modello } from './contesto';

let pronto: Etichettatore | null | undefined;

export function etichettatore(): Etichettatore | null {
  if (pronto === undefined) {
    const p = path.join(process.cwd(), 'lib', 'modelli', 'contesto-it.json');
    const m = existsSync(p) ? (JSON.parse(readFileSync(p, 'utf8')) as Modello) : null;
    pronto = m?.misura && m.misura.prova >= m.misura.soglia ? new Etichettatore(m) : null;
  }
  return pronto;
}
