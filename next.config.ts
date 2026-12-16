import type { NextConfig } from 'next';

const config: NextConfig = {
  // il driver Postgres resta fuori dal bundle del server
  serverExternalPackages: ['pg'],
  poweredByHeader: false,
  // il modello del contesto per l'analisi di un testo (lib/modello-contesto.ts), letto dal disco: se c'è, va con la funzione
  outputFileTracingIncludes: { '/api/analizza': ['./lib/modelli/contesto-it.json.gz'] },
  async redirects() {
    return [{ source: '/', destination: '/it', permanent: false }];
  },
};

export default config;
