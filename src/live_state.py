"""
LiveState: the in-memory engine backing the FastAPI app.

On startup, replays the full match history to rebuild:
- Elo ratings (via EloEngine)
- recent form windows
- head-to-head records
- last-match dates (for rest days)

This state can then:
- compute live pre-match features for any upcoming fixture (get_prediction)
- accept a completed match result (submit_result), which updates all state
  AND appends the new match to the persistent CSV, so a server restart
  picks it back up correctly and future retraining includes it.

New players not seen in history are handled gracefully (Elo defaults to 1500,
zero match history, no h2h) via defaultdicts.
"""
import json
from collections import defaultdict, deque
from pathlib import Path

import joblib
import pandas as pd

from elo_engine import EloEngine, K_BY_TIER
import build_player_records

DATA_DIR = Path("../data")
MODEL_DIR = Path("../models")

MATCHES_PATH = DATA_DIR / "matches_clean.csv"
FEATURES_PATH = DATA_DIR / "features.csv"
RATINGS_PATH = DATA_DIR / "current_ratings.json"
PLAYER_RECORDS_PATH = DATA_DIR / "player_records.json"
HISTORY_PATH = DATA_DIR / "elo_history.csv"

TIER_ORDER = {
    "HSBC BWF World Tour Super 300": 1,
    "HSBC BWF World Tour Super 500": 2,
    "HSBC BWF World Tour Super 750": 3,
    "HSBC BWF World Tour Super 1000": 4,
    "HSBC BWF World Tour Finals": 5,
}
ROUND_ORDER = {
    "Qual. R32": 0, "Qual. R16": 1, "Qual. QF": 2,
    "R1": 3, "R2": 4, "R3": 5,
    "R32": 6, "R16": 7, "QF": 8, "SF": 9, "Final": 10,
}
FORM_WINDOW = 10

FEATURE_COLS = [
    "elo_diff", "form_diff", "h2h_diff", "h2h_total",
    "experience_diff", "rest_diff", "tournament_tier", "round_order",
]


def h2h_key(p1, p2):
    return tuple(sorted([p1, p2]))


class LiveState:
    def __init__(self):
        self.engine = EloEngine()
        self.recent_results = defaultdict(lambda: deque(maxlen=FORM_WINDOW))
        self.last_match_date = {}
        self.h2h_record = defaultdict(lambda: defaultdict(int))

        with open(MODEL_DIR / "model_metadata.json") as f:
            self.model_meta = json.load(f)
        self.models = {
            disc: joblib.load(MODEL_DIR / f"model_{disc}.joblib")
            for disc in ["MS", "WS"]
        }

        self._replay_history()

    def _replay_history(self):
        df = pd.read_csv(MATCHES_PATH, parse_dates=["match_date"], date_format="ISO8601")
        df = df.sort_values(["match_date", "round_order"], kind="stable").reset_index(drop=True)
        self.matches_df = df
        for row in df.itertuples():
            self._apply_result(
                discipline=row.discipline, p1=row.player_1, p2=row.player_2,
                winner=row.winner, date=row.match_date, tournament=row.tournament,
                tournament_type=row.tournament_type, round_=row.round,
            )

    def _apply_result(self, discipline, p1, p2, winner, date, tournament, tournament_type, round_):
        self.engine.update_match(discipline, p1, p2, winner, date, tournament, round_,
                                  tournament_type=tournament_type)
        self.recent_results[(discipline, p1)].append(1 if winner == 1 else 0)
        self.recent_results[(discipline, p2)].append(1 if winner == 2 else 0)

        key = h2h_key(p1, p2)
        if winner == 1:
            self.h2h_record[key][p1] = self.h2h_record[key].get(p1, 0) + 1
        else:
            self.h2h_record[key][p2] = self.h2h_record[key].get(p2, 0) + 1

        self.last_match_date[(discipline, p1)] = date
        self.last_match_date[(discipline, p2)] = date

    def _pre_match_features(self, discipline, p1, p2, tournament_type, round_, as_of_date):
        elo_p1 = self.engine.ratings[discipline][p1]
        elo_p2 = self.engine.ratings[discipline][p2]

        mp_p1 = self.engine.matches_played[discipline][p1]
        mp_p2 = self.engine.matches_played[discipline][p2]

        form_p1_hist = self.recent_results[(discipline, p1)]
        form_p2_hist = self.recent_results[(discipline, p2)]
        form_p1 = sum(form_p1_hist) / len(form_p1_hist) if form_p1_hist else 0.5
        form_p2 = sum(form_p2_hist) / len(form_p2_hist) if form_p2_hist else 0.5

        key = h2h_key(p1, p2)
        h2h = self.h2h_record[key]
        h2h_p1_wins, h2h_p2_wins = h2h.get(p1, 0), h2h.get(p2, 0)
        h2h_total = h2h_p1_wins + h2h_p2_wins

        last_p1 = self.last_match_date.get((discipline, p1))
        last_p2 = self.last_match_date.get((discipline, p2))
        rest_p1 = min((as_of_date - last_p1).days, 365) if last_p1 is not None else 365
        rest_p2 = min((as_of_date - last_p2).days, 365) if last_p2 is not None else 365

        return {
            "elo_diff": elo_p1 - elo_p2,
            "form_diff": form_p1 - form_p2,
            "h2h_diff": (h2h_p1_wins - h2h_p2_wins) / h2h_total if h2h_total else 0.0,
            "h2h_total": h2h_total,
            "experience_diff": mp_p1 - mp_p2,
            "rest_diff": rest_p1 - rest_p2,
            "tournament_tier": TIER_ORDER.get(tournament_type, 0),
            "round_order": ROUND_ORDER.get(round_, 0),
        }, {"elo_p1": elo_p1, "elo_p2": elo_p2}

    def predict(self, discipline, p1, p2, tournament_type, round_, as_of_date=None):
        if as_of_date is None:
            as_of_date = pd.Timestamp.now()
        else:
            as_of_date = pd.Timestamp(as_of_date)

        feats, extra = self._pre_match_features(discipline, p1, p2, tournament_type, round_, as_of_date)
        X = pd.DataFrame([[feats[c] for c in FEATURE_COLS]], columns=FEATURE_COLS)
        prob_p1 = float(self.models[discipline].predict_proba(X)[0, 1])

        return {
            "discipline": discipline, "player_1": p1, "player_2": p2,
            "player_1_win_probability": round(prob_p1, 4),
            "player_2_win_probability": round(1 - prob_p1, 4),
            "predicted_winner": p1 if prob_p1 >= 0.5 else p2,
            "current_elo_p1": round(extra["elo_p1"], 1),
            "current_elo_p2": round(extra["elo_p2"], 1),
            "features_used": feats,
        }

    def submit_result(self, discipline, p1, p2, winner, tournament, tournament_type, round_, date=None):
        """
        winner: 1 if p1 won, 2 if p2 won.
        Updates all live state AND persists the new match so a restart is
        consistent, and so the match is included in future retraining.
        """
        date = pd.Timestamp(date) if date else pd.Timestamp.now()

        self._apply_result(discipline, p1, p2, winner, date, tournament, tournament_type, round_)

        new_row = pd.DataFrame([{
            "match_date": date, "tournament": tournament, "country": "",
            "tournament_type": tournament_type, "discipline": discipline,
            "round": round_, "round_order": ROUND_ORDER.get(round_, 0),
            "nb_sets": None, "retired": False,
            "game_1_score": None, "game_2_score": None, "game_3_score": None,
            "player_1": p1, "player_2": p2,
            "player_1_nationality": None, "player_2_nationality": None,
            "winner": winner, "duration": None,
        }])
        new_row.to_csv(MATCHES_PATH, mode="a", header=False, index=False)

        self._persist_current_state()
        return {"status": "recorded", "discipline": discipline,
                "player_1": p1, "player_2": p2, "winner": winner}

    def _persist_current_state(self):
        ratings = self.engine.get_current_ratings()
        with open(RATINGS_PATH, "w") as f:
            json.dump(ratings, f, indent=2)

        history_df = pd.DataFrame(self.engine.history)
        history_df.to_csv(HISTORY_PATH, index=False)

        build_player_records.build_records()

    def list_players(self, discipline):
        with open(PLAYER_RECORDS_PATH) as f:
            records = json.load(f)
        return records.get(discipline, {})

    def get_player(self, discipline, name):
        return self.list_players(discipline).get(name)


# module-level singleton, loaded once when the FastAPI app starts
live_state = LiveState()
