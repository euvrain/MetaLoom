-- staging.match_raw -> core.*  (idempotent upserts; safe to re-run)

INSERT INTO core.matches (match_id, game_start, duration_s, game_version, patch, queue_id, platform_id)
SELECT r.match_id,
       to_timestamp((r.payload->'info'->>'gameStartTimestamp')::bigint / 1000.0),
       (r.payload->'info'->>'gameDuration')::int,
       r.payload->'info'->>'gameVersion',
       split_part(r.payload->'info'->>'gameVersion', '.', 1) || '.' || split_part(r.payload->'info'->>'gameVersion', '.', 2),
       (r.payload->'info'->>'queueId')::int,
       r.payload->'info'->>'platformId'
FROM staging.match_raw r
ON CONFLICT (match_id) DO NOTHING;

WITH p AS (
    SELECT r.match_id, x AS part,
           to_timestamp((r.payload->'info'->>'gameStartTimestamp')::bigint / 1000.0) AS game_start
    FROM staging.match_raw r,
         jsonb_array_elements(r.payload->'info'->'participants') x
)
INSERT INTO core.players (puuid, riot_name, riot_tagline, last_seen_at)
SELECT DISTINCT ON (part->>'puuid')
       part->>'puuid', part->>'riotIdGameName', part->>'riotIdTagline', game_start
FROM p
ORDER BY part->>'puuid', game_start DESC
ON CONFLICT (puuid) DO UPDATE
SET riot_name = EXCLUDED.riot_name,
    riot_tagline = EXCLUDED.riot_tagline,
    last_seen_at = GREATEST(core.players.last_seen_at, EXCLUDED.last_seen_at);

INSERT INTO core.champions (champion_id, champion_name)
SELECT DISTINCT (x->>'championId')::int, x->>'championName'
FROM staging.match_raw r, jsonb_array_elements(r.payload->'info'->'participants') x
ON CONFLICT (champion_id) DO NOTHING;

INSERT INTO core.match_participants
SELECT r.match_id, x->>'puuid', (x->>'championId')::int, (x->>'teamId')::int,
       NULLIF(x->>'teamPosition', ''), (x->>'win')::boolean,
       (x->>'kills')::int, (x->>'deaths')::int, (x->>'assists')::int,
       (x->>'goldEarned')::int, (x->>'totalDamageDealtToChampions')::int,
       (x->>'totalMinionsKilled')::int + (x->>'neutralMinionsKilled')::int
FROM staging.match_raw r, jsonb_array_elements(r.payload->'info'->'participants') x
ON CONFLICT (match_id, puuid) DO NOTHING;

-- items: slots item0..item6, 0 means empty
CREATE TEMP TABLE IF NOT EXISTS tmp_items AS
SELECT r.match_id, x->>'puuid' AS puuid, s.slot::smallint AS slot, (x->>('item' || s.slot))::int AS item_id
FROM staging.match_raw r,
     jsonb_array_elements(r.payload->'info'->'participants') x,
     generate_series(0, 6) AS s(slot);

INSERT INTO core.items (item_id)
SELECT DISTINCT item_id FROM tmp_items WHERE item_id <> 0
ON CONFLICT DO NOTHING;

INSERT INTO core.participant_items (match_id, puuid, slot, item_id)
SELECT match_id, puuid, slot, item_id FROM tmp_items WHERE item_id <> 0
ON CONFLICT DO NOTHING;

DROP TABLE tmp_items;
