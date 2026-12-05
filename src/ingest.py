"""Step 1-2a: pull recent ranked matches for seed players and store raw JSON.

Idempotent: a match already saved in data/raw/matches/ is never re-downloaded.
Seed players come from seeds.txt (one Riot ID per line, like Name#TAG).
"""
import json
import pathlib

from riot_client import RiotClient

RAW = pathlib.Path("data/raw/matches")
SEEDS = pathlib.Path("seeds.txt")


def main(matches_per_player=20):
    RAW.mkdir(parents=True, exist_ok=True)
    client = RiotClient()
    new = skipped = 0
    for line in SEEDS.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, tag = line.strip().rsplit("#", 1)
        puuid = client.puuid_by_riot_id(name, tag)
        for match_id in client.match_ids(puuid, count=matches_per_player):
            path = RAW / f"{match_id}.json"
            if path.exists():
                skipped += 1
                continue
            path.write_text(json.dumps(client.match(match_id)))
            new += 1
    print(f"[ingest] new={new} skipped={skipped}")


if __name__ == "__main__":
    main()
