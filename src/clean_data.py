"""
Clean the scraped BWF singles dataset:
- extract year from tournament name and attach to date_time (which only has day/month)
- parse into a proper datetime column
- infer winner for retired matches where winner==0, using partial set scores
- drop matches with genuinely no recoverable signal
- sort chronologically (this order is what the Elo engine will replay)
"""
import re
import pandas as pd
import numpy as np

IN_PATH = "../data/bwf_singles_master.csv"
OUT_PATH = "../data/matches_clean.csv"

ROUND_ORDER = {
    "Qual. R32": 0, "Qual. R16": 1, "Qual. QF": 2,
    "R1": 3, "R2": 4, "R3": 5,
    "R32": 6, "R16": 7, "QF": 8, "SF": 9, "Final": 10,
}

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
)}


def extract_year(tournament: str) -> int:
    match = re.search(r"(20\d{2})", tournament)
    if not match:
        raise ValueError(f"No year found in tournament name: {tournament}")
    return int(match.group(1))


def parse_date_time(date_time: str, year: int) -> pd.Timestamp:
    # strip the "Est. " marker -> "13 JAN Est. 10:15 AM" -> "13 JAN 10:15 AM"
    cleaned = date_time.replace("Est. ", "").strip()
    day_str, month_str, *time_parts = cleaned.split(" ")
    day = int(day_str)
    month = MONTHS[month_str.upper()]
    time_str = " ".join(time_parts) if time_parts else "12:00 AM"
    try:
        t = pd.to_datetime(time_str, format="%I:%M %p").time()
    except ValueError:
        t = pd.to_datetime("12:00 AM", format="%I:%M %p").time()
    return pd.Timestamp(year=year, month=month, day=day,
                         hour=t.hour, minute=t.minute)


def parse_set_score(score_str):
    """'21-19' -> (21, 19); returns None if missing/malformed."""
    if pd.isna(score_str):
        return None
    try:
        a, b = score_str.split("-")
        return int(a), int(b)
    except ValueError:
        return None


def infer_retired_winner(row) -> int:
    """
    For rows where winner == 0 (ambiguous) and retired == True, try to infer
    the winner from set scores. Standard rule: whoever is ahead on sets won
    (or ahead in the in-progress set at the point of retirement) wins the match.
    Returns 1, 2, or 0 if it truly can't be determined.
    """
    sets = [parse_set_score(row[f"game_{i}_score"]) for i in (1, 2, 3)]
    sets = [s for s in sets if s is not None]
    if not sets:
        return 0

    p1_sets_won = sum(1 for a, b in sets if a > b)
    p2_sets_won = sum(1 for a, b in sets if a < b)

    if p1_sets_won != p2_sets_won:
        return 1 if p1_sets_won > p2_sets_won else 2

    # sets tied -> use the score of the last (in-progress) set to see who's ahead
    a, b = sets[-1]
    if a == b:
        return 0
    return 1 if a > b else 2


def normalize_name(name: str) -> str:
    name = " ".join(name.split())
    return name


def main():
    df = pd.read_csv(IN_PATH)

    df["player_1"] = df["player_1"].apply(normalize_name)
    df["player_2"] = df["player_2"].apply(normalize_name)

    df["year"] = df["tournament"].apply(extract_year)
    df["match_date"] = df.apply(
        lambda r: parse_date_time(r["date_time"], r["year"]), axis=1
    )

    ambiguous_mask = df["winner"] == 0
    print(f"Ambiguous (winner=0) rows before inference: {ambiguous_mask.sum()}")
    df.loc[ambiguous_mask, "winner"] = df.loc[ambiguous_mask].apply(
        infer_retired_winner, axis=1
    )

    still_ambiguous = df["winner"] == 0
    print(f"Still unresolved after inference (dropped): {still_ambiguous.sum()}")
    df = df[~still_ambiguous].copy()

    df["round_order"] = df["round"].map(ROUND_ORDER)
    df = df.sort_values(["match_date", "round_order"], kind="stable").reset_index(drop=True)

    keep_cols = [
        "match_date", "tournament", "country", "tournament_type", "discipline",
        "round", "round_order", "nb_sets", "retired",
        "game_1_score", "game_2_score", "game_3_score",
        "player_1", "player_2", "player_1_nationality", "player_2_nationality",
        "winner", "duration",
    ]
    df = df[keep_cols]
    df.to_csv(OUT_PATH, index=False)

    print(f"\nFinal cleaned dataset: {len(df)} matches")
    print(f"Date range: {df['match_date'].min()} -> {df['match_date'].max()}")
    print(df["discipline"].value_counts())
    print(f"\nSaved to {OUT_PATH}")


if __name__ == "__main__":
    main()
