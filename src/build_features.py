"""
Build a training-ready feature table for the win-prediction model.

Critical design point: every feature for a match must only use information
available BEFORE that match was played (Elo ratings, recent form, head-to-head
record, rest days, etc as of that point in time). We replay matches in
chronological order and snapshot state right before each update - this
avoids leaking future information into the training data.
"""
import json
from collections import defaultdict, deque

import pandas as pd

from elo_engine import EloEngine

MATCHES_PATH = "../data/matches_clean.csv"
FEATURES_OUT = "../data/features.csv"

TIER_ORDER = {
    "HSBC BWF World Tour Super 300": 1,
    "HSBC BWF World Tour Super 500": 2,
    "HSBC BWF World Tour Super 750": 3,
    "HSBC BWF World Tour Super 1000": 4,
    "HSBC BWF World Tour Finals": 5,
}

FORM_WINDOW = 10  # matches considered for "recent form"


def h2h_key(p1, p2):
    return tuple(sorted([p1, p2]))


def main():
    df = pd.read_csv(MATCHES_PATH, parse_dates=["match_date"], date_format="ISO8601")
    df = df.sort_values(["match_date", "round_order"], kind="stable").reset_index(drop=True)

    engine = EloEngine()

    recent_results = defaultdict(lambda: deque(maxlen=FORM_WINDOW))  # (disc,player) -> deque of 0/1
    last_match_date = {}  # (disc,player) -> date
    h2h_record = defaultdict(lambda: defaultdict(int))  # h2h_key -> {player: wins}

    rows = []

    for row in df.itertuples():
        disc = row.discipline
        p1, p2 = row.player_1, row.player_2
        date = row.match_date

        elo_p1 = engine.ratings[disc][p1]
        elo_p2 = engine.ratings[disc][p2]

        mp_p1 = engine.matches_played[disc][p1]
        mp_p2 = engine.matches_played[disc][p2]

        form_p1_hist = recent_results[(disc, p1)]
        form_p2_hist = recent_results[(disc, p2)]
        form_p1 = sum(form_p1_hist) / len(form_p1_hist) if form_p1_hist else 0.5
        form_p2 = sum(form_p2_hist) / len(form_p2_hist) if form_p2_hist else 0.5

        key = h2h_key(p1, p2)
        h2h = h2h_record[key]
        h2h_p1_wins = h2h.get(p1, 0)
        h2h_p2_wins = h2h.get(p2, 0)
        h2h_total = h2h_p1_wins + h2h_p2_wins

        last_p1 = last_match_date.get((disc, p1))
        last_p2 = last_match_date.get((disc, p2))
        rest_p1 = (date - last_p1).days if last_p1 is not None else 365  # first match: treat as fully rested
        rest_p2 = (date - last_p2).days if last_p2 is not None else 365

        rows.append({
            "date": date, "discipline": disc, "tournament": row.tournament,
            "tournament_tier": TIER_ORDER.get(row.tournament_type, 0),
            "round_order": row.round_order,
            "player_1": p1, "player_2": p2,
            "elo_p1": elo_p1, "elo_p2": elo_p2, "elo_diff": elo_p1 - elo_p2,
            "matches_played_p1": mp_p1, "matches_played_p2": mp_p2,
            "experience_diff": mp_p1 - mp_p2,
            "form_p1": form_p1, "form_p2": form_p2, "form_diff": form_p1 - form_p2,
            "h2h_p1_wins": h2h_p1_wins, "h2h_p2_wins": h2h_p2_wins,
            "h2h_total": h2h_total,
            "h2h_diff": (h2h_p1_wins - h2h_p2_wins) / h2h_total if h2h_total else 0.0,
            "rest_p1": min(rest_p1, 365), "rest_p2": min(rest_p2, 365),
            "rest_diff": min(rest_p1, 365) - min(rest_p2, 365),
            "label_p1_win": 1 if row.winner == 1 else 0,
        })

        # ---- now update state using the actual result (post-match) ----
        engine.update_match(disc, p1, p2, row.winner, date, row.tournament, row.round,
                             tournament_type=row.tournament_type)

        form_p1_hist.append(1 if row.winner == 1 else 0)
        form_p2_hist.append(1 if row.winner == 2 else 0)

        if row.winner == 1:
            h2h[p1] = h2h.get(p1, 0) + 1
        else:
            h2h[p2] = h2h.get(p2, 0) + 1

        last_match_date[(disc, p1)] = date
        last_match_date[(disc, p2)] = date

    features_df = pd.DataFrame(rows)
    features_df.to_csv(FEATURES_OUT, index=False)
    print(f"Built {len(features_df)} feature rows -> {FEATURES_OUT}")
    print(features_df[["elo_diff", "form_diff", "h2h_diff", "rest_diff", "label_p1_win"]].describe())


if __name__ == "__main__":
    main()
