# LoL Match Data Pipeline

A daily batch pipeline that ingests ranked League of Legends matches from the Riot API, stores raw JSON, models it into a normalized PostgreSQL schema, validates it with automated data quality checks, and serves a champion win rate dashboard.

```
Riot API (match-v5) ──► data/raw/*.json ──► staging.match_raw (JSONB) ──► core.* (normalized) ──► quality report ──► Streamlit dashboard
   ingest.py              raw layer            load.py                    transform.sql            quality.py            dashboard/app.py
```

## Design decisions

- **Raw JSON is kept untouched.** If the parsing logic changes, every table can be rebuilt from raw without calling the API again.
- **Idempotent at every step.** A match already on disk is never re-downloaded, staging uses `ON CONFLICT DO NOTHING`, and core tables use upserts. Re-running a day creates no duplicates (tested).
- **Rate limits are respected up front, not just reacted to.** A sliding-window limiter stays under both Riot limits (20 req/s and 100 req/2 min). A 429 waits for `Retry-After`, 5xx and network errors retry with exponential backoff, and other 4xx errors fail fast.
- **Quality failures fail the run.** `quality.py` exits non-zero, so the scheduled GitHub Actions job turns red instead of quietly loading bad data.

## Quick start

```bash
docker compose up -d                      # local Postgres
export DATABASE_URL=postgresql://lol:lol@localhost:5432/lol
export RIOT_API_KEY=RGAPI-...             # from developer.riotgames.com
pip install -r requirements.txt

python src/ingest.py      # 1. pull matches for players in seeds.txt
python src/load.py        # 2-3. staging + core tables
python src/quality.py     # 4. pass/fail report -> reports/quality_report.md
streamlit run dashboard/app.py   # 6. dashboard
```

No API key yet? `python tests/make_fixtures.py` writes 50 synthetic matches in the match-v5 format so you can run steps 2 to 6.

## Scheduling

`.github/workflows/daily.yml` runs the whole pipeline daily and uploads the quality report as an artifact. Add two repository secrets: `RIOT_API_KEY` and `DATABASE_URL` (a free hosted Postgres such as Neon or Supabase).

## Data dictionary

### staging.match_raw
| Column | Type | Description |
| --- | --- | --- |
| match_id | TEXT PK | Riot match ID, e.g. `NA1_5000000001` |
| payload | JSONB | Full match-v5 response, unmodified |
| source_file | TEXT | Raw file it was loaded from (lineage) |
| loaded_at | TIMESTAMPTZ | When the row was staged |

### core.matches
| Column | Type | Description |
| --- | --- | --- |
| match_id | TEXT PK | Riot match ID |
| game_start | TIMESTAMPTZ | Game start time (UTC) |
| duration_s | INT | Game length in seconds |
| game_version | TEXT | Full client version |
| patch | TEXT | Major.minor patch, e.g. `15.24` |
| queue_id | INT | 420 = ranked solo/duo |
| platform_id | TEXT | Server, e.g. `NA1` |

### core.players
| Column | Type | Description |
| --- | --- | --- |
| puuid | TEXT PK | Riot's permanent player ID |
| riot_name, riot_tagline | TEXT | Latest known Riot ID (can change over time) |
| last_seen_at | TIMESTAMPTZ | Start time of the player's most recent match in the data |

### core.champions
| Column | Type | Description |
| --- | --- | --- |
| champion_id | INT PK | Riot champion key |
| champion_name | TEXT | Champion name |

### core.items
| Column | Type | Description |
| --- | --- | --- |
| item_id | INT PK | Riot item ID (0 = empty slot, not stored) |

### core.match_participants (grain: one player in one match)
| Column | Type | Description |
| --- | --- | --- |
| match_id | TEXT FK | → core.matches |
| puuid | TEXT FK | → core.players |
| champion_id | INT FK | → core.champions |
| team_id | INT | 100 = blue side, 200 = red side |
| team_position | TEXT | TOP, JUNGLE, MIDDLE, BOTTOM, UTILITY |
| win | BOOLEAN | Whether this player's team won |
| kills, deaths, assists | INT | KDA components |
| gold_earned | INT | Total gold |
| damage_to_champions | INT | Damage dealt to enemy champions |
| cs | INT | Lane minions plus neutral monsters |

Primary key: `(match_id, puuid)`

### core.participant_items (grain: one item slot for one player in one match)
| Column | Type | Description |
| --- | --- | --- |
| match_id, puuid | FK | → core.match_participants |
| slot | SMALLINT | Inventory slot 0 to 6 (6 = trinket) |
| item_id | INT FK | → core.items |

### core.pipeline_runs
| Column | Type | Description |
| --- | --- | --- |
| run_id | BIGSERIAL PK | Run number |
| finished_at | TIMESTAMPTZ | When the quality step finished |
| new_matches | INT | Matches in core after this run |
| passed | BOOLEAN | Whether every quality check passed |

## Data quality checks

| Category | Check |
| --- | --- |
| Completeness | Every match has exactly 10 participants; every staged match reached core; no missing champion or position |
| Duplicates | No duplicate (match, player) rows; no player on both teams in one match |
| Freshness | Newest match started within 48 hours (configurable with `FRESHNESS_HOURS`) |
| Bad values | Duration between 5 and 90 minutes; no negative stats; exactly 5 winners per match; team_id is 100 or 200 |

## Notes

- Riot development keys expire every 24 hours. For the daily schedule, register a free **personal API key** at developer.riotgames.com.
- This project isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties.
