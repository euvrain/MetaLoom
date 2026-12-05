"""Step 6: champion win rate dashboard on top of the clean core tables."""
import os

import pandas as pd
import psycopg
import streamlit as st

st.set_page_config(page_title="LoL Champion Win Rates", layout="wide")
st.title("Champion win rates")

min_games = st.sidebar.slider("Minimum games", 1, 100, 10)
role = st.sidebar.selectbox("Role", ["ALL", "TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"])

SQL = """
SELECT c.champion_name AS champion,
       count(*)                      AS games,
       round(avg(p.win::int) * 100, 1) AS win_rate,
       round(avg((p.kills + p.assists)::numeric / greatest(p.deaths, 1)), 2) AS kda
FROM core.match_participants p
JOIN core.champions c USING (champion_id)
WHERE (%(role)s = 'ALL' OR p.team_position = %(role)s)
GROUP BY c.champion_name
HAVING count(*) >= %(min_games)s
ORDER BY win_rate DESC
"""

with psycopg.connect(os.environ["DATABASE_URL"]) as con:
    df = pd.DataFrame(con.execute(SQL, {"role": role, "min_games": min_games}).fetchall(),
                      columns=["champion", "games", "win_rate", "kda"])
    runs = con.execute("SELECT finished_at, passed FROM core.pipeline_runs ORDER BY run_id DESC LIMIT 1").fetchone()

if runs:
    st.caption(f"Last pipeline run: {runs[0]:%Y-%m-%d %H:%M} UTC · quality checks {'passed' if runs[1] else 'FAILED'}")
c1, c2 = st.columns([2, 1])
c1.bar_chart(df.set_index("champion")["win_rate"].head(20))
c2.dataframe(df, hide_index=True, use_container_width=True)
