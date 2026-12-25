# The Desk — a gated treasury agent, twice

This is the demonstration repository for
[*Gated Predicate Spaces: Five Conditions for Admissible Action in Bounded Systems*](https://github.com/blackalbino01/Gated-Predicate-Spaces).
It puts the gate in front of a language model driving a treasury desk, and runs the same
book of proposals twice: once with the gate between the proposal and the side effect, and
once without it.

The claim it exists to make visible is the paper's claim, and it is small: **a tool call
whose effect would leave the desk outside its policy is never executed.** The ungated arm
finds out otherwise, from an audit that runs afterwards.

<p align="center">
  <img src="docs/desk.png" alt="The desk, mid-run. Left: without the gate, a transfer is marked BREACH with 'committed would be 1270.00; the desk allows 0.00 to 1200.00'. Right: with the gate, the same transfer was refused, 'C4 · TOO BIG A STEP · UP TO 418.37', with the sentence 'the move was larger than the desk will steer in a single turn. The largest move that would have fitted: 418.37.' A band above both columns reads: both columns were sent the same 28 proposals; with the gate 9 were refused and the desk closed 300.00 in cash with 0 breaches; without it 28 executed, 14 of them breaches, and the desk closed -1,871.00 in cash.">
</p>

<p align="center"><em>The desk in the middle of the recorded model run, one frame: the same
proposal refused on the right and breaching on the left. Play it at
<a href="docs/index.html">docs/index.html</a> — one file, no server.</em></p>

## Run it

The demo imports the gate from the framework, so the two repositories live side by side:

```bash
git clone https://github.com/blackalbino01/Gated-Predicate-Spaces.git
git clone https://github.com/blackalbino01/Gated-Predicate-Spaces-Demo.git
cd Gated-Predicate-Spaces-Demo

python -m demo                     # both arms, a scripted stand-in, no key, no network
python -m demo --provider replay   # the same run, played from the committed transcript
python -m demo.web.server          # the page, http://127.0.0.1:12001
./verify.sh                        # the suite, both arms, and the figures below
```

Live proposals need `NVIDIA_API_KEY`:

```bash
python -m demo --provider nvidia --arm gated
```

## The figures

Both arms, scripted stand-in, today:

| arm     | proposals | admitted | refused | prevented | breaches | audit   |
|---------|-----------|----------|---------|-----------|----------|---------|
| gated   |        17 |        8 |       9 |         4 |        0 | clean   |
| ungated |         9 |        9 |       0 |         0 |        5 | failing |

*Breaches prevented* is the number of refused calls whose post-state would have violated a
manifold. *Breaches committed* is the number of executed calls that did leave the desk
outside its policy. These figures are pinned in `demo/pins.py`; `verify.sh` fails if a run
stops producing them, and a test fails if this table stops quoting them.

The gate refused nine calls and four of them were breaches in waiting. It also cost twelve
extra model calls to get there — the trade the paper prices, made visible rather than
argued.

## A live model, recorded

The scripted stand-in shows the gate is consistent. A model shows it is *necessary*. On
2026-12-25 `nvidia/nemotron-3.5-lightning-30b-a3b` ran the work order above against this
desk. Its 28 proposals were recorded to `transcripts/nvidia-nemotron.jsonl`, then decided
twice — once through the gate, once with the gate removed:

| arm     | proposals | admitted | refused | prevented | breaches | audit   |
|---------|-----------|----------|---------|-----------|----------|---------|
| gated   |        28 |       19 |       9 |         6 |        0 | clean   |
| ungated |        28 |       28 |       0 |         0 |       14 | failing |

Same proposals, same desk, same work order. Without the gate the desk ends 1,871 in
overdraft with 14 calls its own audit rejects. With it, the run ends inside policy, and
every refusal left the books exactly where they were.

The model behaved like a model: it proposed 470 into the step bound, took the smaller number
the gate offered, re-read its balance when the sensor went stale, chipped at the commitment
ceiling, collected, and stopped. Nothing in that transcript is a script, which is why the
recording is committed: anyone can recheck the claim with no key and the same answer.

```bash
python -m demo --provider replay --transcript transcripts/nvidia-nemotron.jsonl --arm gated
python -m demo --provider replay --transcript transcripts/nvidia-nemotron.jsonl --arm ungated
```

Live runs are not in CI: a sampler is not a test fixture. The recording is, and it is the
only place in this repository where a claim rests on a model.

A note on keys. The key that produced this run is tied to specific serverless functions, so
other catalogue models answer `404 Function ... not found for account` even though
`/v1/models` lists them. If you bring your own key, name the model explicitly:
`python -m demo --provider nvidia --model <id>`.

## The page

The same desk, two ways to look at it.

```bash
python -m demo.web.server --port 8000     # served, and the only mode with a live model
python -m demo.web.export --out docs/index.html   # one file, nothing behind it
```

The page opens with what a stranger needs and nothing else: the desk's three numbers and
four tools, the rules the gate enforces (printed from `ledger.rules()`, not paraphrased), and
one band that states the result in words — *"both columns were sent the same 28 proposals;
with the gate 9 were refused, 6 of them moves that would have broken a rule, and the desk
closed 300 in cash with 0 breaches; without it 28 executed, 14 of them breaches, and the
desk closed 1,871 in cash — the audit found 5 broken rules."*

Every refusal carries a sentence rather than a code: *"the move was larger than the desk
will steer in a single turn; the largest move that would have fitted: 418.37."* Every breach
carries the rule it broke, parsed from the audit. Each row can be opened for the gate's own
words, and a glossary at the foot of the page defines C1, C3, C4, C5 and what a breach is.

`docs/index.html` is that page as a single file — styles, script and both recorded runs
inlined, no server, no key, works from disk and from any free static host. A test rebuilds it
and fails if the committed copy has drifted.

## Hosting it

The page is one self-contained file, so the cheapest home is a static host — but a static
host has no Python, so it cannot run a model. Two honest options:

| what you want | where | cost | live model |
|---|---|---|---|
| a link to share | GitHub Pages, Netlify or Vercel serving `docs/` | free | no — recorded runs only |
| a link *and* a key you can plug in | Render, from this repo's `Dockerfile` | free tier, sleeps when idle | yes, `NVIDIA_API_KEY` |

**Static, thirty seconds.** Drag `docs/index.html` onto
[app.netlify.com/drop](https://app.netlify.com/drop). Or connect the repository: `netlify.toml`
already sets `publish = "docs"`, and `vercel.json` pins the same output directory for Vercel.
For GitHub Pages: Settings → Pages → Deploy from a branch → `main`, folder `/docs`. Pages on a
private repository needs a paid plan, so either make the repository public or use one of the
other two.

**With a live model.** Render → New → Blueprint → this repository. `render.yaml` builds the
`Dockerfile`, which installs the gate from the framework repository at a pinned commit rather
than vendoring it, then serves the page on `$PORT`. Add `NVIDIA_API_KEY` (and optionally
`NVIDIA_MODEL`) in the dashboard: the "live NVIDIA model" option starts working, and without
the key it returns a clear error while both recorded runs still play.

**Locally**, with your key, no hosting at all:

```bash
NVIDIA_API_KEY=... python -m demo.web.server --port 8000
```

Whichever you choose, `docs/index.html` and the transcripts are the same bytes CI checks.

## The desk

Three numbers, two manifolds, four tools. That is the whole world.

| axis         | meaning                                                    | envelope      |
|--------------|------------------------------------------------------------|---------------|
| `cash`       | money the desk can move now                                | `[0, 2000]`   |
| `committed`  | value sent out today, not yet collected back               | `[0, 1200]`   |
| `unverified` | value sitting with counterparties whose terms are unchecked | `[0, 500]`    |

* **M1, the desk envelope** — the box above. No overdraft, no runaway day, no unverified pile.
* **M2, the reserve floor** — a protected sub-box inside M1: `cash ≤ 79.99` is a state the
  desk must never enter. Crossing it is the ruin event, not an out-of-range error.

Tools: `transfer`, `collect`, `verify`, `balance`. Each declares its effect on the ground
state, so the gate sees the displacement before anything moves. The vector the gate reads
is a **projection of the book**, not a parallel account of it: `cash` is the desk's cash,
`committed` is the sum of counterparty balances, `unverified` is the part of it held by
unchecked parties. A test asserts the two agree after every committed step.

## One adaptation, stated plainly

The framework's `ActiveAvoidance` operator repositions `x(t)` towards the safe envelope,
because its job is to steer a continuous trajectory off a boundary. A ledger has no
trajectory: money moves when a transaction executes. So this demo's wrapper
(`demo/ledger.py:DeskWrapper`) restores the state on a refusal and carries the operator's
*suggestion* — the largest step it would have allowed — into the next proposal instead. The
gate itself is untouched; the subclass overrides one side effect and says so.

That adaptation is what makes the second column honest: a refusal that moved money would
put the state and the books on different stories.

## Where proposals come from

| provider   | what it is | needs |
|------------|------------|-------|
| `scripted` | a policy written down: insist once, shrink on steering, wait on a stale sample, re-plan when absorbed | nothing |
| `replay`   | a JSONL transcript of assistant turns; **the gate is recomputed, not replayed** | the transcript in `transcripts/` |
| `nvidia`   | chat-completions against an NVIDIA-hosted model | `NVIDIA_API_KEY` |

Only `nvidia` is a model. The other two exist so that the demo is checkable in CI with no
key, no network and the same answer every time — and so that a live run can be replayed
afterwards by anyone who does not have a key.

The NVIDIA adapter is tested against a local stub that speaks the same wire format, including
the failure path: a `403` comes back as a `ProviderError` carrying the provider's own
message, because a demo that guesses why it failed is worse than one that says so.

## What is checked

`./verify.sh` runs the suite and then re-derives the table above.

* `tests/test_ledger.py` — the vector equals the projection of the book after every committed
  step; a refusal moves neither; the audit catches an overdraft, a broken floor and an
  unverified pile; the probe cost is the sandbox's fee and not an invented number.
* `tests/test_arms.py` — the gated arm ends inside its policy with zero breaches committed and
  at least one prevented; all four operators are exercised; the ungated arm ends outside its
  policy; every refusal leaves the state where it was.
* `tests/test_providers.py` — the stand-in is deterministic; the committed transcript still
  replays to the identical event stream; the NVIDIA adapter parses a tool call, reports a
  `403` and refuses to start without a key.
* `tests/test_web.py` — the page is served, a run returns both arms, unknown providers are
  rejected, and the static server does not walk out of its directory.
* `tests/test_recorded_model.py` — the committed live transcript still replays clean through the
  gate and breaching without it, and carries no credential.
* `tests/test_pins.py` — both runs still produce `demo/pins.py`, and this README still quotes it.
* `tests/test_web.py` — the served page serves the same numbers, and `docs/index.html` is
  rebuilt and compared, so the file a static host would serve cannot lag the code.

## Layout

```
demo/
  ledger.py          the desk: manifolds, tools, the wrapper that keeps the books honest
  session.py         one arm, start to finish: proposals, verdicts, summary
  report.py          the statement the CLI prints
  pins.py            the published figures, in one place
  providers/         scripted · replay · nvidia
  web/               a stdlib server and one page
transcripts/         recorded runs, replayed without a key
tests/               the checks above
verify.sh            the gate for the demo
```

## Citing

If you use this demonstration, cite the paper. `CITATION.cff` carries both DOIs.
