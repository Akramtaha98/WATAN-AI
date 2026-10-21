-- Apply once through Supabase migrations as postgres. No browser service-role key.
begin;
create table public.feedback_admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  active boolean not null default true,
  created_at timestamptz not null default now()
);
create function public.admin_is_reviewer() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists(select 1 from public.feedback_admins where user_id = auth.uid() and active)
$$;
create table public.feedback_reviews (
  id uuid primary key default gen_random_uuid(),
  external_id text unique,
  user_query text not null check(length(user_query) between 1 and 12000),
  original_response text not null check(length(original_response) between 1 and 32000),
  rating smallint not null check(rating in (-1,1)),
  error_category text not null check(error_category in ('retrieval_failure','guardrail_overstrictness','format_error')),
  user_comment text not null default '' check(length(user_comment)<=4000),
  corrected_response text not null default '' check(length(corrected_response)<=32000),
  status text not null default 'pending' check(status in ('pending','approved','rejected')),
  reviewed_by uuid references auth.users(id),
  deployment_type text check(deployment_type in ('rag_hotfix','dpo','both')),
  evidence_urls jsonb not null default '[]' check(jsonb_typeof(evidence_urls)='array'),
  evidence_note text not null default '' check(length(evidence_note)<=4000),
  evidence_verified boolean not null default false,
  dataset_consent boolean not null default false,
  version integer not null default 1,
  created_at timestamptz not null default now(),
  reviewed_at timestamptz,
  check(status <> 'approved' or (reviewed_by is not null and evidence_verified and length(trim(corrected_response))>0 and deployment_type is not null))
);
create index feedback_reviews_queue on public.feedback_reviews(status,created_at desc);
create table public.feedback_jobs (
  id uuid primary key default gen_random_uuid(),
  review_id uuid not null references public.feedback_reviews(id),
  kind text not null check(kind in ('rag_hotfix','dpo')),
  state text not null default 'queued' check(state in ('queued','running','succeeded','failed')),
  attempts integer not null default 0,
  lease_token uuid,
  lease_until timestamptz,
  result jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(review_id,kind)
);
create table public.feedback_audit (
  id bigint generated always as identity primary key,
  review_id uuid not null references public.feedback_reviews(id),
  actor uuid not null references auth.users(id),
  action text not null check(action in ('approved','rejected')),
  details jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.feedback_admins enable row level security;
alter table public.feedback_reviews enable row level security;
alter table public.feedback_jobs enable row level security;
alter table public.feedback_audit enable row level security;
create policy reviewer_read on public.feedback_reviews for select to authenticated using(public.admin_is_reviewer());
create policy reviewer_jobs on public.feedback_jobs for select to authenticated using(public.admin_is_reviewer());
create policy reviewer_audit on public.feedback_audit for select to authenticated using(public.admin_is_reviewer());
revoke all on public.feedback_admins,public.feedback_reviews,public.feedback_jobs,public.feedback_audit from anon,authenticated;
grant select on public.feedback_reviews,public.feedback_jobs,public.feedback_audit to authenticated;

create function public.admin_review_feedback(p_id uuid,p_version integer,p_action text,p_correction text default '',
  p_category text default 'format_error',p_deployment text default null,p_urls jsonb default '[]',
  p_note text default '',p_verified boolean default false,p_consent boolean default false)
returns public.feedback_reviews language plpgsql security definer set search_path = '' as $$
declare r public.feedback_reviews;
begin
  if not public.admin_is_reviewer() then raise exception 'Administrator access required' using errcode='42501'; end if;
  if p_action not in ('approved','rejected') then raise exception 'Invalid action' using errcode='22023'; end if;
  select * into r from public.feedback_reviews where id=p_id for update;
  if not found then raise exception 'Review not found' using errcode='P0002'; end if;
  if r.status<>'pending' or r.version<>p_version then raise exception 'Review changed; refresh before reviewing' using errcode='40001'; end if;
  if p_action='rejected' and length(trim(p_note))<3 then raise exception 'Rejection reason required' using errcode='22023'; end if;
  if p_action='approved' then
    if not p_verified or length(trim(p_correction))<3 or length(trim(p_note))<10
      or jsonb_typeof(p_urls)<>'array' or jsonb_array_length(p_urls)=0 or jsonb_array_length(p_urls)>20
      or p_correction ~* '(https?://|< */? *(think|analysis|script))'
      or exists(select 1 from jsonb_array_elements_text(p_urls) u where u !~ '^https://[^ /]+/[^[:space:]]*$')
      or p_deployment is null or p_deployment not in ('rag_hotfix','dpo','both')
    then raise exception 'Verified evidence, correction and deployment target required' using errcode='22023'; end if;
    if p_deployment in ('dpo','both') and (not p_consent or r.rating<>-1 or trim(p_correction)=trim(r.original_response)) then
      raise exception 'DPO requires consent and a distinct preferred correction to a negative response' using errcode='22023';
    end if;
  end if;
  update public.feedback_reviews set status=p_action, corrected_response=p_correction,error_category=p_category,
    deployment_type=case when p_action='approved' then p_deployment else null end,
    evidence_urls=p_urls,evidence_note=p_note,evidence_verified=p_verified,dataset_consent=p_consent,
    reviewed_by=auth.uid(),reviewed_at=now(),version=version+1 where id=p_id returning * into r;
  if p_action='approved' then
    if p_deployment in ('rag_hotfix','both') then insert into public.feedback_jobs(review_id,kind) values(p_id,'rag_hotfix'); end if;
    if p_deployment in ('dpo','both') then insert into public.feedback_jobs(review_id,kind) values(p_id,'dpo'); end if;
  end if;
  insert into public.feedback_audit(review_id,actor,action,details) values(p_id,auth.uid(),p_action,
    jsonb_build_object('version',r.version,'deployment_type',r.deployment_type,'evidence_urls',p_urls));
  return r;
end $$;

create function public.admin_feedback_stats() returns jsonb language plpgsql security definer set search_path='' as $$
begin
 if not public.admin_is_reviewer() then raise exception 'Administrator access required' using errcode='42501'; end if;
 return (select jsonb_build_object('total',count(*),'pending',count(*) filter(where status='pending'),
  'approved',count(*) filter(where status='approved'),'rejected',count(*) filter(where status='rejected'),
  'categories',jsonb_build_object('retrieval_failure',count(*) filter(where error_category='retrieval_failure'),
   'guardrail_overstrictness',count(*) filter(where error_category='guardrail_overstrictness'),
   'format_error',count(*) filter(where error_category='format_error'))) from public.feedback_reviews);
end $$;

-- Only trusted ingestion can create rows. Automatic labels remain admin-editable.
create function public.ingest_feedback(p_external_id text,p_query text,p_response text,p_rating smallint,p_comment text default '',p_correction text default '')
returns void language plpgsql security definer set search_path='' as $$
declare category text; combined text=lower(p_comment||' '||p_response);
begin
 category=case
  when combined ~ '(tiada maklumat|tidak dapat|cannot answer|refus|abstain|over.?strict)' then 'guardrail_overstrictness'
  when combined ~ '(sumber|source|retriev|passage|rujukan|missing document)' then 'retrieval_failure'
  else 'format_error' end;
 insert into public.feedback_reviews(external_id,user_query,original_response,rating,error_category,user_comment,corrected_response)
 values(p_external_id,p_query,p_response,p_rating,category,p_comment,p_correction) on conflict(external_id) do nothing;
end $$;

-- A service-role worker claims one job with a lease; stale workers cannot complete it.
create function public.claim_feedback_job() returns jsonb language plpgsql security definer set search_path='' as $$
declare j public.feedback_jobs;
begin
 update public.feedback_jobs set state='failed',updated_at=now(),result='{"error":"Retry budget exhausted"}'
 where attempts>=5 and state='running' and lease_until<now();
 select * into j from public.feedback_jobs where attempts<5 and
  (state='queued' or (state='running' and lease_until<now())) order by created_at for update skip locked limit 1;
 if not found then return null; end if;
 update public.feedback_jobs set state='running',attempts=attempts+1,lease_token=gen_random_uuid(),
  lease_until=now()+interval '5 minutes',updated_at=now() where id=j.id returning * into j;
 return jsonb_build_object('job',to_jsonb(j),'review',(select to_jsonb(r) from public.feedback_reviews r where r.id=j.review_id));
end $$;
create function public.finish_feedback_job(p_id uuid,p_lease uuid,p_success boolean,p_result jsonb) returns void
language plpgsql security definer set search_path='' as $$
begin
 update public.feedback_jobs set state=case when p_success then 'succeeded' when attempts<5 then 'queued' else 'failed' end,
  result=p_result,lease_until=null,lease_token=null,updated_at=now()
 where id=p_id and lease_token=p_lease and state='running' and lease_until>now();
 if not found then raise exception 'Job lease expired' using errcode='40001'; end if;
end $$;
-- RPCs are never executable by PUBLIC (Supabase grants PUBLIC execution by default).
revoke all on function public.admin_is_reviewer() from public,anon;
grant execute on function public.admin_is_reviewer() to authenticated;
revoke all on function public.admin_feedback_stats() from public,anon;
grant execute on function public.admin_feedback_stats() to authenticated;
revoke all on function public.admin_review_feedback(uuid,integer,text,text,text,text,jsonb,text,boolean,boolean) from public,anon;
grant execute on function public.admin_review_feedback(uuid,integer,text,text,text,text,jsonb,text,boolean,boolean) to authenticated;
revoke all on function public.ingest_feedback(text,text,text,smallint,text,text) from public,anon,authenticated;
revoke all on function public.claim_feedback_job() from public,anon,authenticated;
revoke all on function public.finish_feedback_job(uuid,uuid,boolean,jsonb) from public,anon,authenticated;
grant execute on function public.ingest_feedback(text,text,text,smallint,text,text), public.claim_feedback_job(),public.finish_feedback_job(uuid,uuid,boolean,jsonb) to service_role;
commit;
