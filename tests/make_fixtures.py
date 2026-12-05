"""Generate synthetic match-v5 shaped JSON so the pipeline can be tested without an API key."""
import json
import pathlib
import random
import sys
import time

CHAMPS = [(266, "Aatrox"), (103, "Ahri"), (84, "Akali"), (12, "Alistar"), (32, "Amumu"),
          (22, "Ashe"), (53, "Blitzcrank"), (63, "Brand"), (51, "Caitlyn"), (69, "Cassiopeia"),
          (31, "Chogath"), (122, "Darius"), (119, "Draven"), (81, "Ezreal"), (114, "Fiora")]
POS = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"]


def match(i, rng):
    start_ms = int((time.time() - rng.randint(0, 36) * 3600) * 1000)
    champs = rng.sample(CHAMPS, 10)
    blue_wins = rng.random() < 0.5
    parts = []
    for k in range(10):
        team = 100 if k < 5 else 200
        cid, cname = champs[k]
        p = {"puuid": f"puuid-{rng.randint(1, 40)}-{k}", "riotIdGameName": f"Player{k}", "riotIdTagline": "NA1",
             "championId": cid, "championName": cname, "teamId": team, "teamPosition": POS[k % 5],
             "win": (team == 100) == blue_wins, "kills": rng.randint(0, 15), "deaths": rng.randint(0, 12),
             "assists": rng.randint(0, 20), "goldEarned": rng.randint(5000, 18000),
             "totalDamageDealtToChampions": rng.randint(3000, 40000),
             "totalMinionsKilled": rng.randint(10, 250), "neutralMinionsKilled": rng.randint(0, 150)}
        for s in range(7):
            p[f"item{s}"] = rng.choice([0, 1001, 3006, 3031, 3071, 3089, 3157, 3340])
        parts.append(p)
    mid = f"NA1_{5000000000 + i}"
    return {"metadata": {"matchId": mid},
            "info": {"gameStartTimestamp": start_ms, "gameDuration": rng.randint(900, 2400),
                     "gameVersion": "15.24.640.1234", "queueId": 420, "platformId": "NA1",
                     "participants": parts}}


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw/matches")
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    for i in range(50):
        m = match(i, rng)
        (out / f"{m['metadata']['matchId']}.json").write_text(json.dumps(m))
    print(f"wrote 50 fixture matches to {out}")
