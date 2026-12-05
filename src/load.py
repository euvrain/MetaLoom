"""Step 2b-3: load raw JSON into staging, then model into core tables."""
import json
import os
import pathlib

import psycopg

RAW = pathlib.Path("data/raw/matches")
SQL = pathlib.Path("sql")


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        con.execute((SQL / "schema.sql").read_text())
        loaded = 0
        for f in sorted(RAW.glob("*.json")):
            payload = json.loads(f.read_text())
            match_id = payload["metadata"]["matchId"]
            cur = con.execute(
                "INSERT INTO staging.match_raw (match_id, payload, source_file) "
                "VALUES (%s, %s, %s) ON CONFLICT (match_id) DO NOTHING",
                (match_id, json.dumps(payload), f.name),
            )
            loaded += cur.rowcount
        con.execute((SQL / "transform.sql").read_text())
        print(f"[load] new staging rows={loaded}")
        return loaded


if __name__ == "__main__":
    main()
