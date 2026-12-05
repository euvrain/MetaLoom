"""Step 4: data quality checks with a pass/fail report.

Each check is a SQL query that returns the number of BAD rows (0 = pass).
Writes reports/quality_report.md and exits 1 if any check fails, which
fails the scheduled GitHub Actions run so problems are never silent.
"""
import datetime as dt
import os
import pathlib
import sys

import psycopg

FRESHNESS_HOURS = int(os.environ.get("FRESHNESS_HOURS", "48"))

CHECKS = [
    # completeness
    ("completeness", "every match has exactly 10 participants",
     "SELECT count(*) FROM (SELECT match_id FROM core.match_participants GROUP BY match_id HAVING count(*) <> 10) t"),
    ("completeness", "every staged match made it into core.matches",
     "SELECT count(*) FROM staging.match_raw r LEFT JOIN core.matches m USING (match_id) WHERE m.match_id IS NULL"),
    ("completeness", "no participant is missing champion or position",
     "SELECT count(*) FROM core.match_participants WHERE champion_id IS NULL OR team_position IS NULL"),
    # duplicates
    ("duplicates", "no duplicate (match, player) rows",
     "SELECT count(*) - count(DISTINCT (match_id, puuid)) FROM core.match_participants"),
    ("duplicates", "no player appears twice in one match on different teams",
     "SELECT count(*) FROM (SELECT match_id, puuid FROM core.match_participants GROUP BY 1,2 HAVING count(DISTINCT team_id) > 1) t"),
    # freshness
    ("freshness", f"newest match started within {FRESHNESS_HOURS}h",
     f"SELECT CASE WHEN max(game_start) > now() - interval '{FRESHNESS_HOURS} hours' THEN 0 ELSE 1 END FROM core.matches"),
    # bad values
    ("bad values", "game duration between 5 and 90 minutes",
     "SELECT count(*) FROM core.matches WHERE duration_s NOT BETWEEN 300 AND 5400"),
    ("bad values", "no negative kills, deaths, assists, gold or cs",
     "SELECT count(*) FROM core.match_participants WHERE least(kills, deaths, assists, gold_earned, cs) < 0"),
    ("bad values", "each match has exactly 5 winners (one winning team)",
     "SELECT count(*) FROM (SELECT match_id FROM core.match_participants GROUP BY match_id HAVING sum(win::int) <> 5) t"),
    ("bad values", "team_id is 100 or 200",
     "SELECT count(*) FROM core.match_participants WHERE team_id NOT IN (100, 200)"),
]


def main():
    rows, failed = [], 0
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        for category, name, sql in CHECKS:
            bad = con.execute(sql).fetchone()[0] or 0
            ok = bad == 0
            failed += not ok
            rows.append(f"| {category} | {name} | {'PASS' if ok else 'FAIL'} | {bad} |")
        n_matches = con.execute("SELECT count(*) FROM core.matches").fetchone()[0]
        con.execute("INSERT INTO core.pipeline_runs (new_matches, passed) VALUES (%s, %s)",
                    (n_matches, failed == 0))

    report = "\n".join([
        f"# Data quality report ({dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC)",
        "",
        f"**Result: {'PASS' if failed == 0 else f'FAIL ({failed} checks)'}** · {n_matches} matches in core",
        "",
        "| Category | Check | Status | Bad rows |",
        "| --- | --- | --- | --- |",
        *rows,
    ])
    pathlib.Path("reports").mkdir(exist_ok=True)
    pathlib.Path("reports/quality_report.md").write_text(report + "\n")
    print(report)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
