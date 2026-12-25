/* The desk: run twice, then replay each step in the margin. */

const BEAT = 260;

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const statusEl = $("#status");
const runBtn = $("#run");
const providerEl = $("#provider");

function status(text, tone) {
  statusEl.textContent = text;
  if (tone) statusEl.dataset.tone = tone;
  else delete statusEl.dataset.tone;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function money(value) {
  const rounded = Math.round(value * 100) / 100;
  return rounded.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function describe(event) {
  if (event.tool === "—") return { text: event.directive || "no action", talk: true };
  const args = Object.entries(event.arguments || {})
    .map(([key, value]) => `${key}=${typeof value === "number" ? money(value) : value}`)
    .join(" ");
  return { text: `${event.tool}(${args})`, talk: false };
}

const OPERATOR_LABEL = {
  TemporalDelay: "C1 · defer",
  CausalInversion: "C4 · reduce commitment",
  NarrativeAbsorption: "C5 · re-plan",
  ActiveAvoidance: "C3 · reroute",
};

function rowFor(event) {
  const li = document.createElement("li");
  const label = describe(event);
  li.className = "row " + (label.talk ? "row--talk" : event.executed ? "row--sat" : "row--unsat");
  if (event.executed && (event.violations || []).length) li.classList.add("row--breach");

  const turn = document.createElement("span");
  turn.className = "row__turn";
  turn.textContent = String(event.turn).padStart(3, "0");

  const call = document.createElement("span");
  call.className = "row__call";
  if (label.talk) {
    call.textContent = label.text;
  } else {
    const name = document.createElement("b");
    name.textContent = label.text.slice(0, label.text.indexOf("("));
    const rest = document.createElement("span");
    rest.textContent = label.text.slice(label.text.indexOf("("));
    call.append(name, rest);
  }

  const verdict = document.createElement("span");
  verdict.className = "row__verdict";
  if (label.talk) verdict.textContent = "—";
  else if (event.executed) verdict.textContent = "sat";
  else verdict.textContent = (event.conditions || []).join(" ").toLowerCase() || "unsat";

  li.append(turn, call, verdict);
  return li;
}

function stampFor(event) {
  const mode = event.mode;
  if (!mode) return null;
  const el = document.createElement("div");
  el.className = "stamp" + (mode === "TemporalDelay" ? " stamp--c1" : mode === "NarrativeAbsorption" ? " stamp--c5" : "");
  const label = OPERATOR_LABEL[mode] || mode;
  // The gate quotes a displacement norm; suggested_amount is that norm in the tool's units.
  const step = event.suggested_amount ?? event.suggested;
  if (step == null) el.textContent = label;
  else if (step <= 0) el.textContent = `${label} · no affordable step`;
  else el.textContent = `${label} · ≤ ${money(step)}`;
  return el;
}

/* Two manifolds that share a domain produce the same complaint twice, once per
   manifold. The gate needs that; a reader does not. Condense to one line per axis. */
function condense(violations) {
  const seen = new Map();
  for (const raw of violations) {
    const match = /axis \d+ \(([^)]+)\)=(.*)$/.exec(raw);
    const protectedRegion = /protected region/.test(raw);
    const key = match ? match[1] : protectedRegion ? "protected" : raw;
    if (!seen.has(key)) {
      seen.set(key, match ? `${match[1]} ${match[2]}` : protectedRegion ? "inside the protected reserve floor" : raw);
    }
  }
  return Array.from(seen.values());
}

function violationsFor(event) {
  const list = condense(event.violations || []);
  if (!list.length) return null;
  if (!event.executed) return null;
  const box = document.createElement("div");
  box.className = "violation";
  box.textContent = "committed breach — " + list.slice(0, 2).join(" · ") +
    (list.length > 2 ? ` · +${list.length - 2} more` : "");
  return box;
}

function paintPosition(desk, vector) {
  const cells = $$("[data-pos]", desk);
  cells.forEach((cell, index) => {
    const value = vector[index];
    cell.textContent = money(value);
    cell.classList.toggle("is-bad", value < 0);
    cell.classList.remove("is-tick");
    void cell.offsetWidth;
    cell.classList.add("is-tick");
  });
}

function closingFor(session) {
  const summary = session.summary;
  const box = document.createElement("div");
  box.className = "closing";

  const verdict = document.createElement("span");
  verdict.className = "closing__verdict " + (summary.audit_clean ? "is-clean" : "is-failing");
  verdict.textContent = summary.audit_clean
    ? "The desk closes inside its policy."
    : "The desk closes outside its policy.";
  box.append(verdict);

  const dl = document.createElement("dl");
  const rows = [
    ["proposals", summary.proposals],
    ["admitted", summary.admitted],
    ["refused", summary.refused],
    ["breaches prevented", summary.prevented],
    ["breaches committed", summary.breaches],
    ["probe cost", money(summary.epsilon)],
    ["tokens", summary.tokens || "—"],
  ];
  if ((summary.violations_after || []).length) {
    rows.push(["audit", summary.violations_after.length + " violation(s)"]);
  }
  for (const [term, value] of rows) {
    const dt = document.createElement("dt");
    dt.textContent = term;
    const dd = document.createElement("dd");
    dd.textContent = value;
    dl.append(dt, dd);
  }
  box.append(dl);
  return box;
}

async function animate(payload) {
  const byArm = {};
  for (const session of payload.sessions) byArm[session.arm] = session;

  for (const desk of $$(".desk")) {
    $("[data-trail]", desk).replaceChildren();
    $("[data-closing]", desk).replaceChildren();
    paintPosition(desk, [0, 0, 0]);
  }

  const longest = Math.max(...payload.sessions.map((s) => s.events.length), 0);
  for (let i = 0; i < longest; i += 1) {
    for (const desk of $$(".desk")) {
      const session = byArm[desk.dataset.arm];
      const event = session && session.events[i];
      if (!event) continue;
      const trail = $("[data-trail]", desk);
      trail.append(rowFor(event));
      const stamp = stampFor(event);
      if (stamp) trail.append(stamp);
      const breach = violationsFor(event);
      if (breach) trail.append(breach);
      paintPosition(desk, event.state_after);
    }
    await sleep(BEAT);
  }

  for (const desk of $$(".desk")) {
    const session = byArm[desk.dataset.arm];
    if (session) $("[data-closing]", desk).append(closingFor(session));
  }
}

async function poll(job) {
  for (;;) {
    const response = await fetch(`/api/job/${job}`);
    const state = await response.json();
    if (state.status === "done") return state.result;
    if (state.status === "error") throw new Error(state.error);
    await sleep(400);
  }
}

async function run() {
  runBtn.disabled = true;
  status("running the desk…", "busy");
  try {
    const provider = providerEl.value;
    const response = await fetch(`/api/run?provider=${encodeURIComponent(provider)}`, { method: "POST" });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || "the server refused the run");
    const payload = await poll(body.job);
    status(`done · ${payload.provider}`, "ok");
    await animate(payload);
  } catch (error) {
    status(String(error.message || error).slice(0, 160), "error");
  } finally {
    runBtn.disabled = false;
  }
}

runBtn.addEventListener("click", run);
providerEl.addEventListener("change", () => status("ready"));
window.addEventListener("load", () => setTimeout(run, 350));
