-- Staging: raw API payloads, one row per match, loaded as-is
CREATE SCHEMA IF NOT EXISTS staging;
CREATE TABLE IF NOT EXISTS staging.match_raw (
    match_id     TEXT PRIMARY KEY,
    payload      JSONB NOT NULL,
    source_file  TEXT NOT NULL,
    loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Core: normalized relational model
CREATE SCHEMA IF NOT EXISTS core;

CREATE TABLE IF NOT EXISTS core.players (
    puuid         TEXT PRIMARY KEY,
    riot_name     TEXT,
    riot_tagline  TEXT,
    last_seen_at  TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS core.champions (
    champion_id    INT PRIMARY KEY,
    champion_name  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS core.items (
    item_id  INT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS core.matches (
    match_id         TEXT PRIMARY KEY,
    game_start       TIMESTAMPTZ NOT NULL,
    duration_s       INT NOT NULL,
    game_version     TEXT,
    patch            TEXT,
    queue_id         INT,
    platform_id      TEXT
);

CREATE TABLE IF NOT EXISTS core.match_participants (
    match_id        TEXT NOT NULL REFERENCES core.matches(match_id),
    puuid           TEXT NOT NULL REFERENCES core.players(puuid),
    champion_id     INT  NOT NULL REFERENCES core.champions(champion_id),
    team_id         INT  NOT NULL,
    team_position   TEXT,
    win             BOOLEAN NOT NULL,
    kills           INT, deaths INT, assists INT,
    gold_earned     INT,
    damage_to_champions INT,
    cs              INT,
    PRIMARY KEY (match_id, puuid)
);

CREATE TABLE IF NOT EXISTS core.participant_items (
    match_id  TEXT NOT NULL,
    puuid     TEXT NOT NULL,
    slot      SMALLINT NOT NULL CHECK (slot BETWEEN 0 AND 6),
    item_id   INT NOT NULL REFERENCES core.items(item_id),
    PRIMARY KEY (match_id, puuid, slot),
    FOREIGN KEY (match_id, puuid) REFERENCES core.match_participants(match_id, puuid)
);

-- Run log for freshness checks
CREATE TABLE IF NOT EXISTS core.pipeline_runs (
    run_id      BIGSERIAL PRIMARY KEY,
    finished_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    new_matches INT,
    passed      BOOLEAN
);
