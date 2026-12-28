-- 28 dicembre 2026: ottavo gruppo della lista «catene-da-sistemare», «Omografa da scegliere». Una pagina di Wiktionary può dare
-- più etimologie a una parola ricostruita (*rakō «direzione», «svolgimento», «rastrello»), e chi la cita di rado dice
-- quale: precisa_omografi_ricostruiti() in import/wiktionary.py sceglie dove la misura lo permette. Qui stanno gli archi
-- che non decide e che restano sulla prima etimologia: una regola con meno di 50 prove, due regole in contrasto,
-- un'etimologia della pagina che nel dizionario non è una voce. Le righe le scrive controlla_omografi_ricostruiti.py --sql,
-- con quello che dice la pagina, letta da Claude. Viene dopo 2026-10-31-catene-da-sistemare.sql, che a ogni deploy svuota e
-- ricalcola la lista; un arco corretto non ci entra più, perché conta solo l'etimologia importata che passa ancora di lì.
-- Una voce che la lista ha già in un altro gruppo («Senza linea di senso») prende questo, che dice la causa.
insert into lista_lavoro (lista, posizione, lessema_id, gruppo, suggerimento)
select 'catene-da-sistemare', coalesce((select max(posizione) from lista_lavoro where lista = 'catene-da-sistemare'), 0)
         + row_number() over (order by v.n), l.id, 'Omografa da scegliere', v.suggerimento
  from (values
  (1, 'enwikt:sla-pro:*pyrьjь', 'enwikt:sla-pro:*pyrь', 'Wiktionary cita *pyrь senza dire quale, e l’arco va alla prima, «remains of fire, smoldering ash, cinder»: secondo i sensi del derivato è *pyrь@couch grass «alternative form of *pyrъ: couch grass». La pagina lo elenca sotto tutte e due, ma vuol dire «gramigna».'),
  (2, 'enwikt:bg:болея', 'enwikt:sla-pro:*bolěti', 'Wiktionary cita *bolěti senza dire quale, e l’arco va alla prima, «to suffer, to be ill, sick»: gli elenchi della pagina e i sensi della parola trasmessa dicono due omografe diverse. La pagina di *bolěti elenca боле́я solo sotto la seconda etimologia, da *bolь; боля́ è della prima.'),
  (3, 'enwikt:uk:вадити', 'enwikt:sla-pro:*vaditi', 'Wiktionary cita *vaditi senza dire quale, e l’arco va alla prima, «to argue, to brawl»: gli elenchi della pagina e i sensi della parola trasmessa dicono due omografe diverse. La pagina di *vaditi elenca ва́дити sotto la terza, «to harm, to compel»; «ostacolare» è un calco del polacco wadzić.'),
  (4, 'enwikt:ang:raca', 'enwikt:gem-pro:*rakō', 'Wiktionary cita *rakō senza dire quale, e l’arco va alla prima, «direction, course, path, track»: secondo gli elenchi della pagina e i sensi della parola trasmessa è l’etimologia 3 della pagina, che nel dizionario non è una voce. La pagina di *rakō elenca raca sotto la terza, «rastrello».'),
  (5, 'enwikt:orv:дѣть', 'enwikt:sla-pro:*dětь', 'Wiktionary cita *dětь senza dire quale, e l’arco va alla prima, «children»: secondo gli elenchi della pagina e i sensi della parola trasmessa è l’etimologia 3 della pagina, che nel dizionario non è una voce. La pagina di *dětь elenca дѣть sotto la terza, «oratore» (da *děti «dire»).'),
  (6, 'enwikt:gmw-pro:*leuhtōn', 'enwikt:gmw-pro:*leuht', 'Wiktionary cita *leuht senza dire quale, e l’arco va alla prima, l’aggettivo «light, bright». La pagina di *leuhtōn propone prima il nome, «light (noun)», *leuht@brightness, e solo dopo l’aggettivo.')
  ) v (n, esito, etimo, suggerimento)
  join lessema l on l.id_esterno = v.esito
 where exists (select 1 from ipotesi h join relazione x on x.ipotesi_id = h.id join lessema e on e.id = x.etimo_id
                where h.esito_id = l.id and h.stato = 'accolta' and h.stato_editoriale = 'importato' and e.id_esterno = v.etimo)
on conflict (lista, lessema_id) do update set gruppo = excluded.gruppo, suggerimento = excluded.suggerimento;
