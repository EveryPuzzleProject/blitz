-- The call page (/review/puzzle/, since slice 2 of blitz design/rethink.md): one row per call a person makes on one
-- value of a puzzle folder (puzzles/<pid>/ in a publication repo). `blitz puzzle take-calls` appends each row not yet
-- taken (by its id) to that puzzle's calls.jsonl with who and when, and `blitz puzzle decide` remakes the puzzle.
-- Calls are never changed or deleted here: a later call on the same value takes the earlier one's place, so the
-- record of who said what stays whole (calls.jsonl is only appended to).
-- Anyone signed in (anonymously, as on the proof page) may make a call; everyone may read them, so the page shows
-- calls made on the site that are not yet taken in.
-- Run once in the Supabase SQL editor. Safe to run again.

create table if not exists calls (
  id bigint generated always as identity primary key,
  pid text not null check (char_length(pid) <= 80),                 -- the puzzle folder's id
  value text not null check (value ~ '^(header:[A-Za-z][A-Za-z0-9_-]*|grid|cell:r[0-9]+c[0-9]+|clue:[AD][0-9]+(\^[A-Za-z][A-Za-z0-9_-]*)?)$'),
  choice text not null check (choice in ('reading', 'typed', 'cannot tell', 'misprint', 'wrong')),
  reading int,                                                       -- reading / misprint as printed: the reading picked
  typed text check (char_length(typed) <= 1000),                    -- typed / misprint as printed: what the person typed
  correction text check (char_length(correction) <= 1000),          -- misprint: the proposed correction
  note text not null default '' check (char_length(note) <= 500),
  who text not null default '' check (char_length(who) <= 40),      -- the name they gave on the page
  shown jsonb not null default '{}',   -- what the page says it showed: {value, chosen, tightness, transcription}
  user_id uuid not null default auth.uid() references auth.users on delete cascade,
  at timestamptz not null default now()
);
create index if not exists calls_pid on calls (pid, id);

alter table calls enable row level security;
drop policy if exists "read calls" on calls;
create policy "read calls" on calls for select to anon, authenticated using (true);
drop policy if exists "own calls" on calls;
create policy "own calls" on calls for insert to authenticated with check (user_id = auth.uid());
grant select on calls to anon, authenticated;
-- A client may set only what the person chose and what the page says it showed; the database sets id, user_id (the
-- signed-in account, checked by the policy above) and at. `shown` is the client's word, checked at take-in against
-- the transcription (blitz puzzle take-calls refuses a call made on another version of the value).
revoke insert, update, delete on calls from anon, authenticated;
grant insert (pid, value, choice, reading, typed, correction, note, who, shown) on calls to authenticated;
