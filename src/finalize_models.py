"""
Train the final production models on the FULL historical dataset (not just
the train split) - we already validated the approach via chronological
holdout in train_model.py, so now we use all available data for the models
that will actually serve predictions.

Chosen architecture (based on holdout evaluation):
- MS: Logistic Regression (scaled) - simplest model, best holdout accuracy
- WS: XGBoost - best holdout accuracy for this discipline
"""
import json
import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

FEATURES_PATH = "../data/features.csv"
MODEL_DIR = "../models"

FEATURE_COLS = [
    "elo_diff", "form_diff", "h2h_diff", "h2h_total",
    "experience_diff", "rest_diff", "tournament_tier", "round_order",
]

MODEL_CHOICE = {"MS": "logistic_regression", "WS": "xgboost"}


def augment_symmetric(df):
    mirrored = df.copy()
    for col in ["elo_diff", "form_diff", "h2h_diff", "experience_diff", "rest_diff"]:
        mirrored[col] *= -1
    mirrored["label_p1_win"] = 1 - mirrored["label_p1_win"]
    return pd.concat([df, mirrored], ignore_index=True)


def main():
    df = pd.read_csv(FEATURES_PATH, parse_dates=["date"], date_format="ISO8601")

    for discipline, choice in MODEL_CHOICE.items():
        disc_df = augment_symmetric(df[df["discipline"] == discipline])
        X, y = disc_df[FEATURE_COLS], disc_df["label_p1_win"]

        if choice == "logistic_regression":
            model = Pipeline([
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000)),
            ])
        else:
            model = XGBClassifier(
                n_estimators=300, max_depth=3, learning_rate=0.03,
                subsample=0.8, colsample_bytree=0.8,
                eval_metric="logloss", random_state=42,
            )

        model.fit(X, y)
        joblib.dump(model, f"{MODEL_DIR}/model_{discipline}.joblib")
        print(f"{discipline}: trained {choice} on {len(disc_df)} rows (incl. augmentation) -> saved")

    with open(f"{MODEL_DIR}/model_metadata.json", "w") as f:
        json.dump({"feature_cols": FEATURE_COLS, "model_choice": MODEL_CHOICE}, f, indent=2)
    print("Saved model_metadata.json")


if __name__ == "__main__":
    main()
