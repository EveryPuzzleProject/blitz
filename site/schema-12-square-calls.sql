-- Squares to settle (/review/settle/, since 2026-12-14; blitz src/blitz/settle.py, formats/settle-squares.md): the
-- answer-key squares where two blind readers agree on the printed letter and something else (the AI review, the letter
-- our xd had, the published edition) says another. One row per answer a person gives on a square: the print is right,
-- the print is a misprint (with the letter it should be), can't tell, or undecided (an answer taken back).
--
-- Anyone signed in (anonymously, as on the proof page) may answer; everyone may read the answers, so the page shows who
-- said what before it is taken in. Whose answer settles a square is decided at take-in, never here: `blitz
-- settle-squares take-in` appends each row not yet taken (by its id) to the publication's fixes/decisions.jsonl as a
-- square:<pid>:<cell> record, and blitz ship.kind_of says whose it is (design/ship.md, "Who can give a Ready": the
-- owner's under one of the rule's owner names, anyone else's a helper's, which settles nothing).
-- Rows are never changed or deleted: a later answer by the same account takes the earlier one's place, so the record of
-- who said what stays whole, as with calls (schema-9-calls.sql).
--
-- A LIVE-SITE CHANGE: run once in the Supabase SQL editor, only with the owner's OK. Safe to run again.

create table if not exists square_calls (
  id bigint generated always as identity primary key,
  pub text not null check (char_length(pub) <= 40),                  -- the publication (settle-squares.json's pub)
  batch text not null default '' check (char_length(batch) <= 80),
  pid text not null check (char_length(pid) <= 80),                  -- the proof packet's id
  cell text not null check (cell ~ '^r[0-9]+c[0-9]+$'),
  answer text not null check (answer in ('print', 'misprint', 'cannot tell', 'undecided')),
  letter text not null default '' check (letter ~ '^[A-Z0-9]?$'),              -- print/misprint: the letter the print has (a square no two readers read: the person says)
  correction text not null default '' check (correction ~ '^[A-Z0-9]?$'),     -- misprint: the letter it should be
  note text not null default '' check (char_length(note) <= 500),
  who text not null default '' check (char_length(who) <= 40),      -- the name they gave on the page
  shown jsonb not null default '{}',   -- what the page showed: {read, read_at, xd, letters}; take-in refuses another read's
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  at timestamptz not null default now(),
  check (answer <> 'misprint' or correction <> '')
);
create index if not exists square_calls_pub on square_calls (pub, id);

alter table square_calls enable row level security;
drop policy if exists "read square_calls" on square_calls;
create policy "read square_calls" on square_calls for select to anon, authenticated using (true);
drop policy if exists "own square_calls" on square_calls;
create policy "own square_calls" on square_calls for insert to authenticated with check (user_id = auth.uid());
grant select on square_calls to anon, authenticated;
-- A client sets only what the person chose and what the page says it showed; the database sets id, user_id (checked by
-- the policy above) and at.
revoke insert, update, delete on square_calls from anon, authenticated;
grant insert (pub, batch, pid, cell, answer, letter, correction, note, who, shown) on square_calls to authenticated;
