"""
Build a full player-records store: one JSON entry per player (per discipline)
combining current Elo, career stats, nationality, peak rating, recent form,
and a compact rating history for trend charts.
"""
import json
import pandas as pd
import numpy as np

MATCHES_PATH = "../data/matches_clean.csv"
HISTORY_PATH = "../data/elo_history.csv"
RATINGS_PATH = "../data/current_ratings.json"
OUT_PATH = "../data/player_records.json"


def get_nationality_map(df):
    """Most recent nationality on record per player (handles rare mid-career
    federation switches by taking the latest entry)."""
    long_df = pd.concat([
        df[["match_date", "player_1", "player_1_nationality"]].rename(
            columns={"player_1": "player", "player_1_nationality": "nationality"}),
        df[["match_date", "player_2", "player_2_nationality"]].rename(
            columns={"player_2": "player", "player_2_nationality": "nationality"}),
    ])
    long_df = long_df.sort_values("match_date")
    return long_df.groupby("player")["nationality"].last().to_dict()


def build_records():
    df = pd.read_csv(MATCHES_PATH, parse_dates=["match_date"], date_format="ISO8601")
    history = pd.read_csv(HISTORY_PATH, parse_dates=["date"], date_format="ISO8601")
    with open(RATINGS_PATH) as f:
        current_ratings = json.load(f)

    nationality_map = get_nationality_map(df)

    records = {"MS": {}, "WS": {}}

    for discipline in ["MS", "WS"]:
        disc_hist = history[history["discipline"] == discipline]

        for player, player_hist in disc_hist.groupby("player"):
            player_hist = player_hist.sort_values("date")
            ratings_over_time = player_hist["rating_after"].tolist()
            dates = player_hist["date"].dt.strftime("%Y-%m-%d").tolist()

            peak_rating = max(ratings_over_time)
            peak_date = dates[int(np.argmax(ratings_over_time))]

            last_10 = player_hist.tail(10)
            recent_form = "".join(last_10["result"].tolist())  # e.g. "WWLWW"

            current = current_ratings[discipline].get(player, {})

            records[discipline][player] = {
                "nationality": nationality_map.get(player, "UNK"),
                "current_elo": current.get("elo"),
                "peak_elo": round(peak_rating, 2),
                "peak_elo_date": peak_date,
                "matches_played": current.get("matches_played"),
                "wins": current.get("wins"),
                "losses": current.get("losses"),
                "win_pct": current.get("win_pct"),
                "recent_form": recent_form,
                "first_match_date": dates[0],
                "last_match_date": dates[-1],
                # compact history for sparkline/trend charts (date, rating)
                "elo_trend": list(zip(dates, [round(r, 1) for r in ratings_over_time])),
            }

    with open(OUT_PATH, "w") as f:
        json.dump(records, f, indent=2)

    print(f"MS players: {len(records['MS'])}, WS players: {len(records['WS'])}")
    print(f"Saved -> {OUT_PATH}")


if __name__ == "__main__":
    build_records()
