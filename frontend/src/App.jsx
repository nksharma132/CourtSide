import { useEffect, useState } from "react";
import { api } from "./api.js";
import PredictPanel from "./PredictPanel.jsx";
import PlayersPanel from "./PlayersPanel.jsx";

export default function App() {
  const [discipline, setDiscipline] = useState("MS");
  const [tab, setTab] = useState("predict");
  const [players, setPlayers] = useState([]);
  const [tiers, setTiers] = useState([]);
  const [rounds, setRounds] = useState([]);
  const [loadError, setLoadError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setLoadError(null);
    Promise.all([
      api.getPlayers(discipline),
      tiers.length ? Promise.resolve(tiers) : api.getTournamentTiers(),
      rounds.length ? Promise.resolve(rounds) : api.getRounds(),
    ])
      .then(([playersRes, tiersRes, roundsRes]) => {
        if (cancelled) return;
        setPlayers(playersRes);
        setTiers(tiersRes);
        setRounds(roundsRes);
      })
      .catch((err) => {
        if (!cancelled) setLoadError(err.message);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [discipline]);

  return (
    <div>
      <header className="app-header">
        <div>
          <h1 className="app-title">
            COURT<span>SIDE</span>
          </h1>
          <div className="app-subtitle">BWF Singles win predictor &amp; Elo rating tracker</div>
        </div>
        <div className="discipline-toggle">
          <button
            className={discipline === "MS" ? "active" : ""}
            onClick={() => setDiscipline("MS")}
          >
            Men&apos;s Singles
          </button>
          <button
            className={discipline === "WS" ? "active" : ""}
            onClick={() => setDiscipline("WS")}
          >
            Women&apos;s Singles
          </button>
        </div>
      </header>

      <nav className="tab-nav">
        <button className={tab === "predict" ? "active" : ""} onClick={() => setTab("predict")}>
          Predict a fixture
        </button>
        <button className={tab === "players" ? "active" : ""} onClick={() => setTab("players")}>
          Player records
        </button>
      </nav>

      {loadError && (
        <div className="error-msg">
          Couldn&apos;t reach the API at localhost:8000 — make sure the backend is running
          (see README). Details: {loadError}
        </div>
      )}

      {!loadError && tab === "predict" && (
        <PredictPanel
          discipline={discipline}
          players={players}
          tiers={tiers}
          rounds={rounds}
          onResultSubmitted={() => api.getPlayers(discipline).then(setPlayers)}
        />
      )}

      {!loadError && tab === "players" && (
        <PlayersPanel discipline={discipline} players={players} />
      )}
    </div>
  );
}
