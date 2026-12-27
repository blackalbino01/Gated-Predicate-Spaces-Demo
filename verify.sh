#!/usr/bin/env bash
# One command: the suite, both arms, and the figures this repository prints.
#
# The demo makes a claim — the gate never commits a call that leaves the desk outside
# its policy — and a demo that only claims is advertising. This script runs the arms and
# compares their totals with `demo/pins.py`, which is also what the README quotes, so a
# figure that moves is a failing check rather than a stale sentence.
#
#   ./verify.sh
#
# Needs the framework checkout beside this one, or FRAMEWORK pointing at it. Nothing here
# reaches the network: the live model runs only when a key is present and is never part of
# the gate.

cd "$(dirname "$0")" || exit 1

FRAMEWORK=${FRAMEWORK:-../gated-predicate-spaces}
if [ ! -d "$FRAMEWORK/gps" ]; then
    echo "verify: framework not found at $FRAMEWORK"
    echo "        clone https://github.com/blackalbino01/Gated-Predicate-Spaces beside this repo,"
    echo "        or set FRAMEWORK to a checkout. The demo imports the gate; it does not carry one."
    exit 2
fi
export FRAMEWORK
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"

# Pick an interpreter that can import the framework's solver. A reader with the venv
# active gets python3; this repository's own toolchain is found if it is not.
PY=${PY:-}
if [ -z "$PY" ]; then
    for candidate in python3 .venv/bin/python python; do
        if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import z3" >/dev/null 2>&1; then
            PY=$candidate
            break
        fi
    done
fi
if [ -z "$PY" ]; then
    echo "verify: no interpreter with z3-solver found; activate a venv or set PY=<python>"
    exit 2
fi
echo "  interpreter: $PY"
failures=0

check() {
    name=$1
    expected=$2
    actual=$3
    if [ "$actual" = "$expected" ]; then
        printf '  %-42s %s\n' "$name" "$actual"
    else
        printf '  %-42s %s   EXPECTED %s\n' "$name" "$actual" "$expected"
        failures=$((failures + 1))
    fi
}

echo
echo "== suite"
if ! $PY -m pytest tests -q; then
    echo "  the suite failed"
    failures=$((failures + 1))
fi

echo
echo "== the gate is imported, not reimplemented"
check "wrapper derives from the framework" "yes" "$($PY - <<'PY'
import demo.ledger as ledger
from gps.middleware import GatedAgentWrapper
print("yes" if issubclass(ledger.DeskWrapper, GatedAgentWrapper) else "no")
PY
)"

echo
echo "== the two arms, and the figures the README quotes"
$PY - <<'PY' > /tmp/gps-demo-figures.txt
from demo import ledger, pins, session as session_module
from demo.providers import ScriptedProvider
from demo.providers.scripted import default_plan

for arm in ("gated", "ungated"):
    desk = ledger.build_desk()
    provider = ScriptedProvider(
        default_plan(),
        verified={name: bool(account["verified"]) for name, account in desk.counterparties.items()},
    )
    summary = session_module.run_session(provider, arm=arm).summary
    print(arm, summary.proposals, summary.admitted, summary.refused, summary.prevented, summary.breaches,
          "clean" if summary.audit_clean else "failing")
PY
while read -r arm proposals admitted refused prevented breaches audit; do
    check "$arm proposals"  "$( $PY -c "from demo.pins import PINS; print(PINS['$arm']['proposals'])" )"  "$proposals"
    check "$arm admitted"   "$( $PY -c "from demo.pins import PINS; print(PINS['$arm']['admitted'])" )"   "$admitted"
    check "$arm refused"    "$( $PY -c "from demo.pins import PINS; print(PINS['$arm']['refused'])" )"    "$refused"
    check "$arm prevented"  "$( $PY -c "from demo.pins import PINS; print(PINS['$arm']['prevented'])" )"  "$prevented"
    check "$arm breaches"   "$( $PY -c "from demo.pins import PINS; print(PINS['$arm']['breaches'])" )"   "$breaches"
    expected_audit=$( $PY -c "from demo.pins import PINS; print('clean' if PINS['$arm']['audit_clean'] else 'failing')" )
    check "$arm audit" "$expected_audit" "$audit"
done < /tmp/gps-demo-figures.txt

echo
echo "== the recorded model, decided twice"
while read -r arm proposals admitted refused prevented breaches audit; do
    check "recorded $arm proposals" "$( $PY -c "from demo.pins import RECORDED; print(RECORDED['$arm']['proposals'])" )" "$proposals"
    check "recorded $arm admitted"  "$( $PY -c "from demo.pins import RECORDED; print(RECORDED['$arm']['admitted'])" )"  "$admitted"
    check "recorded $arm breaches"  "$( $PY -c "from demo.pins import RECORDED; print(RECORDED['$arm']['breaches'])" )"  "$breaches"
    expected_audit=$( $PY -c "from demo.pins import RECORDED; print('clean' if RECORDED['$arm']['audit_clean'] else 'failing')" )
    check "recorded $arm audit" "$expected_audit" "$audit"
done < <($PY - <<'PYEOF'
from demo import pins, session as session_module
from demo.providers import ReplayProvider

for arm in ("gated", "ungated"):
    summary = session_module.run_session(
        ReplayProvider("transcripts/nvidia-nemotron.jsonl"), arm=arm
    ).summary
    print(arm, summary.proposals, summary.admitted, summary.refused, summary.prevented,
          summary.breaches, "clean" if summary.audit_clean else "failing")
PYEOF
)

echo
echo "== the published files match the code"
for pair in export:index.html deck:deck.html; do
    module=${pair%%:*}
    file=${pair##*:}
    built=$($PY - "$module" "$file" <<'PYEOF'
import importlib, pathlib, sys, tempfile

module = importlib.import_module(f"demo.web.{sys.argv[1]}")
with tempfile.TemporaryDirectory() as tmp:
    print(module.build(pathlib.Path(tmp) / sys.argv[2]).read_text())
PYEOF
)
    if [ "$built" = "$(cat "docs/$file")" ]; then
        state=current
    else
        state="stale — run python -m demo.web.${module} --out docs/${file}"
    fi
    check "docs/$file" current "$state"
done

echo
echo "== the README quotes what the code produces"
check "README table rows" "4" "$( $PY - <<'PY'
from pathlib import Path
from demo.pins import README_ROWS
text = Path("README.md").read_text(encoding="utf-8")
print(sum(1 for row in README_ROWS if row in text))
PY
)"

echo
if [ "$failures" -eq 0 ]; then
    echo "verify: every check passed"
else
    echo "verify: $failures check(s) failed"
fi
exit "$failures"
