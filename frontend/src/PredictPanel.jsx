import { useState } from "react";
import { api } from "./api.js";

export default function PredictPanel({ discipline, players, tiers, rounds, onResultSubmitted }) {
  const [p1, setP1] = useState("");
  const [p2, setP2] = useState("");
  const [tier, setTier] = useState(tiers[0] || "");
  const [round, setRound] = useState(rounds[0] || "");
  const [tournamentName, setTournamentName] = useState("");
  const [prediction, setPrediction] = useState(null);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [confirmed, setConfirmed] = useState(null);

  const playerByName = (name) => players.find((p) => p.name === name);

  async function handlePredict() {
    setError(null);
    setPrediction(null);
    setConfirmed(null);
    if (!p1 || !p2 || p1 === p2) {
      setError("Pick two different players.");
      return;
    }
    try {
      const res = await api.predict({
        discipline,
        player_1: p1,
        player_2: p2,
        tournament_type: tier || tiers[0],
        round: round || rounds[0],
      });
      setPrediction(res);
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleSubmitResult(winner) {
    if (!prediction) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.submitResult({
        discipline,
        player_1: p1,
        player_2: p2,
        winner,
        tournament: tournamentName || "Untitled fixture",
        tournament_type: tier || tiers[0],
        round: round || rounds[0],
      });
      setConfirmed(winner === 1 ? p1 : p2);
      onResultSubmitted?.();
      // re-predict for a fresh Elo snapshot after the update
      const refreshed = await api.predict({
        discipline,
        player_1: p1,
        player_2: p2,
        tournament_type: tier || tiers[0],
        round: round || rounds[0],
      });
      setPrediction(refreshed);
    } catch (e) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  }

  const p1Data = playerByName(p1);
  const p2Data = playerByName(p2);
  const p1Pct = prediction ? Math.round(prediction.player_1_win_probability * 100) : null;
  const p2Pct = prediction ? Math.round(prediction.player_2_win_probability * 100) : null;

  return (
    <div>
      <div className="match-context">
        <input
          className="player-select"
          style={{ maxWidth: 260 }}
          placeholder="Tournament name (optional)"
          value={tournamentName}
          onChange={(e) => setTournamentName(e.target.value)}
        />
        <select value={tier} onChange={(e) => setTier(e.target.value)}>
          {tiers.map((t) => (
            <option key={t} value={t}>
              {t.replace("HSBC BWF World Tour ", "")}
            </option>
          ))}
        </select>
        <select value={round} onChange={(e) => setRound(e.target.value)}>
          {rounds.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
      </div>

      <div className="matchup">
        <div className="player-card">
          <label>Player 1</label>
          <select className="player-select" value={p1} onChange={(e) => setP1(e.target.value)}>
            <option value="">Select player...</option>
            {players.map((p) => (
              <option key={p.name} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
          {p1Data && (
            <div className="player-elo-preview">
              <span className="label">Current Elo</span>
              {p1Data.current_elo?.toFixed(0)}
            </div>
          )}
        </div>

        <div className="net-divider">
          <div className="net-vs">VS</div>
        </div>

        <div className="player-card">
          <label>Player 2</label>
          <select className="player-select" value={p2} onChange={(e) => setP2(e.target.value)}>
            <option value="">Select player...</option>
            {players.map((p) => (
              <option key={p.name} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
          {p2Data && (
            <div className="player-elo-preview">
              <span className="label">Current Elo</span>
              {p2Data.current_elo?.toFixed(0)}
            </div>
          )}
        </div>
      </div>

      <button className="predict-btn" onClick={handlePredict}>
        Predict winner
      </button>

      {error && <div className="error-msg">{error}</div>}

      {prediction && (
        <div className="result-card">
          <h3 className="result-heading">
            {prediction.predicted_winner} favored
          </h3>
          <div className="result-sub">
            {tournamentName || "This fixture"} · {round || rounds[0]}
          </div>

          <div className="prob-bar-track">
            <div className="prob-bar-fill-left" style={{ width: `${p1Pct}%` }} />
            <div className="prob-bar-fill-right" style={{ width: `${p2Pct}%` }} />
          </div>
          <div className="prob-labels">
            <span className="p1">{p1} — {p1Pct}%</span>
            <span className="p2">{p2} — {p2Pct}%</span>
          </div>

          <div className="feature-grid">
            <div className="feature-cell">
              <span className="k">Elo diff</span>
              <span className="v">{prediction.features_used.elo_diff.toFixed(0)}</span>
            </div>
            <div className="feature-cell">
              <span className="k">H2H record</span>
              <span className="v">{prediction.features_used.h2h_total} played</span>
            </div>
            <div className="feature-cell">
              <span className="k">Form diff</span>
              <span className="v">{(prediction.features_used.form_diff * 100).toFixed(0)}%</span>
            </div>
            <div className="feature-cell">
              <span className="k">Rest diff</span>
              <span className="v">{prediction.features_used.rest_diff}d</span>
            </div>
          </div>

          <div className="result-submit">
            <h4>After the match happens — who actually won?</h4>
            <div className="winner-buttons">
              <button disabled={submitting} onClick={() => handleSubmitResult(1)}>
                {p1} won
              </button>
              <button disabled={submitting} onClick={() => handleSubmitResult(2)}>
                {p2} won
              </button>
            </div>
            {confirmed && (
              <div className="confirmation">
                Recorded — {confirmed} wins. Elo ratings and player records updated.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
