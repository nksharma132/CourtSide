# BWF Singles Predictor

Win-prediction system for BWF Men's Singles (MS) and Women's Singles (WS),
built from your scraped `bwf_singles_master.csv`. Tracks Elo ratings and
player records, predicts upcoming fixtures, and lets you feed back real
results as a tournament happens so ratings/records/predictions all update
live.

## What's in here

```
data/               cleaned match data + generated ratings/records/features
models/              trained prediction models (one per discipline)
src/                 the data pipeline (cleaning, Elo engine, feature building, training)
backend/             FastAPI app that serves the live predict/feedback loop
frontend/            React (Vite) dashboard
requirements.txt     Python deps for src/ and backend/
```

## How it works

1. **`src/clean_data.py`** — parses dates (recovering year from the tournament
   name), infers winners for retired/walkover matches from partial scores,
   normalizes a few player-name scraping typos, sorts everything
   chronologically.
2. **`src/elo_engine.py`** — classic Elo, separate rating pools for MS/WS,
   K-factor scaled by tournament tier (Super 300 → 24, up to Finals → 40).
   Replays full history to produce current ratings.
3. **`src/build_player_records.py`** — builds the per-player record store
   (Elo, peak Elo, W/L, recent form, nationality, full rating trend).
4. **`src/build_features.py`** — builds leakage-free training features
   (pre-match Elo diff, recent form, head-to-head, rest days, tournament
   tier) by replaying matches chronologically.
5. **`src/train_model.py`** — evaluates model choices with a chronological
   holdout split (not random — avoids leaking future Elo into training).
6. **`src/finalize_models.py`** — retrains the chosen models (Logistic
   Regression for MS, XGBoost for WS) on the full dataset for production use.
7. **`src/live_state.py`** — the stateful engine the backend uses: replays
   history on startup, serves live predictions, and applies new results
   (updating Elo, records, and appending to the persisted match log).

## Running it

### 1. Backend (FastAPI)

```bash
pip install -r requirements.txt --break-system-packages   # or use a venv
cd backend
uvicorn main:app --reload --port 8000
```

This loads `data/matches_clean.csv` and replays the full history on startup
(takes a couple seconds), then serves the API at `http://localhost:8000`.

Endpoints:
- `GET /players/{MS|WS}` — ranked list of all players + records
- `GET /players/{MS|WS}/{player_name}` — single player detail + Elo trend
- `POST /predict` — `{discipline, player_1, player_2, tournament_type, round}` → win probabilities
- `POST /result` — same fields + `winner` (1 or 2) → records the result, updates everything

### 2. Frontend (React)

```bash
cd frontend
npm install
npm run dev
```

Opens at `http://localhost:5173`. Requires the backend running at
`localhost:8000` (CORS is already open for local dev).

### Re-running the pipeline on new/updated scraped data

Drop your new `bwf_singles_master.csv` into `data/`, then:

```bash
cd src
python3 clean_data.py
python3 elo_engine.py
python3 build_player_records.py
python3 build_features.py
python3 finalize_models.py
```

Restart the backend afterward so it picks up the refreshed files.

## Design notes / known trade-offs

- **~1.2% of matches were dropped** during cleaning — walkovers/retirements
  with no recoverable score information to infer a winner from.
- **Model accuracy**: MS ~68-70% (Logistic Regression), WS ~78%
  (XGBoost), both beating an Elo-only baseline. MS is a notably deeper,
  harder-to-predict field than WS over this period — that's a property of
  the sport in this window, not a modeling gap.
- **New players** (not in the historical CSV) are handled gracefully:
  they default to Elo 1500 with no match history, so you can predict
  fixtures involving players who haven't played on tour yet in this dataset.
- **Retraining**: submitting results updates Elo/records live, but the
  prediction *model* itself isn't retrained automatically — run
  `finalize_models.py` again periodically (e.g. after each tournament) to
  fold new results into the model, not just the Elo ratings.
