const BASE_URL = "http://localhost:8000";

async function request(path, options) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  getPlayers: (discipline) => request(`/players/${discipline}`),
  getPlayer: (discipline, name) => request(`/players/${discipline}/${encodeURIComponent(name)}`),
  getTournamentTiers: () => request("/tournament-tiers"),
  getRounds: () => request("/rounds"),
  predict: (payload) => request("/predict", { method: "POST", body: JSON.stringify(payload) }),
  submitResult: (payload) => request("/result", { method: "POST", body: JSON.stringify(payload) })
};
