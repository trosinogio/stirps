// Il modello del contesto (lib/modelli/contesto-it.json.gz, scritto da import/apprendi_contesto.py solo se sulle frasi
// tenute da parte supera la soglia sull'omografo giusto), letto una volta per istanza del server. Senza modello, o con un
// modello che non dice di averla superata, l'analisi resta senza contesto.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { gunzipSync } from 'node:zlib';
import { Etichettatore, type Modello } from './contesto';

let pronto: Etichettatore | null | undefined;

export function etichettatore(): Etichettatore | null {
  if (pronto === undefined) {
    const p = path.join(process.cwd(), 'lib', 'modelli', 'contesto-it.json.gz');
    const m = existsSync(p) ? (JSON.parse(gunzipSync(readFileSync(p)).toString('utf8')) as Modello) : null;
    pronto = m?.misura?.passa === true ? new Etichettatore(m) : null;
  }
  return pronto;
}
