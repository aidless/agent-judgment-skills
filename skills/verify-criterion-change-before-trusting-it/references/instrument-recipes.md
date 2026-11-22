# Instrument Recipes

Copyable skeletons for the six proofs. Replace `OLD`/`NEW` with your own fallback and preferred
input (a path, a default, a key). Each skeleton is written so it can fail — the notes say which
real failure each one exists to catch.

```python
OLD = "source/main.tex"     # the fallback that must not win
NEW = "paper/main.tex"      # the preferred input
HELPER_ALIASES = r"(?:live_manuscript|_live|pair_for|manuscripts_for)\("
```

## 0. A crash is not a verdict

Eleven green unit tests coexisted with a gate that had been raising `NameError` in its final
`print` for 1.5 hours; the red rc everyone read was the crash's exit code.

```python
import subprocess, sys
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "tools" / "audit_something.py"

def test_gate_measures_rather_than_crashing():
    r = subprocess.run([sys.executable, str(GATE)], capture_output=True, text=True)
    blob = r.stdout + r.stderr
    assert "Traceback" not in blob, blob[-800:]
    assert "runs:" in blob and "blocking" in blob, blob[-400:]   # the tally line appeared
    # Deliberately NOT asserting r.returncode: its value is a judgement about the
    # corpus, and pinning it turns the test into a frozen finding list.
```

Unit tests that call only the classification function cannot reach the printing code — run `main()`.

## 1-2. The guard: order rule plus declaration rule

```python
import re
from pathlib import Path

def order_violations(sources):
    """Files whose candidate list puts the fallback ahead of the preferred input."""
    bad = []
    for p in sources:
        t = p.read_text(errors="replace")
        for m in re.finditer(r"\(([^()]*?)\)", t, re.S):
            seg = m.group(1)
            if f"'{OLD}'" in seg and f"'{NEW}'" in seg:
                if seg.index(f"'{OLD}'") < seg.index(f"'{NEW}'"):
                    bad.append(p.name)
                    break
    return sorted(set(bad))

# The detector must know the *good* forms, helper calls included. Matching only the
# literal NEW made nine already-migrated files read as debt: the blind spot, reproduced
# inside the thing written to close it.
NEW_AWARE = re.compile(re.escape(NEW) + r"|" + HELPER_ALIASES)

def sole_fallback_readers(sources, exempt, debt):
    """Files reading only the fallback, undeclared and unlisted."""
    out = []
    for p in sources:
        if p.name in exempt or p.name in debt:
            continue
        t = p.read_text(errors="replace")
        if OLD in t and not NEW_AWARE.search(t) and "# INPUT:" not in t:
            out.append(p.name)
    return sorted(set(out))

def debt_still_present(sources, debt):
    still = []
    for p in sources:
        if p.name not in debt:
            continue
        t = p.read_text(errors="replace")
        if OLD in t and not NEW_AWARE.search(t):
            still.append(p.name)
    return sorted(still)
```

```python
from pathlib import Path

SOURCES = sorted((Path(__file__).resolve().parent.parent / "tools").glob("*.py"))
EXEMPT = {"manuscripts.py"}          # the file that defines the order, in prose
DEBT = set()                         # names stay here only until they are migrated

def test_no_tool_prefers_the_fallback():
    bad = order_violations(SOURCES)
    assert not bad, f"these put the fallback first: {bad}"

def test_no_undeclared_fallback_reader():
    undeclared = sole_fallback_readers(SOURCES, EXEMPT, DEBT)
    assert not undeclared, f"{undeclared} read only {OLD!r} undeclared"

def test_debt_list_equals_what_is_on_disk():
    still = debt_still_present(SOURCES, DEBT)
    print(f"debt on disk: {len(still)} of {len(DEBT)} declared; "
          f"fixed but still listed: {sorted(set(DEBT) - set(still))}")
    # Equality, not `<=`: a subset assertion can never fire, so an entry left in the
    # list after being repaired — or a mistyped name — both pass silently.
    assert set(still) == set(DEBT), (
        f"undeclared: {sorted(set(still) - set(DEBT))} "
        f"| already fixed, remove from list: {sorted(set(DEBT) - set(still))}")
```

Print the scan. An empty debt list and a silently-skipped scan must not look identical.

## 3. Prove the guard bites, in this order

```bash
pytest tests/test_input_order.py -x              # 1. red before the fix, naming files
# 2. revert ONE call site in a scratch copy, run again, and require the message to name
#    that file — otherwise the guard may be failing on something else entirely:
python - <<'PY'
import pathlib, re, subprocess, sys
p = pathlib.Path("tools/some_reader.py")
orig = p.read_text()
p.write_text(orig.replace(f'"{NEW}"', f'"{OLD}"', 1))
r = subprocess.run([sys.executable, "-m", "pytest", "tests/test_input_order.py", "-x",
                    "--no-header", "-q"], capture_output=True, text=True)
p.write_text(orig)                                # restore whatever happens
out = r.stdout + r.stderr
assert r.returncode != 0 and p.name in out, (r.returncode, out[-600:])
print("guard bites:", [l for l in out.splitlines() if p.name in l][:1])
PY
# 3. re-run clean: green again.
pytest tests/test_input_order.py
```

Any line you inject into many files must be self-contained, and "migrated" is verified by
*running* each file, not by reading it:

```python
p.read_text() + "sys.path.insert(0, str(Path(__file__).resolve().parent))\n"   # wrong:
# assumes `Path` is imported there. Nine files, nine Tracebacks, found only on execution.
```

## 4. A/B that cannot lie

```python
import subprocess, sys

def run_cmd(cmd, ok_rc=(0, 1)):
    r = subprocess.run(cmd, capture_output=True, text=True)
    blob = r.stdout + r.stderr
    return {"cmd": cmd, "rc": r.returncode,
            "alive": "Traceback" not in blob and r.returncode in ok_rc,
            "out": blob, "head": blob.strip().splitlines()[:3]}

def ab_compare(old_cmd, new_cmd, parse, wider=True):
    """Compare criteria by their printed findings, not by a record file both versions
    overwrite -- two sides reading one inventory is what produced a fake 'identical'."""
    a, b = run_cmd(old_cmd), run_cmd(new_cmd)
    if not (a["alive"] and b["alive"]):
        return {"verdict": "INVALID_INSTRUMENT", "old": a["head"], "new": b["head"],
                "old_rc": a["rc"], "new_rc": b["rc"]}
    A, B = parse(a["out"]), parse(b["out"])
    return {"verdict": "OK", "n_old": len(A), "n_new": len(B),
            "lost_by_new": sorted(A - B), "added_by_new": sorted(B - A),
            "monotone": (not (A - B)) if wider else (not (B - A))}
```

Run the real file with an absolute path. A temp copy of a patched script loses sibling-module
resolution, and the resulting `ModuleNotFoundError` on the control side is the bug, not a result.

## 5. Direction first, attribution second, on a frozen snapshot

```python
import shutil, tempfile
from pathlib import Path

def snapshot(corpus: Path) -> Path:
    """Copy the corpus so a content edit cannot masquerade as a criterion change."""
    tmp = Path(tempfile.mkdtemp(prefix="snap-")) / corpus.name
    shutil.copytree(corpus, tmp)
    return tmp

def changed_since(corpus: Path, since_mtime: float):
    return sorted(str(p.relative_to(corpus)) for p in corpus.rglob("*")
                  if p.is_file() and p.stat().st_mtime > since_mtime)
```

Reading the pair: run old and new against the **same snapshot** — that difference is the ruler, and
a widening must be monotone (`lost_by_new` empty). Then `changed_since` is the corpus. A count that
moved the impossible way proves the criterion is wrong, nothing more; here it was prose edits in the
same window while the snapshot run stayed monotone.

Take `since_mtime` *before* the edit window you mean to measure. Captured after the first write, it
silently omits that write — the list then under-reports the corpus side and the attribution flips
back onto the criterion.

Also never split a class by gating one half on the other's absence:

```python
contradictions = [f for f in findings if f["bad"] and not f["disclosed"]]   # wrong: a PASS hides
contradictions = [f for f in findings if f["bad"]]                          # report both, orthogonally
```

## 6. Inspect a tool before using it for a baseline

```python
import re
from pathlib import Path

WRITE_FLAGS = ("--apply", "--write", "--fix", "--out", "--no-dry-run")

def inspect_side_effects(script: Path):
    src = script.read_text(errors="replace")
    return {"flags_seen": sorted(f for f in WRITE_FLAGS if f in src),
            "has_argparse": "add_argument" in src,
            "writes": len(re.findall(r"\.write_text\(|\.write_bytes\(|json\.dump", src)),
            "record_lines": [l.strip() for l in src.splitlines()
                             if re.match(r"\s*(OUT|RECORD|DEST|OUT_DIR)\s*=", l)][:5]}

def stamp(paths):
    return {str(p): (p.stat().st_mtime_ns if Path(p).exists() else None) for p in paths}
```

Then `before = stamp(records)` → run → `after = stamp(records)`, and report every key whose value
moved. A dry run with no `--apply` still rewrote its own JSON here, which turned a passing test red
and read like someone had committed work. The defect was the tool contradicting its own docstring
(`recovered` held pending items); fix the tool, don't relax the test.

## 7. Re-count with the tool's own patterns

```python
import importlib.util, re
from pathlib import Path

def load_gate(script: Path, alias="gate_under_audit"):
    """exec_module runs module top level, so inspect_side_effects() first."""
    spec = importlib.util.spec_from_file_location(alias, script)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def exclusion_is_live(rx, known_positive: str):
    """A filter that matches nothing is not a filter. Prove it on a real sample before
    trusting the zero it produced."""
    return bool(re.search(rx, known_positive))
```

Ad-hoc greps under- and over-count: optional arguments (`\bibitem[Anon(2026)]{key}`), BRE braces
(`\{`), and LaTeX escapes — `grep "foo_bar"` on a document that writes `foo\_bar` returns 0, and the
resulting "never mentioned" claim then gets baked into a docstring, where it outlives the output.

## 8. The third state, for findings that cannot be bound

```python
def classify(orphans, unbindable_mentions):
    """Anonymised mentions are legal and cannot be tied to one entry when several
    candidates render identically. Report the floor, block on the floor."""
    return {"uncited": sorted(orphans),                      # candidate set
            "mentions": unbindable_mentions,
            "dangling_count": max(0, len(orphans) - unbindable_mentions),
            "blocking": max(0, len(orphans) - unbindable_mentions) > 0}
```

Guessing which candidate a mention refers to manufactures attribution. Reporting the floor states
what is provable.
