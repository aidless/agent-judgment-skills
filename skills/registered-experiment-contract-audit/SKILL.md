---
version: 0.0.0-local
name: registered-experiment-contract-audit
description: Audit a registered experiment's identity and budget contract before it enters a paper, ledger, or claim. Use when a run is about to launch, when a finished run must be judged admissible, when inheriting a batch from a waiter or daemon you did not start, when adding a production guard so the mismatch cannot recur, or when scoping a rerun after a defect. Triggers on claims that a run "succeeded" - an exit code of 0, complete JSON, or a full set of report fields are NOT evidence of contract conformance. Recompute declared values from raw data before accepting them; a declared value can be stale while the data beneath it is correct, so never void a batch on a single field's mismatch without identifying which layer is actually wrong. 触发词：这批数据能不能进论文、这算不算废、rc=0 是不是就成功了、继承别人跑的批次、跑完了但数字对不上、要不要整批作废、claim manifest 刷新、预算与身份对不上、报错了算不算失败。
---

# Registered Experiment Contract Audit

## The core rule

A run is admissible when **three layers agree**: the declared design, the manifest, and the value you recompute from raw. Process exit status, JSON well-formedness, and report-field completeness are *not* evidence of anything.

The failure mode this skill exists to prevent: reading a single mismatched field, concluding the batch is void, and discarding a run whose data was fine.

## Step 0 — Establish which layer is lying

Before concluding anything, identify the **direction** of the mismatch. A wrong number tells you nothing until you know which artifact produced it.

| Layer | Produced by | Trustworthy for |
|---|---|---|
| Declared design / config | The experimenter, before launch | Intent only |
| Manifest | The data-prep step | Labels, counts, hashes it wrote |
| Runtime snapshot | The runner, at launch | Which data root was actually opened |
| Raw data | The corpus itself | Ground truth — recompute from here |

Recompute from raw, then ask: *which layer disagrees with raw?* A stale label in one artifact does not contaminate the others. Quote the direction explicitly in any verdict: "field X in artifact Y disagrees with recomputed Z", never "the batch is invalid".

## Step 1 — Pre-launch trace

Follow the real path `producer → manifest → runtime → raw` and record the **actual** path at each hop. Do not accept a declared value from a single file; read every hop.

Check before spending compute:

1. Config file actually read by the runner (not the one you edited).
2. Interpreter and environment the runner resolves to — verify the venv, don't assume it.
3. Input hash pinned at launch vs. now.
4. The data root the runner opens at runtime — compare against the root the manifest describes.
5. The budget: sequence length, sample count, or grid extent, and which artifact asserts it.
6. Whether any already-completed batch shares a `DONE` marker, a filename, or a results directory. **Two batches that both look complete are the signature trap.**
7. Whether a waiter's gate is reachable, or whether it waits on a condition that will never arrive.

## Step 2 — Build a red fixture

Construct a negative case from a known-mismatched artifact and **watch the gate go red** before trusting it. A gate that has only ever returned green is untested.

Make the injection hit **the inferred quantity**, not the quantity being fitted. Deleting a whole file or emptying a directory is a no-op for many checks.

## Step 3 — Run positive and negative on the real environment

No mocks for the deciding test. Use the real interpreter and the real data. If a remote runner defaults to one interpreter, pass the shell flag explicitly for shell scripts.

Watch for the two most common silent failures:

- A test module absent from the target venv (`No module named pytest`) — the suite did not fail, it **never ran**. Treat as unverified.
- A default argument naming a model or path that does not exist on disk, where the only reference to it is the script's own default.

## Step 4 — Post-run independent recompute

Recompute from **raw**, never from the report the run itself wrote. At minimum:

- row count, and rows × width against the declared total
- grid coverage: every cell present, no gaps
- means recomputed by weighting, not by averaging means
- the acceptance predicate itself, re-derived

For packed corpora, distinguish these two quantities explicitly:

- **corpus token count** — tokens before packing; the remainder is dropped
- **packed token count** — `n_rows × seq_len`, always an exact multiple

A manifest that stamps the corpus count into a field a gate compares against `n_rows × seq_len` asserts an identity that **cannot hold for any corpus with a partial tail**. That is a defective gate, not corrupt data. Check divisibility before blaming the corpus: if the declared total is not divisible by the declared row width, the field is a category error, not a mismatch.

## Step 5 — Verdict and containment

When layers disagree:

- **Quarantine, never delete.** Move aside; leave the bytes readable.
- **Do not** connect the batch to a paper, ledger, or claim.
- Re-run under a **new data root** so old and new bytes can never be conflated.
- Record the verdict as a direction ("field X disagrees with recomputed Y"), never as a blanket invalidation.

## Step 6 — Make the mismatch unrepeatable

Auditing is containment; a guard is prevention. Once a direction is named, add the check that would have caught it, in the production path rather than only in the test.

**Place the guard before the first side effect.** Before hashing a file, before printing the corpus, before `memmap` or a data load. A guard that runs after the expensive or destructive step still lets the damage happen. Assert this positionally (AST or line numbers) instead of reading the code and believing it.

**Delete any silent overwrite adjacent to the check.** A line like `cfg[key] = other[key]` immediately before comparing them makes the guard unfailable — it can never disagree with the value it is about to validate. Search for that assignment explicitly and expect zero hits.

**Classify every red light into one of three kinds.** Only the third is a real red:

| Red | What it means | What to do |
|---|---|---|
| Environment block | import failure, `Ran 0 tests`, missing package | the suite never ran; find an interpreter that has the dependency, or record it as unverified — do not install without asking |
| Constructive red | a fixture that cannot reach the code under test | fix the fixture, then re-run |
| True red | the assertion fires on the missing behaviour | this is the signal you wanted |

A `Ran 0 tests` line reported as a pass is the most common way a guard ships untested.

**Match the production exception type exactly.** A test expecting `ValueError` against a function that raises `SystemExit` is asserting a fiction; the mismatch surfaces as a confusing failure rather than as the intended red light.

**A negative test needs a paired positive.** Building the expected value from the object under test — `drifted = dict(base)` when `base` lacks the key — compares equal by construction and passes forever. Assert the positive control against a constant, and have it drive the real loop far enough to write output. A negative that only proves "the gate can go red" does not prove the gate can stay green when the input is right.

Changing a design dict also breaks any consumer that asserts on its exact key set. That is the new guard working. Record it as expected rather than loosening the consumer.

## The auditor

Materialize before use, then run against the real artifacts. Read-only by design — it never writes, moves, or deletes.

```python
#!/usr/bin/env python3
"""Recompute a registered experiment's budget from raw. Read-only."""
import argparse, json, os, sys

FIELDS = ("n_rows", "seq_len", "total_tokens", "bin", "sha256")

def reconcile_records(a, rc):
    """Second layer: do the per-cell records agree with the declared budget?

    Only NON-divergent records are held to the full budget -- an early stop is a
    measured outcome, not a contract violation. A shortfall smaller than one step
    is a partial final step, not drift.
    """
    if not os.path.isfile(a.raw):
        print(f"BLOCKED: no raw records at {a.raw}"); return 3
    rows = []
    for i, line in enumerate(open(a.raw, encoding="utf-8"), 1):
        line = line.strip()
        if not line: continue
        try: rows.append(json.loads(line))
        except Exception as e:
            print(f"BLOCKED: raw line {i} unreadable: {e}"); return 3

    design = None
    if a.snapshot:
        if not os.path.isfile(a.snapshot):
            print(f"BLOCKED: no snapshot at {a.snapshot}"); return 3
        try:
            doc = json.load(open(a.snapshot, encoding="utf-8"))
        except Exception as e:
            print(f"  BLOCKED: snapshot unreadable: {e}"); return 3
        design = doc.get("design") if isinstance(doc.get("design"), dict) else doc
    if design is None:
        print("  NOTE: pass --snapshot; the manifest does not carry the design. "
              "record layer skipped.")
        return rc

    keys = [k.strip() for k in a.budget_keys.split(",") if k.strip()]
    if not all(k in design for k in keys):
        print(f"  NOTE: design lacks {keys}; record layer skipped.")
        return rc
    budget = 1
    for k in keys: budget *= design[k]
    step = 1
    for k in keys[:-1]: step *= design[k]

    held = [r for r in rows if not r.get(a.diverged_key)]
    off = len(rows) - len(held)
    seen = sorted({r[a.tokens_key] for r in held if a.tokens_key in r})
    print(f"  records  total={len(rows)} non-divergent={len(held)} diverged={off}")
    print(f"  budget   {' x '.join(keys)} = {budget} (one step = {step})")
    print(f"  observed non-divergent token counts = {seen}")
    if off:
        print(f"  NOTE: {off} diverged records excluded from the budget identity; "
              f"an early stop is a measured outcome, not a contract violation.")
    if not seen:
        print(f"  NOTE: no '{a.tokens_key}' field on non-divergent records; skipped.")
        return rc
    if all(t == budget or 0 < budget - t < step for t in seen):
        print("  OK: non-divergent records match the declared budget "
              "(a shortfall under one step is a partial final step).")
        return rc
    for t in seen:
        if t == budget or 0 < budget - t < step: continue
        ratio = t / budget if budget else 0
        print(f"  MISMATCH: a non-divergent record consumed {t}, budget {budget} "
              f"(~{ratio:.2f}x).")
        if t > budget and 1.5 < ratio < 8:
            print(f"  DIRECTION: a factor near a power of two means the run executed at a "
                  f"LARGER scale than the design declares. Name the scale field; "
                  f"do not void the data.")
    return 1

def cross_check_scale(a, rc):
    """Third layer: does the snapshot claim the same scale the manifest describes?

    This is the cheapest check and the one that fires earliest -- a scale declared
    in two artifacts that disagree is a defect regardless of what the records say.
    """
    doc = json.load(open(a.snapshot, encoding="utf-8"))
    design = doc.get("design") if isinstance(doc.get("design"), dict) else doc
    m = json.load(open(os.path.join(a.root, "manifest.json"), encoding="utf-8"))
    ds, ms = design.get("seq"), m.get("seq_len")
    if ds is not None and ms is not None and ds != ms:
        print(f"  SCALE: snapshot seq={ds} but manifest seq_len={ms}. "
              f"Name the design field; do not void the data.")
        return 1
    print(f"  scale   snapshot seq={ds} matches manifest seq_len={ms}")
    return rc

def recompute_report(a, rc):
    """Fourth layer: recompute the report's aggregates from the raw records.

    A report the run wrote about itself is not evidence. Recompute rather than
    re-read, and require every cell to be matched -- an unmatched cell is a gap
    in coverage, not a rounding difference.
    """
    if not os.path.isfile(a.report):
        print(f"  BLOCKED: no report at {a.report}"); return 3
    try:
        report = json.load(open(a.report, encoding="utf-8"))
    except Exception as e:
        print(f"  BLOCKED: report unreadable: {e}"); return 3
    cells = report.get("cells")
    if not isinstance(cells, dict):
        print(f"  NOTE: report has no 'cells' mapping; recompute skipped.")
        return rc
    keys = [k.strip() for k in a.cell_keys.split(",") if k.strip()]
    rows = [json.loads(l) for l in open(a.raw, encoding="utf-8") if l.strip()]
    # Only records that carry the aggregated field can produce a report value.
    # Reference rows typically lack it, and a report legitimately omits them --
    # so scope coverage to what is actually aggregable, or it false-positives.
    agg = a.agg_key
    grouped = {}
    for r in rows:
        if agg in r and all(k in r for k in keys):
            grouped.setdefault(tuple(r[k] for k in keys), []).append(r)
    bad = 0
    for cell_id, cell in cells.items():
        parts = str(cell_id).split("|")
        if len(parts) != len(keys):
            continue
        lookup = tuple(int(p) if p.lstrip("-").isdigit() else p for p in parts)
        bucket = grouped.get(lookup)
        if not bucket:
            print(f"  COVERAGE: report cell {cell_id} has no matching raw records.")
            bad += 1
            continue
        if "delta_mean" in cell and agg in bucket[0]:
            vals = [float(r[agg]) for r in bucket if agg in r]
            got = sum(vals) / len(vals)
            if abs(got - float(cell["delta_mean"])) > a.report_tolerance:
                print(f"  MISMATCH: cell {cell_id} delta_mean={cell['delta_mean']} "
                      f"but recomputed {got}.")
                bad += 1
    # Coverage is two-sided. A cell the report omits is as much a defect as one
    # whose value is wrong, and iterating the report alone can never see it.
    reported = set()
    for cell_id in cells:
        parts = str(cell_id).split("|")
        if len(parts) != len(keys):
            continue
        reported.add(tuple(int(p) if p.lstrip("-").isdigit() else p for p in parts))
    for lookup, bucket in grouped.items():
        if lookup not in reported:
            label = "|".join(str(x) for x in lookup)
            print(f"  COVERAGE: raw has {len(bucket)} record(s) for cell {label} "
                  f"but the report omits it.")
            bad += 1
    if bad:
        print(f"  DIRECTION: the report disagrees with the raw records in {bad} "
              f"place(s). Recompute from raw, do not trust the report.")
        return 1
    print(f"  report   recomputed {len(cells)} cells from raw; all agree, "
          f"and raw has no cell the report omits.")
    return rc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="data root containing manifest.json")
    ap.add_argument("--bin-bytes", type=int, default=4, help="bytes per token element")
    ap.add_argument("--raw", help="optional per-cell records (JSONL) to reconcile")
    ap.add_argument("--snapshot", help="optional config snapshot JSON holding the design")
    ap.add_argument("--budget-keys", default="seq,batch,steps",
                    help="design keys whose product is the per-cell token budget")
    ap.add_argument("--diverged-key", default="diverged")
    ap.add_argument("--tokens-key", default="tokens")
    ap.add_argument("--report", help="optional aggregated report JSON to recompute from raw")
    ap.add_argument("--cell-keys", default="fmt,bits,s",
                    help="raw keys that identify one report cell, in cell-id order")
    ap.add_argument("--report-tolerance", type=float, default=0.0,
                    help="absolute tolerance when comparing recomputed means")
    ap.add_argument("--agg-key", default="delta",
                    help="raw field the report averages; rows lacking it are not aggregable")
    a = ap.parse_args()

    mp = os.path.join(a.root, "manifest.json")
    if not os.path.isfile(mp):
        print(f"BLOCKED: no manifest at {mp}"); return 3
    try:
        m = json.load(open(mp, encoding="utf-8"))
    except Exception as e:
        print(f"BLOCKED: manifest unreadable: {e}"); return 3

    nr, sl = m.get("n_rows"), m.get("seq_len")
    tt = m.get("total_tokens")
    if not all(isinstance(v, int) for v in (nr, sl, tt)):
        print(f"BLOCKED: missing integer fields: "
              f"{[(k, m.get(k)) for k in ('n_rows','seq_len','total_tokens')]}"); return 3

    print(f"root={a.root}")
    print(f"  declared  n_rows={nr} seq_len={sl} total_tokens={tt}")
    packed = nr * sl
    print(f"  recomputed n_rows*seq_len = {packed}")
    print(f"  gap = {tt - packed}")

    # Category check: is total_tokens a corpus count that never divides evenly?
    if tt % sl != 0:
        print(f"  NOTE: total_tokens % seq_len = {tt % sl} != 0 -> total_tokens is a "
              f"pre-packing corpus count; a gate asserting total_tokens == "
              f"n_rows*seq_len is structurally defective, not evidence of corrupt data.")

    rc = 0
    binp = m.get("bin")
    if binp:
        bp = os.path.join(a.root, binp)
        if os.path.isfile(bp):
            count = os.path.getsize(bp) // a.bin_bytes
            print(f"  raw      {binp} bytes={os.path.getsize(bp)} elements={count}")
            if count == packed:
                print("  OK: raw token count matches n_rows*seq_len; the corpus is intact.")
            else:
                print(f"  MISMATCH: raw elements {count} != n_rows*seq_len {packed}")
                print("  DIRECTION: the corpus disagrees with the manifest.")
                rc = 1
        else:
            print(f"  BLOCKED: manifest names bin {binp} but it is absent"); rc = 2

    if packed != tt and rc == 0:
        print(f"  DIRECTION: manifest field total_tokens disagrees with recomputed "
              f"packed count. Do NOT void the batch - name this field.")
        rc = 1

    if a.raw:
        rc = reconcile_records(a, rc)
    if a.snapshot and a.report:
        rc = cross_check_scale(a, rc)
        rc = recompute_report(a, rc)
    return rc

if __name__ == "__main__":
    sys.exit(main())
```

Four layers, each one cheaper than the next, and each only run when you pass its inputs. Manifest arithmetic and the indivisible-`total_tokens` check always run. `--raw --snapshot` adds the record budget. `--report` adds the two-sided coverage check and the cell recompute, plus the snapshot-vs-manifest scale cross-check. Report the direction, never a bare verdict.

Exit codes: `0` layers agree · `1` recomputed mismatch, direction named · `2` artifact named but absent · `3` blocked, contract unreadable.

## Case record — verified

A registered quantization experiment kept two data roots, `seq_len` 2048 and 512, both stamped with the **same** `total_tokens = 51044340`. The 512 root held 99695 rows, the 2048 root 24923. Raw byte counts confirmed each root's own width exactly (51043840 and 51042304 elements).

The correct finding: `total_tokens` is a pre-packing corpus count carried across both roots; `51044340 % 512 = 500 ≠ 0`, so the acceptance gate's identity `n_rows * seq_len == total_tokens` could never hold for either. **The data was sound and the gate was defective.** An initial reading of the same evidence reversed the direction and would have voided a valid batch.

The gate stack around it was sound: a manifest validator refusing a width mismatch, a guard suite exercising both accept and reject, an acceptance script rejecting snapshots pointing at the superseded root, and a new data root for the rerun so bytes could not be conflated.

## Resources

No bundled files — materialize the auditor above into a working directory before use, and run it against the real artifacts. Report the exit code and the named direction, not a summary verdict.
