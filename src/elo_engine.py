"""
Classic Elo rating engine for BWF Men's/Women's Singles.

- Separate rating pools for MS and WS (a player's MS rating is independent of WS)
- Starting rating: 1500 for any new player
- Fixed K-factor (default 32)
- Designed to be replay-able (build ratings from full history) AND incremental
  (feed one new match result at a time, which is what the live app needs)
"""
import json
import pandas as pd
from collections import defaultdict

MATCHES_PATH = "../data/matches_clean.csv"
RATINGS_OUT = "../data/current_ratings.json"
HISTORY_OUT = "../data/elo_history.csv"

START_RATING = 1500
K_FACTOR = 32  # fallback default

# K scales with tournament importance - a Finals win moves rating more
# than a Super 300 first-round win. Weights loosely follow BWF World Tour
# points-value ordering (300 < 500 < 750 < 1000 < Finals).
K_BY_TIER = {
    "HSBC BWF World Tour Super 300": 24,
    "HSBC BWF World Tour Super 500": 28,
    "HSBC BWF World Tour Super 750": 32,
    "HSBC BWF World Tour Super 1000": 36,
    "HSBC BWF World Tour Finals": 40,
}


class EloEngine:
    def __init__(self, k=K_FACTOR, start_rating=START_RATING, k_by_tier=None):
        self.k = k
        self.k_by_tier = k_by_tier or K_BY_TIER
        self.start_rating = start_rating
        # ratings[discipline][player_name] = rating
        self.ratings = {"MS": defaultdict(lambda: self.start_rating),
                         "WS": defaultdict(lambda: self.start_rating)}
        # match counts, for records
        self.matches_played = {"MS": defaultdict(int), "WS": defaultdict(int)}
        self.wins = {"MS": defaultdict(int), "WS": defaultdict(int)}
        self.history = []  # list of dicts, one per player per match, for charting

    def expected_score(self, rating_a, rating_b):
        return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))

    def k_for_tier(self, tournament_type):
        return self.k_by_tier.get(tournament_type, self.k)

    def update_match(self, discipline, player_a, player_b, winner, date, tournament, round_,
                      tournament_type=None):
        """
        winner: 1 if player_a won, 2 if player_b won
        Returns (new_rating_a, new_rating_b)
        """
        k = self.k_for_tier(tournament_type)
        ra = self.ratings[discipline][player_a]
        rb = self.ratings[discipline][player_b]

        ea = self.expected_score(ra, rb)
        eb = 1 - ea

        actual_a = 1 if winner == 1 else 0
        actual_b = 1 - actual_a

        new_ra = ra + k * (actual_a - ea)
        new_rb = rb + k * (actual_b - eb)

        self.ratings[discipline][player_a] = new_ra
        self.ratings[discipline][player_b] = new_rb

        self.matches_played[discipline][player_a] += 1
        self.matches_played[discipline][player_b] += 1
        if winner == 1:
            self.wins[discipline][player_a] += 1
        else:
            self.wins[discipline][player_b] += 1

        for player, rating_before, rating_after, opponent, result in [
            (player_a, ra, new_ra, player_b, "W" if winner == 1 else "L"),
            (player_b, rb, new_rb, player_a, "W" if winner == 2 else "L"),
        ]:
            self.history.append({
                "date": date, "discipline": discipline, "player": player,
                "opponent": opponent, "tournament": tournament, "round": round_,
                "tournament_type": tournament_type, "k_used": k,
                "result": result,
                "rating_before": round(rating_before, 2),
                "rating_after": round(rating_after, 2),
            })

        return new_ra, new_rb

    def replay(self, df: pd.DataFrame):
        """df must already be sorted chronologically."""
        for row in df.itertuples():
            self.update_match(
                discipline=row.discipline,
                player_a=row.player_1,
                player_b=row.player_2,
                winner=row.winner,
                date=row.match_date,
                tournament=row.tournament,
                round_=row.round,
                tournament_type=row.tournament_type,
            )

    def get_current_ratings(self):
        out = {"MS": {}, "WS": {}}
        for disc in ["MS", "WS"]:
            for player, rating in self.ratings[disc].items():
                out[disc][player] = {
                    "elo": round(rating, 2),
                    "matches_played": self.matches_played[disc][player],
                    "wins": self.wins[disc][player],
                    "losses": self.matches_played[disc][player] - self.wins[disc][player],
                    "win_pct": round(
                        100 * self.wins[disc][player] / self.matches_played[disc][player], 1
                    ) if self.matches_played[disc][player] else 0.0,
                }
        return out


def main():
    df = pd.read_csv(MATCHES_PATH, parse_dates=["match_date"], date_format="ISO8601")
    df = df.sort_values(["match_date", "round_order"], kind="stable").reset_index(drop=True)

    engine = EloEngine()
    engine.replay(df)

    ratings = engine.get_current_ratings()
    with open(RATINGS_OUT, "w") as f:
        json.dump(ratings, f, indent=2)

    history_df = pd.DataFrame(engine.history)
    history_df.to_csv(HISTORY_OUT, index=False)

    print(f"\nSaved current ratings -> {RATINGS_OUT}")
    print(f"Saved full Elo history -> {HISTORY_OUT} ({len(history_df)} rows)")


if __name__ == "__main__":
    main()
