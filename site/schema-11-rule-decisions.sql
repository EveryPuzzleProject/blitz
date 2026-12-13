-- The results page's answer to a proposed publication rule (blitz run/decide.py `standing_headings`: a heading printed
-- over every puzzle of a run, which the run proposes to record as each puzzle's Title or as a Feature). Like
-- "Publish the edition" (schema-8-edition-publish.sql), the answer is the owner's alone, and goes by account id,
-- never by a typed name: only an account in edition_publishers may add or change a row, and the page shows the
-- buttons to those accounts only. `blitz puzzle take-rules <publication repo>` takes the latest row for each rule into
-- the publication's rules/run.json as `decided` (yes) or `declined` (no), with the account, when, and this table as
-- the source, and only when the account is one of the publication's fixes/ship-rule.json `owner_ids`.
--
-- A LIVE-SITE CHANGE: run once in the Supabase SQL editor, only with the owner's OK. Safe to run again. Needs
-- schema-8-edition-publish.sql (edition_publishers) first.

create table if not exists rule_decisions (
  pub text not null check (char_length(pub) <= 40),             -- the publication (puzzle.json's publication)
  rule text not null check (rule in ('standing_headings')),
  name text not null check (char_length(name) <= 200),          -- the rule's name: the heading as printed
  as_header text not null default '' check (char_length(as_header) <= 20),   -- what the question proposed (Title, Feature)
  agree boolean not null,                                        -- true: yes, as proposed; false: no, leave it as read
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  note text not null default '' check (char_length(note) <= 500),
  at timestamptz not null default now(),
  primary key (pub, rule, name, user_id)
);

alter table rule_decisions enable row level security;
drop policy if exists "read rule_decisions" on rule_decisions;
create policy "read rule_decisions" on rule_decisions for select to anon, authenticated using (true);
-- added and changed only by a listed account, never deleted (a changed mind is an update, taken in as a later answer)
drop policy if exists "publisher inserts rule" on rule_decisions;
drop policy if exists "publisher updates rule" on rule_decisions;
create policy "publisher inserts rule" on rule_decisions for insert to authenticated
  with check (user_id = auth.uid() and exists (select 1 from edition_publishers p where p.user_id = auth.uid()));
create policy "publisher updates rule" on rule_decisions for update to authenticated
  using (user_id = auth.uid() and exists (select 1 from edition_publishers p where p.user_id = auth.uid()))
  with check (user_id = auth.uid() and exists (select 1 from edition_publishers p where p.user_id = auth.uid()));
grant select on rule_decisions to anon, authenticated;
revoke delete on rule_decisions from anon, authenticated;
grant insert, update on rule_decisions to authenticated;
