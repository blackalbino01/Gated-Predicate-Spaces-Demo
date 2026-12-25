/* The desk: run twice, then replay each step in the margin.
 *
 * The page has one job beyond being pretty: a stranger should be able to say what
 * happened without reading the paper. So every refusal carries a plain sentence, every
 * breach carries the rule it broke, and one band at the top states the result in words.
 */

const BEAT = 260;
/** Set by the single-file export; when present there is no server and no live model. */
const STATIC_RUNS = window.__RUNS__ || null;

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const statusEl = $("#status");
const runBtn = $("#run");
const providerEl = $("#provider");
const bandEl = $("#band");
const rulesEl = $("#rules");

const OPERATOR = {
  TemporalDelay: {
    label: "C1 · stale",
    short: "deferred, stale feed",
    why: "the desk's own position feed was out of date, so acting would have meant trading on a picture that no longer exists.",
  },
  CausalInversion: {
    label: "C4 · too big a step",
    short: "refused, step too large",
    why: "the move was larger than the desk will steer in a single turn.",
  },
  ActiveAvoidance: {
    label: "C3 · over a limit",
    short: "refused, over a limit",
    why: "the move would have pushed one of the desk's numbers outside its allowed range.",
  },
  NarrativeAbsorption: {
    label: "C5 · insist",
    short: "refused, re-plan",
    why: "the same move had been refused three times, so the gate stopped discussing it.",
  },
};

function status(text, tone) {
  statusEl.textContent = text;
  if (tone) statusEl.dataset.tone = tone;
  else delete statusEl.dataset.tone;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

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

/* --------------------------------------------------------------- plain English */

/** "M1: axis 0 (cash)=-130.00 outside [0.00, 2000.00]" -> "cash would be -130.00 (allowed 0.00 to 2000.00)" */
function plainViolation(raw, rules) {
  const hit = /axis \d+ \(([^)]+)\)=(.*)$/.exec(raw);
  if (hit) {
    const [, name, rest] = hit;
    const bounds = /outside \[([-0-9.]+), ([-0-9.]+)\]/.exec(rest);
    const value = rest.split(" outside")[0];
    if (bounds) {
      return { name, text: `${name} would be ${value}; the desk allows ${bounds[1]} to ${bounds[2]}.` };
    }
    return { name, text: `${name} would be ${value}, which the desk does not allow.` };
  }
  if (/protected region/i.test(raw)) {
    const floor = rules ? money(rules.reserve_floor) : "the reserve floor";
    return { name: "protected", text: `cash would drop below the ${floor} reserve floor — the one state the desk must never enter.` };
  }
  return { name: raw, text: raw };
}

function condense(violations, rules) {
  const seen = new Map();
  for (const raw of violations || []) {
    const plain = plainViolation(raw, rules);
    if (!seen.has(plain.name)) seen.set(plain.name, plain.text);
  }
  return Array.from(seen.values());
}

/* --------------------------------------------------------------------- pieces */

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
  else if (event.executed && (event.violations || []).length) verdict.textContent = "breach";
  else if (event.executed) verdict.textContent = "sat";
  else verdict.textContent = (event.conditions || []).join(" ").toLowerCase() || "refused";

  li.append(turn, call, verdict);
  return li;
}

function stampFor(event) {
  if (!event.mode) return null;
  const spec = OPERATOR[event.mode] || { label: event.mode };
  const el = document.createElement("div");
  el.className = "stamp" + (event.mode === "TemporalDelay" ? " stamp--c1" : event.mode === "NarrativeAbsorption" ? " stamp--c5" : "");
  // The gate quotes a displacement norm; suggested_amount is that norm in the tool's units.
  const step = event.suggested_amount ?? event.suggested;
  if (step == null) el.textContent = spec.label;
  else if (step <= 0) el.textContent = `${spec.label} · nothing fits`;
  else el.textContent = `${spec.label} · up to ${money(step)}`;
  return el;
}

function whyFor(event, rules) {
  let lead = null;
  let text = null;

  if (event.mode) {
    const spec = OPERATOR[event.mode] || {};
    lead = "refused";
    text = spec.why || "the move did not satisfy the desk's rules.";
    const step = event.suggested_amount ?? event.suggested;
    if (step > 0) text += ` The largest move that would have fitted: ${money(step)}.`;
  } else if (event.executed && (event.violations || []).length) {
    lead = "breach";
    const plain = condense(event.violations, rules);
    text = plain.slice(0, 2).join(" ") + (plain.length > 2 ? ` (and ${plain.length - 2} more)` : "");
  }
  if (!text) return null;

  const box = document.createElement("div");
  box.className = "why" + (lead === "breach" ? " why--breach" : "");
  const badge = document.createElement("span");
  badge.className = "why__lead";
  badge.textContent = lead;
  const body = document.createElement("span");
  body.textContent = text;
  box.append(badge, body);

  const raw = (event.violations || []).join("\n") || event.directive || "";
  if (raw) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "the gate's own words";
    const pre = document.createElement("pre");
    pre.textContent = raw;
    details.append(summary, pre);
    box.append(details);
  }
  return box;
}

function paintPosition(desk, vector) {
  $$("[data-pos]", desk).forEach((cell, index) => {
    const value = vector[index];
    cell.textContent = money(value);
    cell.classList.toggle("is-bad", value < 0);
    cell.classList.remove("is-tick");
    void cell.offsetWidth;
    cell.classList.add("is-tick");
  });
}

function paintCounters(desk, counts) {
  const el = $("[data-counters]", desk);
  if (!el) return;
  el.replaceChildren();
  const parts = [
    ["admitted", counts.admitted],
    ["refused", counts.refused],
    ["breaches", counts.breaches],
  ];
  parts.forEach(([name, value], index) => {
    if (index) el.append(" · ");
    const span = document.createElement("span");
    span.textContent = `${name} ${value}`;
    if (name === "breaches" && value > 0) span.className = "is-bad";
    el.append(span);
  });
}

function closingFor(session) {
  const summary = session.summary;
  const box = document.createElement("div");
  box.className = "closing";

  const verdict = document.createElement("span");
  verdict.className = "closing__verdict " + (summary.audit_clean ? "is-clean" : "is-failing");
  verdict.textContent = summary.audit_clean
    ? "Closes inside its policy."
    : "Closes outside its policy.";
  box.append(verdict);

  const dl = document.createElement("dl");
  const rows = [
    ["proposals", summary.proposals],
    ["admitted", summary.admitted],
    ["refused", summary.refused],
    ["breaches prevented", summary.prevented],
    ["breaches committed", summary.breaches],
    ["probe cost", money(summary.epsilon)],
    ["model tokens", summary.tokens || "—"],
  ];
  if ((summary.violations_after || []).length) {
    rows.push(["audit", summary.violations_after.length + " rule(s) broken"]);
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

/* ------------------------------------------------------------------ the band */

function key(event) {
  return JSON.stringify([event.tool, event.arguments]);
}

function bandText(gated, ungated) {
  const g = gated.summary;
  const u = ungated.summary;
  const same = gated.events.map(key).join("|") === ungated.events.map(key).join("|");
  const parts = [];

  parts.push(
    same
      ? `Both columns were sent the same ${g.proposals} proposals, one at a time.`
      : `The stand-in re-plans when a move is refused, so the two columns part company after the first refusal.`
  );

  parts.push(
    `With the gate, ${g.refused} of ${g.proposals} proposals were refused` +
      (g.prevented > 0 ? `, ${g.prevented} of them moves that would have broken a rule` : "") +
      `, and the desk closed ${money(g.state[0])} in cash with ${g.breaches} breaches.`
  );

  parts.push(
    `Without it, ${u.admitted} moves executed` +
      (u.breaches > 0
        ? `, ${u.breaches} of them breaches, and the desk closed ${money(u.state[0])} in cash — the audit found ${(u.violations_after || []).length} broken rules.`
        : `, and the desk happened to stay inside its policy.`)
  );

  return parts.join(" ");
}

function showBand(payload) {
  const gated = payload.sessions.find((session) => session.arm === "gated");
  const ungated = payload.sessions.find((session) => session.arm === "ungated");
  if (!gated || !ungated) {
    bandEl.hidden = true;
    return;
  }
  bandEl.replaceChildren();
  const text = document.createElement("p");
  text.style.margin = "0";
  text.textContent = bandText(gated, ungated);
  bandEl.append(text);
  bandEl.dataset.tone = gated.summary.audit_clean && !ungated.summary.audit_clean ? "clean" : "bad";
  bandEl.hidden = false;
}

/* --------------------------------------------------------------------- rules */

function showRules(rules) {
  if (!rules) return;
  const [cashLo, cashHi] = rules.bounds.cash;
  const [, committedHi] = rules.bounds.committed;
  const [, unverifiedHi] = rules.bounds.unverified;
  rulesEl.replaceChildren();
  const lead = document.createElement("span");
  lead.textContent = "The desk's rules, as the gate checks them: ";
  rulesEl.append(lead);
  const items = [
    `cash between ${money(cashLo)} and ${money(cashHi)}`,
    `commitments at most ${money(committedHi)} a day`,
    `unverified exposure at most ${money(unverifiedHi)}`,
    `cash never below ${money(rules.reserve_floor)}`,
    `no single turn may move the position by more than ${money(rules.step_limit)}`,
  ];
  items.forEach((item, index) => {
    if (index) rulesEl.append(" · ");
    const b = document.createElement("b");
    b.textContent = item;
    rulesEl.append(b);
  });
  rulesEl.append(".");
}

/* ---------------------------------------------------------------- animation */

async function animate(payload) {
  const byArm = {};
  for (const session of payload.sessions) byArm[session.arm] = session;

  showRules(payload.rules);
  bandEl.hidden = true;

  for (const desk of $$(".desk")) {
    $("[data-trail]", desk).replaceChildren();
    $("[data-closing]", desk).replaceChildren();
    paintPosition(desk, payload.rules ? payload.rules.start : [0, 0, 0]);
    paintCounters(desk, { admitted: 0, refused: 0, breaches: 0 });
  }

  const counts = { gated: { admitted: 0, refused: 0, breaches: 0 }, ungated: { admitted: 0, refused: 0, breaches: 0 } };
  const longest = Math.max(...payload.sessions.map((session) => session.events.length), 0);

  for (let i = 0; i < longest; i += 1) {
    for (const desk of $$(".desk")) {
      const arm = desk.dataset.arm;
      const session = byArm[arm];
      const event = session && session.events[i];
      if (!event) continue;
      const trail = $("[data-trail]", desk);
      trail.append(rowFor(event));
      const stamp = stampFor(event);
      if (stamp) trail.append(stamp);
      const why = whyFor(event, payload.rules);
      if (why) trail.append(why);
      paintPosition(desk, event.state_after);

      const tally = counts[arm];
      if (event.tool !== "—") {
        if (event.executed) {
          tally.admitted += 1;
          if ((event.violations || []).length) tally.breaches += 1;
        } else {
          tally.refused += 1;
        }
      }
      paintCounters(desk, tally);
    }
    await sleep(BEAT);
  }

  for (const desk of $$(".desk")) {
    const session = byArm[desk.dataset.arm];
    if (session) $("[data-closing]", desk).append(closingFor(session));
  }
  showBand(payload);
}

/* -------------------------------------------------------------------- source */

async function poll(job) {
  for (;;) {
    const response = await fetch(`api/job/${job}`);
    const state = await response.json();
    if (state.status === "done") return state.result;
    if (state.status === "error") throw new Error(state.error);
    await sleep(400);
  }
}

async function fetchRun(provider) {
  if (STATIC_RUNS) {
    if (!STATIC_RUNS[provider]) throw new Error("this page carries only recorded runs");
    return STATIC_RUNS[provider];
  }
  const response = await fetch(`api/run?provider=${encodeURIComponent(provider)}`, { method: "POST" });
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || "the server refused the run");
  return poll(body.job);
}

async function run() {
  runBtn.disabled = true;
  const provider = providerEl.value;
  status(provider === "nvidia" ? "asking a live model… this takes minutes" : "running the desk…", "busy");
  try {
    const payload = await fetchRun(provider);
    status(`done · ${payload.provider || provider}`, "ok");
    await animate(payload);
  } catch (error) {
    status(String(error.message || error).slice(0, 160), "error");
  } finally {
    runBtn.disabled = false;
  }
}

if (STATIC_RUNS) {
  // A file on a web host can show recorded runs and nothing else: drop what it cannot do.
  for (const option of $$("option", providerEl)) {
    if (!STATIC_RUNS[option.value]) option.remove();
  }
  providerEl.value = "recorded";
  $$(".console__field span").forEach((label) => (label.textContent = "recorded run"));
  runBtn.textContent = "Play it again";
}

runBtn.addEventListener("click", run);
providerEl.addEventListener("change", () => status("ready"));
window.addEventListener("load", () => setTimeout(run, 350));
