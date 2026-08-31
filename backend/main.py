"""
FastAPI backend for the BWF Singles Predictor.

Endpoints:
  GET  /players/{discipline}                  - list all players + records
  GET  /players/{discipline}/{player_name}    - single player detail
  POST /predict                               - predict a fixture's winner
  POST /result                                - submit a completed match result
  GET  /tournament-tiers                      - list valid tournament_type strings
  GET  /rounds                                - list valid round strings
"""
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from live_state import live_state, TIER_ORDER, ROUND_ORDER

app = FastAPI(title="BWF Singles Predictor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictRequest(BaseModel):
    discipline: str  # "MS" or "WS"
    player_1: str
    player_2: str
    tournament_type: str
    round: str


class ResultRequest(BaseModel):
    discipline: str
    player_1: str
    player_2: str
    winner: int  # 1 or 2
    tournament: str
    tournament_type: str
    round: str
    date: Optional[str] = None  # ISO date string; defaults to now

@app.get("/")
def root():
    return {"status": "ok", "message": "BWF Singles Predictor API"}


@app.get("/tournament-tiers")
def tournament_tiers():
    return list(TIER_ORDER.keys())


@app.get("/rounds")
def rounds():
    return list(ROUND_ORDER.keys())


@app.get("/players/{discipline}")
def get_players(discipline: str):
    if discipline not in ("MS", "WS"):
        raise HTTPException(400, "discipline must be 'MS' or 'WS'")
    players = live_state.list_players(discipline)
    # return as a sorted list (by current Elo desc) for easy frontend rendering
    out = [{"name": name, **stats} for name, stats in players.items()]
    out.sort(key=lambda p: p.get("current_elo") or 0, reverse=True)
    return out


@app.get("/players/{discipline}/{player_name}")
def get_player(discipline: str, player_name: str):
    if discipline not in ("MS", "WS"):
        raise HTTPException(400, "discipline must be 'MS' or 'WS'")
    player = live_state.get_player(discipline, player_name)
    if player is None:
        raise HTTPException(404, f"Player '{player_name}' not found in {discipline}")
    return {"name": player_name, **player}


@app.post("/predict")
def predict(req: PredictRequest):
    if req.discipline not in ("MS", "WS"):
        raise HTTPException(400, "discipline must be 'MS' or 'WS'")
    try:
        return live_state.predict(
            req.discipline, req.player_1, req.player_2, req.tournament_type, req.round
        )
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/result")
def submit_result(req: ResultRequest):
    if req.discipline not in ("MS", "WS"):
        raise HTTPException(400, "discipline must be 'MS' or 'WS'")
    if req.winner not in (1, 2):
        raise HTTPException(400, "winner must be 1 or 2")
    try:
        return live_state.submit_result(
            req.discipline, req.player_1, req.player_2, req.winner,
            req.tournament, req.tournament_type, req.round, req.date,
        )
    except Exception as e:
        raise HTTPException(500, str(e))