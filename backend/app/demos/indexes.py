"""Demo 4 - Indexes and query plans with EXPLAIN ANALYZE.

The real database only has 12 sample listings, which is too small to see any index effect
(PostgreSQL correctly prefers a sequential scan on tiny tables). So this demo builds a benchmark
copy of the opportunities structure in the 'demo' schema with many generated rows, runs three
typical queries WITHOUT indexes, adds the same kinds of indexes the real schema uses, and runs them again.

All timings are measured on YOUR machine when you run it. They will differ between computers and runs.
"""
import statistics
import time
from typing import Any

from sqlalchemy import text

from app.demos._common import DEMO_SCHEMA, ensure_demo_schema, result, session, table, title

T = f"{DEMO_SCHEMA}.bench_opportunities"

CREATE_SQL = f"""
CREATE TABLE {T} (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug        text NOT NULL,
    title       text NOT NULL,
    summary     text NOT NULL,
    status      text NOT NULL,
    category_id int  NOT NULL,
    deadline_at timestamptz,
    search_vector tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', summary), 'B')
    ) STORED
)
"""

# setseed() makes the "random" data identical on every run and every machine.
FILL_SQL = f"""
SELECT setseed(0.42);
INSERT INTO {T} (slug, title, summary, status, category_id, deadline_at)
SELECT 'bench-' || g,
       kind || ' ' || prog || ' in ' || topic || ' #' || g,
       'Sample benchmark listing about ' || topic || ' for ' || lvl || ' students.',
       CASE WHEN r < 0.20 THEN 'published' WHEN r < 0.30 THEN 'draft' ELSE 'archived' END,
       1 + (g % 12),
       now() + ((random() * 730) - 365) * interval '1 day'
FROM generate_series(1, :rows) AS g,
LATERAL (SELECT
    (ARRAY['Fully Funded','Partially Funded','Merit','Research','Summer','Global','Women in Tech','Graduate'])[1 + floor(random()*8)::int] AS kind,
    (ARRAY['Scholarship','Internship','Fellowship','Exchange','Hackathon','Bootcamp'])[1 + floor(random()*6)::int] AS prog,
    (ARRAY['Machine Learning','Data Science','Public Health','Economics','Robotics','Databases',
           'Climate Policy','Cyber Security','Bioinformatics','Software Engineering'])[1 + floor(random()*10)::int] AS topic,
    (ARRAY['bachelor','master','PhD'])[1 + floor(random()*3)::int] AS lvl,
    random() AS r
    WHERE g IS NOT NULL  -- refers to g, so PostgreSQL re-runs this per row (otherwise every row is identical)
) x
"""

QUERIES: list[dict[str, str]] = [
    {
        "name": "Q1 upcoming deadlines",
        "sql": f"SELECT id, title, deadline_at FROM {T} WHERE status = 'published' "
               "AND deadline_at BETWEEN now() AND now() + interval '14 days' ORDER BY deadline_at LIMIT 20",
        "index": f"CREATE INDEX bench_published_deadline ON {T} (deadline_at) WHERE status = 'published'",
        "why": "partial B-tree: only published rows, already sorted by deadline",
    },
    {
        "name": "Q2 full-text search",
        "sql": f"SELECT count(*) FROM {T} WHERE search_vector @@ websearch_to_tsquery('english', 'robotics fellowship')",
        "index": f"CREATE INDEX bench_search_vector ON {T} USING gin (search_vector)",
        "why": "GIN inverted index: word -> list of rows that contain it",
    },
    {
        "name": "Q3 open a listing by slug",
        "sql": f"SELECT id, title FROM {T} WHERE slug = 'bench-123456'",
        "index": f"CREATE UNIQUE INDEX bench_slug ON {T} (slug)",
        "why": "unique B-tree: jump straight to one row",
    },
]


def _scan_nodes(plan: dict[str, Any]) -> list[str]:
    nodes: list[str] = []

    def walk(node: dict[str, Any]) -> None:
        if "Scan" in node["Node Type"]:
            label = node["Node Type"]
            if node.get("Index Name"):
                label += f" ({node['Index Name']})"
            nodes.append(label)
        for child in node.get("Plans", []):
            walk(child)

    walk(plan)
    return nodes


def _measure(conn, sql: str, runs: int = 5) -> dict[str, Any]:
    times = []
    plan: dict[str, Any] = {}
    for _ in range(runs):
        explained = conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}")).scalar_one()
        plan = explained[0]
        times.append(plan["Execution Time"])
    return {"ms": statistics.median(times), "scans": ", ".join(_scan_nodes(plan["Plan"]))}


def run(rows: int = 200_000, keep: bool = False) -> dict[str, bool]:
    checks: dict[str, bool] = {}
    title(f"DEMO 4  Indexes: EXPLAIN ANALYZE before and after ({rows:,} generated rows)")
    ensure_demo_schema()

    with session() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {T}"))
        conn.execute(text(CREATE_SQL))
        started = time.perf_counter()
        for statement in FILL_SQL.strip().split(";\n"):
            conn.execute(text(statement), {"rows": rows})
        conn.commit()
        conn.execute(text(f"ANALYZE {T}"))
        conn.commit()
        print(f"  Built {T} with {rows:,} rows in {time.perf_counter() - started:.1f} s")
        size = conn.execute(text(f"SELECT pg_size_pretty(pg_table_size('{T}'))")).scalar_one()
        mix = conn.execute(text(f"SELECT status, count(*) AS rows FROM {T} GROUP BY status ORDER BY status")).mappings().all()
        print(f"  Table size: {size}. Rows per status:")
        table([dict(r) for r in mix])
        matches = conn.execute(text(QUERIES[1]["sql"])).scalar_one()
        checks["benchmark_data_is_varied"] = len(mix) == 3 and 0 < matches < rows
        print(f"  Rows matching 'robotics fellowship': {matches:,}")
        print("  Each query below is run 5 times; the median time is shown.\n")

        before = {q["name"]: _measure(conn, q["sql"]) for q in QUERIES}

        print("  Creating indexes:")
        for q in QUERIES:
            t0 = time.perf_counter()
            conn.execute(text(q["index"]))
            conn.commit()
            print(f"    {q['index'].split(' ON ')[0]}  ({time.perf_counter() - t0:.2f} s)  -- {q['why']}")
        conn.execute(text(f"ANALYZE {T}"))
        conn.commit()

        after = {q["name"]: _measure(conn, q["sql"]) for q in QUERIES}

        rows_out = []
        for q in QUERIES:
            b, a = before[q["name"]], after[q["name"]]
            rows_out.append({
                "query": q["name"], "before plan": b["scans"], "before ms": round(b["ms"], 2),
                "after plan": a["scans"], "after ms": round(a["ms"], 2),
                "speed-up": f"{b['ms'] / a['ms']:.0f}x" if a["ms"] > 0 else "-",
            })
        print()
        table(rows_out)

        for q in QUERIES:
            key = q["name"].split()[0].lower()
            checks[f"{key}_seq_scan_before"] = "Seq Scan" in before[q["name"]]["scans"]
            checks[f"{key}_uses_index_after"] = "Index" in after[q["name"]]["scans"]
            checks[f"{key}_faster_after"] = after[q["name"]]["ms"] < before[q["name"]]["ms"]

        print("\n  Full plan of Q1 after indexing (copy this into your report):")
        for line in conn.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {QUERIES[0]['sql']}")).scalars():
            print("    " + line)

        sizes = conn.execute(text("""
            SELECT indexrelname AS index, pg_size_pretty(pg_relation_size(indexrelid)) AS size
            FROM pg_stat_user_indexes WHERE schemaname = :s AND relname = 'bench_opportunities' ORDER BY indexrelname
        """), {"s": DEMO_SCHEMA}).mappings().all()
        print("\n  Trade-off: indexes use disk space and slow down INSERT/UPDATE a little:")
        table([dict(r) for r in sizes])

        if not keep:
            conn.execute(text(f"DROP TABLE {T}"))
            conn.commit()
            print(f"\n  Dropped {T} (run with --keep to explore it in psql).")

    ok = all(v for k, v in checks.items())
    result(ok, "every query switched from Seq Scan to an index and got faster" if ok
           else "see the table: not every query improved on this run")
    return checks
