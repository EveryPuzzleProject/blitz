-- Slice 5 of blitz design/rethink.md: the audit marks behind the results page's accuracy. In check mode on the puzzle
-- page (/review/puzzle/?check=1) a person checks values against the scan and marks each right or wrong; the results
-- page counts those marks (calls.jsonl lines with via 'check') as the audited sample. A `right` mark settles and
-- changes nothing (blitz puzzle take-calls records it; decide never reads it as a call). `via` says how the page
-- asked: the call (a value opened), check mode, or a bug report.
-- Run once in the Supabase SQL editor, after schema-9-calls.sql. Safe to run again.

do $$ begin
  if to_regclass('public.calls') is null then
    raise exception 'there is no calls table: run site/schema-9-calls.sql first';
  end if;
end $$;

alter table calls add column if not exists via text not null default 'call';
alter table calls drop constraint if exists calls_via_check;
alter table calls add constraint calls_via_check check (via in ('call', 'check', 'report'));
alter table calls drop constraint if exists calls_choice_check;
alter table calls add constraint calls_choice_check
  check (choice in ('reading', 'typed', 'cannot tell', 'misprint', 'wrong', 'right'));
alter table calls drop constraint if exists calls_right_in_check;
alter table calls add constraint calls_right_in_check check (choice <> 'right' or via = 'check');

-- The client may now also set via (the policy and the other column grants are schema-9's, unchanged).
revoke insert on calls from anon, authenticated;
grant insert (pid, value, choice, reading, typed, correction, note, who, shown, via) on calls to authenticated;
