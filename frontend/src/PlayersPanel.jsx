import { useMemo, useState } from "react";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import { api } from "./api.js";

export default function PlayersPanel({ discipline, players }) {
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return players;
    return players.filter((p) => p.name.toLowerCase().includes(q));
  }, [search, players]);

  async function openPlayer(name) {
    setSelected(name);
    setLoadingDetail(true);
    try {
      const d = await api.getPlayer(discipline, name);
      setDetail(d);
    } finally {
      setLoadingDetail(false);
    }
  }

  const chartData = detail?.elo_trend?.map(([date, elo]) => ({ date, elo })) || [];

  return (
    <div>
      <input
        className="search-bar"
        placeholder="Search players..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />

      {selected && (
        <div className="player-detail">
          <div className="player-detail-header">
            <h2>{selected}</h2>
            <button className="close-btn" onClick={() => setSelected(null)}>
              Close
            </button>
          </div>

          {loadingDetail && <div className="loading">Loading...</div>}

          {detail && !loadingDetail && (
            <>
              <div className="stat-row">
                <div className="stat-cell">
                  <span className="k">Current Elo</span>
                  <span className="v">{detail.current_elo?.toFixed(0)}</span>
                </div>
                <div className="stat-cell">
                  <span className="k">Peak Elo</span>
                  <span className="v">{detail.peak_elo?.toFixed(0)}</span>
                </div>
                <div className="stat-cell">
                  <span className="k">Record</span>
                  <span className="v">
                    {detail.wins}-{detail.losses}
                  </span>
                </div>
                <div className="stat-cell">
                  <span className="k">Win %</span>
                  <span className="v">{detail.win_pct}%</span>
                </div>
                <div className="stat-cell">
                  <span className="k">Matches</span>
                  <span className="v">{detail.matches_played}</span>
                </div>
                <div className="stat-cell">
                  <span className="k">Nation</span>
                  <span className="v">{detail.nationality}</span>
                </div>
              </div>

              {chartData.length > 1 && (
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={chartData}>
                    <XAxis
                      dataKey="date"
                      tick={{ fill: "#8ea6bc", fontSize: 10 }}
                      tickFormatter={(d) => d.slice(0, 7)}
                      minTickGap={40}
                    />
                    <YAxis
                      domain={["dataMin - 30", "dataMax + 30"]}
                      tick={{ fill: "#8ea6bc", fontSize: 10 }}
                      width={40}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "#082741",
                        border: "1px solid rgba(245,243,234,0.15)",
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="elo"
                      stroke="#d9a94f"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </>
          )}
        </div>
      )}

      <div className="player-list">
        {filtered.length === 0 && <div className="empty-msg">No players match your search.</div>}
        {filtered.map((p, idx) => (
          <div key={p.name} className="player-row" onClick={() => openPlayer(p.name)}>
            <div className="player-row-left">
              <span className="player-rank">{idx + 1}</span>
              <span className="player-name">{p.name}</span>
              <span className="player-nat">{p.nationality}</span>
            </div>
            <div className="player-row-right">
              <div className="form-dots">
                {(p.recent_form || "")
                  .slice(-5)
                  .split("")
                  .map((r, i) => (
                    <span key={i} className={`form-dot ${r}`} />
                  ))}
              </div>
              <span className="player-record">
                {p.wins}-{p.losses} ({p.win_pct}%)
              </span>
              <span className="player-elo-badge">{p.current_elo?.toFixed(0)}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
