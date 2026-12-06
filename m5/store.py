"""PostgreSQL storage for M5 only."""
from contextlib import contextmanager
import json
from threading import Lock

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .config import PROJECT

SCHEMA = """
create table if not exists conversations (
    id uuid primary key, owner uuid not null, title text not null, language text not null,
    created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index if not exists m5_conversations_owner on conversations(owner, updated_at desc);
create table if not exists turns (
    id uuid primary key, conversation_id uuid not null references conversations(id),
    question text not null, locale text not null, status text not null default 'pending',
    answer text, result jsonb, error_code text, trace_id text, latency_ms double precision,
    created_at timestamptz not null default now(), finished_at timestamptz
);
create index if not exists m5_turns_conversation on turns(conversation_id, created_at);
create table if not exists review_cases (
    id text primary key, ordinal integer not null, expected jsonb not null, actual jsonb not null
);
create table if not exists reviews (
    case_id text primary key references review_cases(id), scores jsonb not null,
    critical boolean not null, comments text not null, reviewed_at timestamptz not null default now(),
    updated_at timestamptz not null default now(), sync_state text not null
);
"""

EVIDENCE = PROJECT / "docs" / "m43-evidence"
AUTOMATED = PROJECT / "docs" / "m4-evidence" / "evaluation.json"


class Store:
    def __init__(self, password, database="product"):
        self.args = dict(host="127.0.0.1", port=15435, dbname=database, user="product",
                         password=password, connect_timeout=3, row_factory=dict_row)
        self.initialized = False
        self.lock = Lock()

    def connect(self):
        return psycopg.connect(**self.args)

    def initialize(self):
        with self.lock:
            if self.initialized:
                return
            expected = json.loads((EVIDENCE / "expected-evidence.json").read_bytes())["cases"]
            actual = {r["case_id"]: r for r in json.loads((EVIDENCE / "actual-answers.json").read_bytes())["answers"]}
            if len(expected) != 60 or set(actual) != {case["id"] for case in expected}:
                raise ValueError("Invalid frozen review collection")
            with self.connect() as conn:
                conn.execute(SCHEMA)
                with conn.cursor() as cur:
                    cur.executemany("insert into review_cases values (%s,%s,%s,%s) on conflict do nothing",
                                    [(case["id"], i, Jsonb(case), Jsonb(actual[case["id"]]))
                                     for i, case in enumerate(expected)])
                conn.execute("""update turns set status='error', error_code='interrupted',
                             finished_at=now() where status='pending'""")
            self.initialized = True

    @contextmanager
    def query(self):
        if not self.initialized:
            self.initialize()
        with self.connect() as conn:
            yield conn

    def create(self, id_, owner, language):
        with self.query() as conn:
            return conn.execute("""insert into conversations(id,owner,title,language) values (%s,%s,%s,%s)
                                returning id,title,language,created_at,updated_at""",
                                (id_, owner, "گفت‌وگوی جدید" if language == "fa" else "New conversation", language)
                                ).fetchone()

    def list(self, owner=None, search="", status="", offset=0):
        with self.query() as conn:
            return conn.execute("""
                select c.id,c.title,c.language,c.created_at,c.updated_at,coalesce(t.status,'new') as status,
                       t.question as preview
                from conversations c left join lateral
                    (select status,question from turns where conversation_id=c.id order by created_at desc limit 1) t
                    on true
                where (%(owner)s::uuid is null or c.owner=%(owner)s::uuid)
                  and (%(search)s='' or strpos(lower(c.title), lower(%(search)s))>0 or exists
                       (select 1 from turns s where s.conversation_id=c.id and
                        (strpos(lower(s.question),lower(%(search)s))>0 or
                         strpos(lower(coalesce(s.answer,'')),lower(%(search)s))>0)))
                  and (%(status)s='' or coalesce(t.status,'new')=%(status)s)
                order by c.updated_at desc, c.id limit 50 offset %(offset)s
            """, {"owner": owner, "search": search, "status": status, "offset": offset}).fetchall()

    def detail(self, id_, owner=None):
        with self.query() as conn:
            record = conn.execute("""select id,title,language,created_at,updated_at from conversations
                                  where id=%s and (%s::uuid is null or owner=%s::uuid)""",
                                  (id_, owner, owner)).fetchone()
            if record:
                record["turns"] = conn.execute(
                    "select * from turns where conversation_id=%s order by created_at,id", (id_,)).fetchall()
            return record

    def history(self, conversation, owner, turn):
        with self.query() as conn:
            rows = conn.execute("""
                select left(prior.question, 520) as question,
                       case when prior.status in ('answered','partial','clarification')
                            then left(prior.answer, 420) end as answer
                from conversations c
                join turns target_turn on target_turn.conversation_id=c.id and target_turn.id=%s
                join turns prior on prior.conversation_id=c.id
                where c.id=%s and c.owner=%s and prior.status<>'pending'
                  and (prior.created_at,prior.id)<(target_turn.created_at,target_turn.id)
                order by prior.created_at desc,prior.id desc limit 6
            """, (turn, conversation, owner)).fetchall()
        return list(reversed(rows))

    def create_turn(self, conversation, owner, turn, question, locale):
        with self.query() as conn:
            owned = conn.execute("select id from conversations where id=%s and owner=%s for update",
                                 (conversation, owner)).fetchone()
            if not owned:
                return None, False
            row = conn.execute("""insert into turns(id,conversation_id,question,locale) values(%s,%s,%s,%s)
                               on conflict do nothing returning *""",
                               (turn, conversation, question, locale)).fetchone()
            if row is None:
                old = conn.execute("select * from turns where id=%s and conversation_id=%s and question=%s",
                                   (turn, conversation, question)).fetchone()
                return old, False
            first = conn.execute("select count(*)=1 as first from turns where conversation_id=%s",
                                 (conversation,)).fetchone()["first"]
            title = " ".join(question.split())[:85]
            conn.execute("""update conversations set updated_at=now(),
                         title=case when %s then %s else title end where id=%s""", (first, title, conversation))
            return row, True

    def finish(self, turn, status, duration, *, result=None, error=None):
        data = result or {}
        with self.query() as conn:
            conn.execute("""update turns set status=%s,latency_ms=%s,answer=%s,result=%s,error_code=%s,
                         trace_id=%s,finished_at=now() where id=%s and status='pending'""",
                         (status, duration, data.get("answer"), Jsonb(data) if result else None, error,
                          data.get("request_id"), turn))

    def link_late_trace(self, turn, trace):
        with self.query() as conn:
            conn.execute("""update turns set trace_id=%s where id=%s and status='timeout' and trace_id is null""",
                         (trace, turn))

    def overview(self):
        measures = """
            count(*) as requests, count(*) filter(where status <> 'pending') as completed,
            count(*) filter(where status in ('error','timeout')) as errors,
            count(*) filter(where status='abstained' or (result->'retrieval'->>'status') in ('UNCERTAIN','OUT_OF_SCOPE'))
                as abstentions,
            count(latency_ms) as latency_samples,
            percentile_cont(0.5) within group (order by latency_ms) as median_ms,
            percentile_cont(0.95) within group (order by latency_ms) as p95_ms
        """
        with self.query() as conn:
            total = conn.execute("select " + measures + " from turns").fetchone()
            total["conversations"] = conn.execute("select count(*) as total from conversations").fetchone()["total"]
            daily = conn.execute("select (created_at at time zone 'UTC')::date as day, " + measures +
                                 " from turns where created_at >= now()-interval '30 days' group by 1 order by 1").fetchall()
            return {**total, "daily": daily}

    def evaluations(self):
        with self.query() as conn:
            return conn.execute("""select c.id,c.expected->>'category' as category,c.expected->>'register' as register,
                                c.expected->>'question' as question,r.sync_state
                                from review_cases c left join reviews r on c.id=r.case_id order by c.ordinal""").fetchall()

    def case(self, id_):
        with self.query() as conn:
            return conn.execute("""select c.*,r.scores,r.critical,r.comments,r.reviewed_at,r.sync_state
                                from review_cases c left join reviews r on c.id=r.case_id where c.id=%s""",
                                (id_,)).fetchone()

    def save_review(self, case, scores, critical, comments):
        with self.query() as conn:
            return conn.execute("""insert into reviews (case_id,scores,critical,comments,sync_state)
                                values(%s,%s,%s,%s,'pending') on conflict(case_id) do update set
                                scores=excluded.scores,critical=excluded.critical,comments=excluded.comments,
                                sync_state='pending',updated_at=now() returning *""",
                                (case, Jsonb(scores), critical, comments)).fetchone()

    def review_synced(self, case):
        with self.query() as conn:
            conn.execute("update reviews set sync_state='synced' where case_id=%s", (case,))
