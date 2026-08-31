"""
Train the match-winner prediction model, one per discipline (MS, WS).

Two important design choices:
1. Chronological train/test split (last ~15% of matches by date), NOT random -
   a random split would let the model "see the future" via Elo/form features
   computed from later matches, giving an unrealistically optimistic score.
2. Symmetric augmentation: for every match we also add a mirrored row with
   player_1/player_2 swapped and the label flipped. Without this the model
   could pick up on any accidental "player_1 tends to win more" artifact from
   how the scraper ordered columns, rather than learning from the actual
   matchup features.
"""
import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.linear_model import LogisticRegression

FEATURES_PATH = "../data/features.csv"
MODEL_DIR = "../models"

FEATURE_COLS = [
    "elo_diff", "form_diff", "h2h_diff", "h2h_total",
    "experience_diff", "rest_diff", "tournament_tier", "round_order",
]

TEST_FRACTION = 0.15


def augment_symmetric(df):
    mirrored = df.copy()
    mirrored["elo_diff"] *= -1
    mirrored["form_diff"] *= -1
    mirrored["h2h_diff"] *= -1
    mirrored["experience_diff"] *= -1
    mirrored["rest_diff"] *= -1
    mirrored["label_p1_win"] = 1 - mirrored["label_p1_win"]
    return pd.concat([df, mirrored], ignore_index=True)


def chronological_split(df, test_fraction=TEST_FRACTION):
    df = df.sort_values("date").reset_index(drop=True)
    split_idx = int(len(df) * (1 - test_fraction))
    split_date = df.iloc[split_idx]["date"]
    train = df[df["date"] < split_date]
    test = df[df["date"] >= split_date]
    return train, test, split_date


def train_discipline(df, discipline):
    df = df[df["discipline"] == discipline].copy()
    train_raw, test_raw, split_date = chronological_split(df)

    # augment only the training set - test set stays in its original,
    # un-mirrored form so evaluation reflects real prediction conditions
    train_aug = augment_symmetric(train_raw)

    X_train, y_train = train_aug[FEATURE_COLS], train_aug["label_p1_win"]
    X_test, y_test = test_raw[FEATURE_COLS], test_raw["label_p1_win"]

    model = XGBClassifier(
        n_estimators=300, max_depth=3, learning_rate=0.03,
        subsample=0.8, colsample_bytree=0.8,
        eval_metric="logloss", random_state=42,
    )
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    probs = model.predict_proba(X_test)[:, 1]

    acc = accuracy_score(y_test, preds)
    ll = log_loss(y_test, probs)
    auc = roc_auc_score(y_test, probs)

    # baseline: naive Elo-only rule (favorite = higher current Elo)
    elo_baseline_preds = (test_raw["elo_diff"] > 0).astype(int)
    elo_baseline_acc = accuracy_score(y_test, elo_baseline_preds)

    # baseline: logistic regression on same features (simpler benchmark)
    lr = LogisticRegression(max_iter=1000)
    lr.fit(X_train, y_train)
    lr_acc = accuracy_score(y_test, lr.predict(X_test))

    print(f"\n=== {discipline} ===")
    print(f"Train: {len(train_raw)} matches (x2 augmented = {len(train_aug)}) "
          f"| Test: {len(test_raw)} matches (split at {split_date.date()})")
    print(f"XGBoost      -> accuracy: {acc:.3f} | log_loss: {ll:.3f} | AUC: {auc:.3f}")
    print(f"Logistic Reg -> accuracy: {lr_acc:.3f}")
    print(f"Elo-only baseline (pick higher current rating) -> accuracy: {elo_baseline_acc:.3f}")

    importances = pd.Series(model.feature_importances_, index=FEATURE_COLS).sort_values(ascending=False)
    print("Feature importances:")
    print(importances.round(3).to_string())

    joblib.dump(model, f"{MODEL_DIR}/model_{discipline}.joblib")
    return model


def main():
    df = pd.read_csv(FEATURES_PATH, parse_dates=["date"], date_format="ISO8601")
    for discipline in ["MS", "WS"]:
        train_discipline(df, discipline)


if __name__ == "__main__":
    main()
