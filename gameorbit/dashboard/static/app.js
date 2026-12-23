"use strict";
const state = { view: "home", query: "", category: "", games: [], running: new Set(), launching: new Set() };
const $ = (sel) => document.querySelector(sel);
const grid = $("#grid"), featured = $("#featured"), emptyEl = $("#empty");

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(t._h); t._h = setTimeout(() => (t.hidden = true), 3200);
}
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
async function api(path, opts = {}) {
  let res;
  try {
    res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  } catch {
    // Network failure (e.g. embedded in a no-network preview, or the
    // dashboard server is not running): say so instead of "Failed to fetch".
    throw new Error("Cannot reach the dashboard server — open the dashboard in your browser at its URL.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.status === 204 ? null : res.json().catch(() => null);
}
function gradientFor(id) {
  let h = 0; for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return `linear-gradient(135deg, hsl(${h} 70% 42%), hsl(${(h + 60) % 360} 75% 55%))`;
}
function visibleGames() {
  const q = state.query.trim().toLowerCase();
  return state.games.filter((g) =>
    (!state.category || g.category === state.category) &&
    (!q || (g.name + " " + g.description + " " + g.category).toLowerCase().includes(q)));
}

function cardHtml(g) {
  const running = g.running || state.running.has(g.id);
  return `<article class="card" tabindex="0" data-id="${escapeHtml(g.id)}" role="button" aria-label="Play ${escapeHtml(g.name)}">
    <div class="cover" style="${g.cover ? "" : `background:${gradientFor(g.id)}`}">
      ${g.cover ? `<img src="${escapeHtml(g.cover_data || `/api/games/${g.id}/cover`)}" alt="" onerror="this.remove()">` : ""}
      <span class="cat">${escapeHtml(g.category)}</span>
    </div>
    <div class="card-body">
      <h3>${escapeHtml(g.name)}</h3>
      <p>${escapeHtml(g.description || "No description yet.")}</p>
      <div class="card-actions">
        ${running
          ? `<button class="btn danger" data-action="stop">■ Stop</button><span class="status running">Running</span>`
          : state.launching.has(g.id)
            ? `<button class="btn primary" disabled>⏳ Launching…</button>`
            : `<button class="btn primary" data-action="play">▶ Play</button>`}
        <button class="gear-btn" data-action="settings" aria-label="Settings for ${escapeHtml(g.name)}">⚙️</button>
        <button class="fav-btn ${g.favorited ? "fav" : ""}" data-action="fav" aria-label="Favorite">${g.favorited ? "★" : "☆"}</button>
      </div>
    </div>
  </article>`;
}

function render() {
  const games = visibleGames();
  const prefs = state._prefs || {};
  const recentIds = (prefs.recently_played || []).map((r) => r.game_id);
  const favIds = prefs.favorites || [];
  const byId = new Map(state.games.map((g) => [g.id, g]));
  let shown = games;
  if (state.view === "favorites") shown = games.filter((g) => g.favorited);
  if (state.view === "recent") shown = recentIds.map((id) => byId.get(id)).filter(Boolean);
  if (state.view === "my") {
    const ids = new Set([...favIds, ...recentIds]);
    shown = games.filter((g) => ids.has(g.id));
  }
  if (state.view === "settings") {
    featured.innerHTML = ""; grid.innerHTML = ""; $("#welcome").innerHTML = ""; $("#recent-strip").innerHTML = "";
    $("#categories").style.display = "none";
    $("#settings-view").hidden = false; renderSettingsView(); return;
  }
  $("#settings-view").hidden = true;
  $("#categories").style.display = state.view === "explore" || state.view === "home" ? "" : "none";

  const recentGames = recentIds.map((id) => byId.get(id)).filter(Boolean);
  if (state.view === "home") {
    $("#welcome").innerHTML = `<div class="welcome"><h2>🎮 Welcome to GameOrbit</h2>
      <p>Pick a game below and press Play — it opens in its own window. Use ⚙️ to customize it, live.</p>
      <p class="stats"><span>${state.games.length} game${state.games.length === 1 ? "" : "s"}</span>
      <span>● ${state.running.size} running</span><span>★ ${favIds.length} favorites</span></p></div>`;
    $("#recent-strip").innerHTML = recentGames.length
      ? `<h3 class="section-title">🕘 Recently Played</h3><div class="recent-row">` +
        recentGames.map((g) => `<button class="recent-chip" data-recent="${escapeHtml(g.id)}">${escapeHtml(g.name)}</button>`).join("") + `</div>`
      : "";
  } else {
    $("#welcome").innerHTML = ""; $("#recent-strip").innerHTML = "";
  }

  if (state.view === "home" && games.length) {
    const f = games[0];
    featured.innerHTML = `<div class="featured" style="background:${f.cover ? `linear-gradient(120deg,#232c4a,#3a2a5e)` : gradientFor(f.id)}">
      ${f.cover ? `<img class="featured-art" src="${escapeHtml(f.cover_data || `/api/games/${f.id}/cover`)}" alt="" onerror="this.remove()">` : ""}
      <span class="status">⭐ Featured Game</span><h2>${escapeHtml(f.name)}</h2>
      <p>${escapeHtml(f.description || "")}</p>
      <button class="btn primary" data-play="${escapeHtml(f.id)}">▶ Play ${escapeHtml(f.name)}</button>
      <button class="btn ghost" data-settings-for="${escapeHtml(f.id)}">⚙️ Customize</button></div>`;
  } else featured.innerHTML = "";

  grid.innerHTML = shown.map(cardHtml).join("");
  const isGlobalEmpty = state.games.length === 0;
  emptyEl.hidden = !(shown.length === 0);
  $("#empty-title").textContent = isGlobalEmpty ? "Your game library is empty"
    : state.view === "favorites" ? "No favorites yet"
    : state.view === "recent" ? "Nothing played yet"
    : state.view === "my" ? "My Games is empty"
    : "No games match your search";
  $("#empty-text").textContent = isGlobalEmpty
    ? "No games have been registered yet. When a game is added to the library it will appear here automatically — no configuration needed."
    : "Try a different search, or play/favorite a game and it will show up here.";
  $("#game-count").textContent = `${state.games.length} game${state.games.length === 1 ? "" : "s"}`;
}

function renderCategories() {
  const cats = ["All", ...state._categories];
  $("#categories").innerHTML = cats.map((c) =>
    `<button class="chip ${state.category === (c === "All" ? "" : c) ? "active" : ""}" data-cat="${escapeHtml(c)}">${escapeHtml(c)}</button>`).join("");
}

function applyState(s) {
  state.games = s.games; state._categories = s.categories; state._prefs = s;
  state.games.forEach((g) => g.running && state.running.add(g.id));
  applyTheme(s.theme, s.themes);
  renderCategories(); render();
  const pref = $("#pref-open-browser");
  if (pref) pref.checked = s.preferences?.open_browser ?? true;
}
async function loadState() {
  try {
    applyState(await api("/api/state"));
  } catch (e) {
    // No-network embed (e.g. sandboxed iframe preview): render from the
    // bootstrap data embedded in the page instead of staying empty.
    if (window.__GAMEORBIT_BOOTSTRAP__) {
      state.offline = true;
      applyState(window.__GAMEORBIT_BOOTSTRAP__);
      const el = $("#conn-status");
      if (el) { el.textContent = "● offline preview"; el.className = "conn bad"; }
      toast("Preview mode: games listed, but launching needs the dashboard in your browser.");
      return;
    }
    throw e;
  }
}
function applyTheme(id, themes) {
  const t = (themes || []).find((x) => x.id === id);
  if (!t) return;
  const root = document.documentElement;
  for (const [k, v] of Object.entries(t.variables)) root.style.setProperty(k, v);
  document.querySelectorAll(".theme-btn").forEach((b) => b.classList.toggle("active", b.dataset.theme === id));
}

async function play(id) {
  if (state.launching.has(id)) return;
  state.launching.add(id); render();
  try {
    await api(`/api/games/${encodeURIComponent(id)}/launch`, { method: "POST" });
    state.running.add(id); toast("Game launched — check the new window.");
  } catch (e) { toast(e.message); }
  finally { state.launching.delete(id); refresh(); }
}
async function stop(id) {
  try { await api(`/api/games/${encodeURIComponent(id)}/stop`, { method: "POST" });
    state.running.delete(id); toast("Game stopped."); refresh(); }
  catch (e) { toast(e.message); }
}
async function toggleFav(id) {
  try {
    const r = await api(`/api/games/${encodeURIComponent(id)}/favorite`, { method: "POST" });
    const g = state.games.find((x) => x.id === id); if (g) g.favorited = r.favorited;
    render();
  } catch (e) { toast(e.message); }
}

function groupedFormHtml(definitions, values) {
  if (!definitions.length) return `<p class="muted">This game does not expose any settings yet.</p>`;
  const order = [], groups = new Map();
  for (const d of definitions) {
    const g = d.group || "General";
    if (!groups.has(g)) { groups.set(g, []); order.push(g); }
    groups.get(g).push(d);
  }
  return order.map((g) => `<fieldset class="settings-group"><legend>${escapeHtml(g)}</legend>` +
    groups.get(g).map((d) => fieldHtml(d, values[d.key]) +
      (d.description ? `<p class="hint">${escapeHtml(d.description)}</p>` : "")).join("") + `</fieldset>`).join("");
}

function fieldHtml(defn, value) {
  const v = value ?? defn.default;
  switch (defn.type) {
    case "boolean": return `<label class="field"><input type="checkbox" data-key="${defn.key}" ${v ? "checked" : ""}> ${escapeHtml(defn.label)}</label>`;
    case "choice": return `<label class="field">${escapeHtml(defn.label)}<select data-key="${defn.key}">${defn.options.map((o) => `<option ${o === v ? "selected" : ""}>${escapeHtml(o)}</option>`).join("")}</select></label>`;
    case "range": return `<label class="field">${escapeHtml(defn.label)} <span class="hint">${defn.minimum ?? ""} – ${defn.maximum ?? ""}</span><input type="range" min="${defn.minimum}" max="${defn.maximum}" value="${v}" data-key="${defn.key}"></label>`;
    case "number": return `<label class="field">${escapeHtml(defn.label)}<input type="number" value="${v}" data-key="${defn.key}"></label>`;
    case "color": return `<label class="field">${escapeHtml(defn.label)}<input type="color" value="${escapeHtml(v)}" data-key="${defn.key}"></label>`;
    default: return `<label class="field">${escapeHtml(defn.label)}<input type="text" value="${escapeHtml(v)}" data-key="${defn.key}"></label>`;
  }
}
async function openSettings(gameId) {
  const dlg = $("#settings-dialog");
  $("#dialog-title").textContent = `⚙️ ${gameId} settings`;
  $("#dialog-msg").textContent = "";
  try {
    const data = await api(`/api/games/${encodeURIComponent(gameId)}/settings`);
    $("#dialog-form").innerHTML = groupedFormHtml(data.definitions, data.values);
    dlg.dataset.game = gameId; dlg.showModal();
  } catch (e) { toast(e.message); }
}
function readForm(form) {
  const patch = {};
  form.querySelectorAll("[data-key]").forEach((el) => {
    if (el.type === "checkbox") patch[el.dataset.key] = el.checked;
    else if (el.type === "range" || el.type === "number") patch[el.dataset.key] = Number(el.value);
    else patch[el.dataset.key] = el.value;
  });
  return patch;
}
async function renderSettingsView() {
  const sel = $("#settings-game");
  sel.innerHTML = state.games.map((g) => `<option value="${escapeHtml(g.id)}">${escapeHtml(g.name)}</option>`).join("");
  if (!state.games.length) { $("#settings-form").innerHTML = `<p class="muted">No games registered yet — settings will appear here once a game supports them.</p>`; return; }
  await fillGameSettings(sel.value);
  sel.onchange = () => fillGameSettings(sel.value);
}
async function fillGameSettings(gameId) {
  if (!gameId) return;
  const data = await api(`/api/games/${encodeURIComponent(gameId)}/settings`);
  $("#settings-form").innerHTML = groupedFormHtml(data.definitions, data.values);
  loadSavedThemes(gameId);
}
async function loadSavedThemes(gameId) {
  const list = await api(`/api/games/${encodeURIComponent(gameId)}/saved-themes`);
  $("#saved-theme-list").innerHTML = list.length ? list.map((name) =>
    `<span class="saved-theme">💾 ${escapeHtml(name)}
      <button class="btn ghost" data-load-theme="${escapeHtml(name)}">Load</button>
      <button class="btn ghost" data-delete-theme="${escapeHtml(name)}">✕</button></span>`).join("")
    : `<span class="muted">No saved themes yet.</span>`;
}
async function loadThemes() {
  const themes = await api("/api/themes");
  $("#theme-list").innerHTML = themes.map((t) =>
    // Paint each swatch in its own theme's colours so a light theme stays
    // legible while the current theme is dark (and vice versa).
    `<button class="theme-btn" data-theme="${escapeHtml(t.id)}" style="background:${t.variables["--surface-2"]};color:${t.variables["--text"]};border-color:${t.variables["--accent"]}">${escapeHtml(t.name)}</button>`).join("");
}
function refresh() { loadState().catch((e) => toast(e.message)); }

// ---- events ----
document.querySelectorAll(".nav-btn").forEach((b) => b.addEventListener("click", () => {
  state.view = b.dataset.view;
  document.querySelectorAll(".nav-btn").forEach((x) => x.classList.toggle("active", x === b));
  $("#view-title").textContent = b.textContent.trim();
  $("#sidebar").classList.remove("open");
  render();
}));
$("#menu-btn").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
$("#search").addEventListener("input", (e) => { state.query = e.target.value; render(); });
$("#categories").addEventListener("click", (e) => {
  if (e.target.dataset.cat === undefined) return;
  state.category = e.target.dataset.cat === "All" ? "" : e.target.dataset.cat;
  renderCategories(); render();
});
grid.addEventListener("click", async (e) => {
  const actionBtn = e.target.closest("[data-action]");
  const card = e.target.closest(".card");
  if (actionBtn) {
    e.stopPropagation();
    const id = actionBtn.closest(".card").dataset.id;
    if (actionBtn.dataset.action === "play") play(id);
    if (actionBtn.dataset.action === "stop") stop(id);
    if (actionBtn.dataset.action === "fav") toggleFav(id);
    if (actionBtn.dataset.action === "settings") openSettings(id);
    return;
  }
  if (card && !state.running.has(card.dataset.id)) play(card.dataset.id);
});
grid.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.classList.contains("card")) play(e.target.dataset.id);
});
featured.addEventListener("click", (e) => {
  if (e.target.dataset.play) play(e.target.dataset.play);
  if (e.target.dataset.settingsFor) openSettings(e.target.dataset.settingsFor);
});
$("#recent-strip").addEventListener("click", (e) => {
  if (e.target.dataset.recent && !state.running.has(e.target.dataset.recent)) play(e.target.dataset.recent);
});
$("#dialog-save").addEventListener("click", async () => {
  const id = $("#settings-dialog").dataset.game;
  try {
    await api(`/api/games/${encodeURIComponent(id)}/settings`, { method: "PUT", body: JSON.stringify(readForm($("#dialog-form"))) });
    $("#dialog-msg").textContent = "✓ Saved";
    toast("Settings saved.");
  } catch (e) { $("#dialog-msg").textContent = e.message; }
});
$("#dialog-reset").addEventListener("click", async () => {
  const id = $("#settings-dialog").dataset.game;
  const data = await api(`/api/games/${encodeURIComponent(id)}/settings/reset`, { method: "POST" });
  const fresh = await api(`/api/games/${encodeURIComponent(id)}/settings`);
  $("#dialog-form").innerHTML = groupedFormHtml(fresh.definitions, data.values);
  $("#dialog-msg").textContent = "Reset to defaults.";
});
$("#settings-save").addEventListener("click", async () => {
  const id = $("#settings-game").value; if (!id) return;
  try {
    await api(`/api/games/${encodeURIComponent(id)}/settings`, { method: "PUT", body: JSON.stringify(readForm($("#settings-form"))) });
    const live = state.running.has(id) ? " — applied live to the running game." : "";
    $("#settings-msg").textContent = "✓ Settings saved." + live;
    toast("Settings saved." + live);
  } catch (e) { $("#settings-msg").textContent = e.message; }
});

$("#saved-theme-save").addEventListener("click", async () => {
  const id = $("#settings-game").value, name = $("#saved-theme-name").value.trim();
  if (!id || !name) { $("#saved-theme-msg").textContent = "Enter a theme name first."; return; }
  try {
    await api(`/api/games/${encodeURIComponent(id)}/saved-themes`, { method: "POST", body: JSON.stringify({ name }) });
    $("#saved-theme-name").value = ""; loadSavedThemes(id);
    $("#saved-theme-msg").textContent = `✓ Saved theme “${name}”.`;
  } catch (e) { $("#saved-theme-msg").textContent = e.message; }
});
$("#saved-theme-list").addEventListener("click", async (e) => {
  const id = $("#settings-game").value; if (!id) return;
  if (e.target.dataset.loadTheme) {
    const r = await api(`/api/games/${encodeURIComponent(id)}/saved-themes/${encodeURIComponent(e.target.dataset.loadTheme)}/apply`, { method: "POST" });
    const fresh = await api(`/api/games/${encodeURIComponent(id)}/settings`);
    $("#settings-form").innerHTML = groupedFormHtml(fresh.definitions, r.values);
    $("#saved-theme-msg").textContent = `✓ Loaded theme “${e.target.dataset.loadTheme}”.`;
  }
  if (e.target.dataset.deleteTheme) {
    await api(`/api/games/${encodeURIComponent(id)}/saved-themes/${encodeURIComponent(e.target.dataset.deleteTheme)}`, { method: "DELETE" });
    loadSavedThemes(id);
  }
});
$("#settings-reset").addEventListener("click", async () => {
  const id = $("#settings-game").value; if (!id) return;
  await api(`/api/games/${encodeURIComponent(id)}/settings/reset`, { method: "POST" });
  await fillGameSettings(id); $("#settings-msg").textContent = "Reset to defaults.";
});
$("#theme-list").addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-theme]"); if (!btn) return;
  const theme = await api("/api/themes", { method: "PUT", body: JSON.stringify({ theme: btn.dataset.theme }) });
  applyTheme(theme.id, [theme]); toast(`Theme: ${theme.name}`);
});
$("#pref-open-browser").addEventListener("change", async (e) => {
  await api("/api/preferences", { method: "PUT", body: JSON.stringify({ open_browser: e.target.checked }) });
  toast("Preference saved.");
});
function connectWs() {
  if (state.offline) return;  // no-network preview: no socket to open
  let ws;
  try {
    ws = new WebSocket(`ws://${location.host}/ws`);
  } catch {
    state.offline = true;
    return;
  }
  ws.onopen = () => { $("#conn-status").textContent = "● connected"; $("#conn-status").className = "conn ok"; };
  ws.onclose = () => { $("#conn-status").textContent = "● reconnecting…"; $("#conn-status").className = "conn bad";
    setTimeout(connectWs, 3000); };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "game_started") state.running.add(msg.game_id);
    if (["game_stopped", "game_exited"].includes(msg.type)) state.running.delete(msg.game_id);
    if (msg.type === "game_crashed") { state.running.delete(msg.game_id); toast(`⚠️ ${msg.game_id} crashed (exit ${msg.exit_code}).`); }
    if (msg.type === "settings_updated") toast(`${msg.game_id} settings updated (v${msg.version}).`);
    if (msg.type.startsWith("game_")) refresh();
  };
}
// Preview/offline mode (sandboxed iframe, no network) cannot reach these
// endpoints. That is expected, not an error: the bootstrap embed already
// rendered the page, so fail quietly instead of polluting the console.
loadThemes().catch(() => {
  const list = $("#theme-list");
  if (list && !list.children.length) {
    list.innerHTML = `<p class="muted">Theme swatches appear when the dashboard server is reachable.</p>`;
  }
});
loadState().catch((e) => toast(e.message));
connectWs();

/* ==========================================================================
   Motion layer — purely decorative. Every piece is skipped when the user has
   prefers-reduced-motion set, and none of it touches state or the API.
   ========================================================================== */
(function initMotion() {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(pointer: fine)").matches;

  /* --- 1. soft glow that follows the cursor across the page --------------- */
  const glow = document.createElement("div");
  glow.id = "cursor-glow";
  glow.setAttribute("aria-hidden", "true");
  document.body.appendChild(glow);

  if (!reduceMotion && finePointer) {
    let frame = null;
    let x = 0, y = 0;
    window.addEventListener("pointermove", (e) => {
      x = e.clientX; y = e.clientY;
      document.body.classList.add("has-cursor");
      if (frame !== null) return;
      frame = requestAnimationFrame(() => {
        glow.style.transform = `translate3d(${x}px, ${y}px, 0) translate(-50%, -50%)`;
        frame = null;
      });
    }, { passive: true });
  }

  /* --- 2. stagger the card entrance, and re-stagger after every re-render - */
  const grid = document.getElementById("grid");
  const stampCards = () => {
    if (!grid) return;
    Array.from(grid.children).forEach((el, i) => {
      el.style.setProperty("--i", String(Math.min(i, 12)));
    });
  };
  stampCards();
  if (grid) new MutationObserver(stampCards).observe(grid, { childList: true });

  /* --- 3. card tilt + spotlight that follows the pointer ------------------ */
  if (!reduceMotion && finePointer) {
    document.addEventListener("pointermove", (e) => {
      const card = e.target.closest && e.target.closest(".card");
      if (!card) return;
      const r = card.getBoundingClientRect();
      if (!r.width || !r.height) return;
      const px = (e.clientX - r.left) / r.width;
      const py = (e.clientY - r.top) / r.height;
      card.style.setProperty("--ry", ((px - 0.5) * 7).toFixed(2) + "deg");
      card.style.setProperty("--rx", ((0.5 - py) * 7).toFixed(2) + "deg");
      card.style.setProperty("--mx", (px * 100).toFixed(1) + "%");
      card.style.setProperty("--my", (py * 100).toFixed(1) + "%");
    }, { passive: true });

    document.addEventListener("pointerout", (e) => {
      const card = e.target.closest && e.target.closest(".card");
      if (!card || card.contains(e.relatedTarget)) return;
      card.style.setProperty("--ry", "0deg");
      card.style.setProperty("--rx", "0deg");
    }, { passive: true });
  }

  /* --- 4. ripple on button press ----------------------------------------- */
  document.addEventListener("pointerdown", (e) => {
    const btn = e.target.closest && e.target.closest(".btn");
    if (!btn || reduceMotion) return;
    const r = btn.getBoundingClientRect();
    const size = Math.max(r.width, r.height);
    const ripple = document.createElement("span");
    ripple.className = "ripple";
    ripple.style.width = ripple.style.height = `${size}px`;
    ripple.style.left = `${e.clientX - r.left - size / 2}px`;
    ripple.style.top = `${e.clientY - r.top - size / 2}px`;
    btn.appendChild(ripple);
    setTimeout(() => ripple.remove(), 700);
  }, { passive: true });

  /* --- 5. animate the view title when it changes -------------------------- */
  const title = document.getElementById("view-title");
  if (title && !reduceMotion) {
    new MutationObserver(() => {
      title.classList.remove("swap");
      void title.offsetWidth;           // restart the animation
      title.classList.add("swap");
    }).observe(title, { childList: true, characterData: true, subtree: true });
  }
})();
