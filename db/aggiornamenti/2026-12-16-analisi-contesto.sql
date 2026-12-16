-- 16 dicembre 2026: l'analisi di un testo nel contesto. voci_analisi() sceglie le voci di ogni forma: una voce senza
-- etimologia accolta non conta quando un altro omografo della forma ce l'ha (da² e e³ «grafia errata», la lettera a), e
-- se la parola arriva con la sua parte del discorso (etichette UD di lib/contesto.ts) contano le voci compatibili
-- (pos_compatibile()); classi_forme() dà all'etichettatore le parti del discorso delle voci di una forma; analizza_testo()
-- prende le etichette (p_pos). Stesso testo di db/02_logica.sql: se cambia lì, si rigenera da lì. Ripetibile senza danni.

drop function if exists analizza_testo(text, text[], int[], text, boolean);

-- La parte del discorso di una voce (lessema.pos) e un'etichetta UD (NOUN, ADP+DET per una parola composta, della) sono
-- compatibili? Ausiliare e verbo, articolo e pronome, nome comune e proprio sono la stessa scelta (le voci di Wiktionary
-- mettono l'articolo la tra i pronomi, e il dizionario non separa l'ausiliare dal verbo)
create or replace function pos_compatibile(p_pos text, p_upos text) returns boolean
language sql immutable parallel safe as $$
  select p_pos is not null and p_upos is not null and exists (
    select 1 from unnest(string_to_array(p_upos, '+')) as u(t)
     where case u.t
             when 'NOUN' then p_pos like 's.%'
             when 'PROPN' then p_pos = 'np' or p_pos like 's.%'
             when 'VERB' then p_pos = 'v.'
             when 'AUX' then p_pos = 'v.'
             when 'ADJ' then p_pos = 'agg.'
             when 'ADV' then p_pos = 'avv.'
             when 'ADP' then p_pos = 'prep.'
             when 'CCONJ' then p_pos = 'cong.'
             when 'SCONJ' then p_pos = 'cong.'
             when 'PRON' then p_pos in ('pron.', 'det.')
             when 'DET' then p_pos in ('det.', 'pron.', 'agg.')
             when 'NUM' then p_pos in ('num.', 'agg.')
             when 'INTJ' then p_pos = 'inter.'
             else false end)
$$;
comment on function pos_compatibile(text, text) is
  'La parte del discorso di una voce e un''etichetta UD (anche composta, ADP+DET) sono compatibili? Per voci_analisi().';

-- Le voci di ogni forma di un testo, con la parte del peso della forma che va a ciascuna (quota). Le voci sono quelle dei
-- lemmi della forma (forma_lemma, e la forma stessa); se la forma ha un'etichetta UD (p_pos, parallelo a p_forme), contano
-- solo le voci compatibili, quando ce n'è almeno una (la articolo non è la nota; da preposizione non è da² «grafia
-- errata di dà»); e fra quelle rimaste una voce senza etimologia accolta non conta quando un'altra ce l'ha (16 dicembre
-- 2026: da² e e³ «grafia errata», la lettera a, mi³ «lettera greca mu» si prendevano metà del peso).
create or replace function voci_analisi(p_lingua text, p_forme text[], p_pos text[] default null,
                                        p_anteprima boolean default false)
returns table (forma text, pos text, id bigint, lemma text, slug text, pos_voce text, quota numeric)
language sql stable as $$
with
forme as (
  select distinct lower(u.f) as forma, u.p as pos
    from unnest(p_forme, coalesce(p_pos, array_fill(null::text, array[coalesce(cardinality(p_forme), 0)]))) as u(f, p)
   where u.f is not null and btrim(u.f) <> ''),
lemmi as (
  select x.forma, fl.lemma from (select distinct f.forma from forme f) x
    join forma_lemma fl on fl.lingua = p_lingua and fl.forma = x.forma
  union
  select x.forma, x.forma from (select distinct f.forma from forme f) x
   where not exists (select 1 from forma_lemma fl where fl.lingua = p_lingua and fl.forma = x.forma and fl.sostituisce)
     -- una voce omonima senza etimologia non ruba peso al lemma della forma (ha: avere, non la voce ha; sono: essere)
     and (not exists (select 1 from forma_lemma fl where fl.lingua = p_lingua and fl.forma = x.forma)
          or exists (select 1 from lessema l join ipotesi h on h.esito_id = l.id and h.stato = 'accolta'
                      where l.lingua = p_lingua and l.lemma = x.forma and not l.ricostruito))),
candidati as (
  select f.forma, f.pos, l.id, l.lemma, l.slug, l.pos as pos_voce,
         exists (select 1 from ipotesi h where h.esito_id = l.id and h.stato = 'accolta') as con_etimo,
         pos_compatibile(l.pos, f.pos) as compatibile
    from forme f
    join lemmi x on x.forma = f.forma
    join lessema l on l.lingua = p_lingua and l.lemma = x.lemma and not l.ricostruito
                  and visibile(l.stato_editoriale, p_anteprima)),
per_pos as (
  select c.* from candidati c
   where c.compatibile
      or not exists (select 1 from candidati d where d.forma = c.forma and d.pos is not distinct from c.pos and d.compatibile)),
scelte as (
  select p.* from per_pos p
   where p.con_etimo
      or not exists (select 1 from per_pos q where q.forma = p.forma and q.pos is not distinct from p.pos and q.con_etimo))
select s.forma, s.pos, s.id, s.lemma, s.slug, s.pos_voce,
       1.0 / count(*) over (partition by s.forma, s.pos) as quota
  from scelte s
$$;
comment on function voci_analisi(text, text[], text[], boolean) is
  'Le voci di ogni forma di un testo e la quota del suo peso, con la parte del discorso se c''è (analizza_testo()).';

-- Le parti del discorso delle voci che una forma può essere, tutte: una parola che l'etichettatore non ha visto
-- nell'allenamento può prendere le etichette compatibili con le sue voci. Serve alla misura (apprendi_contesto.py misura,
-- «modello e dizionario»): il 16 dicembre 2026 valeva 0,1 punti sull'omografo giusto, e l'app non la chiede
create or replace function classi_forme(p_lingua text, p_forme text[])
returns table (forma text, pos text[])
language sql stable as $$
  with forme as (select distinct lower(f) as forma from unnest(p_forme) as u(f) where f is not null and btrim(f) <> ''),
  lemmi as (
    select f.forma, fl.lemma from forme f join forma_lemma fl on fl.lingua = p_lingua and fl.forma = f.forma
    union
    select f.forma, f.forma from forme f)
  select x.forma, array_agg(distinct l.pos order by l.pos)
    from lemmi x join lessema l on l.lingua = p_lingua and l.lemma = x.lemma and not l.ricostruito and l.pos is not null
   group by x.forma
$$;
comment on function classi_forme(text, text[]) is
  'Le parti del discorso delle voci di ogni forma, per la misura dell''etichettatore (import/apprendi_contesto.py).';

create or replace function analizza_testo(p_lingua text, p_forme text[], p_conteggi int[], p_lang text default 'it',
                                          p_anteprima boolean default false, p_pos text[] default null)
returns jsonb language sql stable as $$
with recursive
forme as (
  select lower(u.f) as forma, u.p as pos, sum(coalesce(u.c, 1))::numeric as n
    from unnest(p_forme, p_conteggi, coalesce(p_pos, array_fill(null::text, array[coalesce(cardinality(p_forme), 0)]))) as u(f, c, p)
   where u.f is not null and btrim(u.f) <> ''
   group by 1, 2),
voci as (
  select * from voci_analisi(p_lingua, p_forme, p_pos, p_anteprima)),
pesi as (
  select v.id, v.lemma, v.slug, sum(f.n * v.quota) as peso
    from voci v join forme f on f.forma = v.forma and f.pos is not distinct from v.pos
   group by v.id, v.lemma, v.slug),
salita (voce, id, prof, lingua, tipo) as (
  select p.id, p.id, 0, p_lingua, null::text from pesi p
  union all
  select s.voce, x.etimo_id, s.prof + 1, coalesce(g.varieta_di, g.codice), x.tipo
    from salita s
    join ipotesi h on h.esito_id = s.id and h.stato = 'accolta' and visibile(h.stato_editoriale, p_anteprima)
    join relazione x on x.ipotesi_id = h.id and x.ordine = 1
    join lessema e on e.id = x.etimo_id
    join lingua g on g.codice = e.lingua
   where s.lingua = p_lingua and s.prof < 12),
uscita as (
  select distinct on (voce) voce, lingua, tipo from salita where lingua <> p_lingua order by voce, prof),
classi as (
  select p.id, p.lemma, p.slug, p.peso, u.lingua,
         case when u.tipo = 'eredita' then 'popolare'
              when u.tipo in ('prestito_dotto', 'semidotto') then 'dotta'
              when u.tipo in ('prestito', 'calco') then 'prestito'
              when u.tipo is not null then 'altro' end as via
    from pesi p left join uscita u on u.voce = p.id),
per_lingua as (
  select c.lingua, sum(c.peso) as peso, count(*) as lemmi,
         jsonb_build_object('popolare', round(coalesce(sum(c.peso) filter (where c.via = 'popolare'), 0), 2),
                            'dotta', round(coalesce(sum(c.peso) filter (where c.via = 'dotta'), 0), 2),
                            'prestito', round(coalesce(sum(c.peso) filter (where c.via = 'prestito'), 0), 2),
                            'altro', round(coalesce(sum(c.peso) filter (where c.via = 'altro'), 0), 2)) as vie,
         (select jsonb_agg(jsonb_build_object('lemma', e.lemma, 'slug', e.slug, 'peso', round(e.peso, 2)) order by e.peso desc, e.lemma)
            from (select * from classi d where d.lingua is not distinct from c.lingua order by d.peso desc, d.lemma limit 8) e) as esempi
    from classi c
   group by c.lingua),
note as (
  select f.forma, sum(f.n) as n, bool_or(exists (select 1 from voci v where v.forma = f.forma and v.pos is not distinct from f.pos)) as nota
    from forme f group by f.forma)
select jsonb_build_object(
  'occorrenze', (select coalesce(sum(n), 0) from note),
  'forme', (select count(*) from note),
  'riconosciute', (select coalesce(sum(f.n), 0) from forme f
                    where exists (select 1 from voci v where v.forma = f.forma and v.pos is not distinct from f.pos)),
  'lemmi', (select count(*) from pesi),
  'origini', coalesce((
     select jsonb_agg(jsonb_build_object('codice', p.lingua, 'nome', coalesce(etichetta_in('lingua', p.lingua, p_lang), g.nome),
                                         'ramo', g.ramo, 'peso', round(p.peso, 2), 'lemmi', p.lemmi, 'vie', p.vie,
                                         'esempi', p.esempi) order by p.peso desc)
       from per_lingua p join lingua g on g.codice = p.lingua), '[]'::jsonb),
  'senza_origine', coalesce((
     select jsonb_build_object('peso', round(p.peso, 2), 'lemmi', p.lemmi, 'esempi', p.esempi)
       from per_lingua p where p.lingua is null), jsonb_build_object('peso', 0, 'lemmi', 0, 'esempi', '[]'::jsonb)),
  'sconosciute', coalesce((
     select jsonb_agg(x.forma order by x.n desc, x.forma)
       from (select forma, n from note where not nota order by n desc, forma limit 40) x), '[]'::jsonb));
$$;
comment on function analizza_testo(text, text[], int[], text, boolean, text[]) is
  'Le parole di un testo per lingua d''origine e via d''ingresso, risalendo le catene accolte (pagina «Analizza un testo»).';

