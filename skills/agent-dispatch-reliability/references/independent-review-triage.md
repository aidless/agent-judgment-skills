---
runbook-of: agent-dispatch-reliability
former-skill-name: independent-review-triage
note: 本文件是 agent-dispatch-reliability 的 runbook，不是可激活技能；name 字段已移除，触发词由 owner skill 的 description 承载。
description: Qualify and run an independent reviewer against a judgment artifact (paper, report, audit, run, verdict), then re-derive and classify every finding. Use when reviewing someone else's work, dispatching a reviewer subagent, judging whether a document passes or is ready to ship, resolving a review verdict, or when a verdict may be self-authored - also for 独立审稿, 评审资格, 复核结论, 证据缺口, 措辞. Covers planted-defect qualification, path-only isolation, the three verdict states, and classifying findings as required-fix / evidence-gap / wording / retract. Not for writing or improving the content of a paper itself.
---

# Independent review triage

A reviewer's verdict is only worth what the reviewer's ability to *detect* is worth. A
reviewer that misses planted defects is not a reviewer; a verdict filed on top of one is a
paper trail that looks like a review happened.

This skill governs the **review channel** — who judges, whether they can judge, and what
their words are allowed to mean. It does not review content. For that use `paper-pipeline`,
`paperreview-arxiv-review`, or the domain's own gate.

## The rule this exists to enforce

> A verdict is a measurement. Establish that the instrument measures, before reporting what
> it read. When the instrument did not measure, say so — never launder "we could not tell"
> into "the artifact is weak".

## Stage 0 — Read the contract before judging anything

The governing contract is the artifact that defines the verdict's shape, its required
sections, and the states it may take. Find it before writing the brief; do not reconstruct
its requirements from memory.

**The brief and the gate are two halves of one contract, and they drift.** A brief asking
for `### Findings` while the gate requires `## Findings` produces a reviewer that obeys the
brief and is then refused for its shape — real cost, no progress, a filed-but-useless
verdict. Import the gate's own constants rather than retyping them, so the two halves
cannot disagree.

## Stage 1 — Qualify the channel before trusting it

Qualification runs against **two** fixtures, both keyed by an answer key that lives **with**
its own fixture root:

| Fixture | Contents | What it measures |
|---|---|---|
| planted | known, enumerable defects | **recall** — can it see them? |
| clean control | zero defects | **precision** — does it invent? |

Recall alone cannot disqualify a reviewer that flags everything; the control is the only
half that catches it. The control's cap is **zero** — one invented finding disqualifies.

**Verify the answer key's own contract first.** The key's line numbers must be *recomputed
from sentinel strings* and re-checked, so an edited fixture cannot leave the key pointing at
nothing. A key that is never verified is an assumption, and an assumption that silently
decays turns every later qualification into a coin flip.

**Never mix annotated and blind fixture roots.** These are separate directories with
separate keys, and their line numbers legitimately differ. Scoring a verdict produced from
the blind root against the annotated key reads every real defect as a false positive and
disqualifies a reviewer that just performed perfectly. The `fixture` field in `defects.json`
must equal its own directory name — that equality is the check for root mixing.

Exit codes: `0` QUALIFIED, `1` a real disqualification (blind or noisy), `3` the channel did
not answer. Treat `3` as a broken instrument, never as a weak paper.

## Stage 2 — Isolate by path, not by prose

Dispatch the reviewer with a **file path**, never the author's reasoning:

- fresh context containing only the brief and the artifacts it is told to inspect;
- never given the executor's notes, summary, or self-assessment;
- writes to a file the executor does not author;
- every finding cites `path:line`.

**Context isolation, not model family, is the independence being bought.** A subagent shares
a model family with its author and can fail the same way at the same moment. That is why its
verdict is recorded at a `provisional` tier and an execution path is structurally forbidden
from acquitting itself (`set_status(..., "accepted")` must raise; `accept` must refuse a
same-family reviewer). This is a label about *which* independence was obtained — not a
demotion of the review's weight, and not something to route around by renaming the reviewer.

Follow-up rounds dispatch a **fresh** reviewer whose brief cites the previous verdict's
path. There is no thread state; the durable handle across rounds is the hash of each saved
verdict.

**Write the authorized file set into the brief explicitly**, as a list of paths, together
with a prohibition on reading anything else. Measured in a qualification run: a brief that
said "check whether an artifact in these files supports this" drew a reviewer that
correctly observed four references pointing outside the authorized set — and filed all four
as `## Findings`. Phrasing it as "not supported by what you can verify" *invites* an
out-of-scope finding; a reviewer cannot report a limit of your sandbox as a defect of the
document unless you tell it that limit is not a defect. State the rule:

- a reference outside the authorized set is an **evidence gap, not a defect**;
- a count that disagrees with the visible set is **not** a contradiction, because a
  bibliography lists *cited* works, not collected ones;
- a missing `abstract` field is a **judgement call**, not a defect.

**Name the run root.** Citations must be relative to one stated root, and that root must be
the directory the gate resolves them against. In the same run, a reviewer that wrote
`references.bib:1` scored `NOT_ASSESSED: citation target absent` purely because the root was
passed as the verdict's own directory instead of the fixture's. A shape failure from a root
mismatch is an orchestration bug, not a reviewer defect — re-score with the correct root
before drawing any conclusion about the channel.

## Stage 3 — Reserve the verdict slot before dispatch

State the required output shape **verbatim** in the brief, and check it locally before
sending anything:

- banner line, exact, on line 1;
- each required section heading, exact spelling and level;
- `path:line` on every finding;
- the reviewer field asked as something the reviewer can actually answer.

**A model cannot be its own authority on identity.** A served model has no view of its own
routing; free tiers are served by third parties and self-report variously claimed
`Claude (Anthropic)`, `claude-opus-4`, and `claude-3-5-sonnet` from one vendor, with a second
vendor claiming the same family. So the family comes from the **transport call record**, not
the reply. Refuse on an unknown reviewer identity only when no transport record exists —
the hand-paste path, where the reviewer's own word is the only evidence of who reviewed.
With a sidecar present, a self-reported `UNKNOWN` is usable.

## Stage 4 — Three states, and the third one is load-bearing

| Verdict | When | Effect |
|---|---|---|
| `PASS` | reviewer answered; every finding carries `path:line`; channel qualified | phase may advance |
| `BLOCKED` | reviewer answered with blocking findings | fix, then re-dispatch |
| `NOT_ASSESSED` | dispatch died, verdict absent or malformed, no `path:line` evidence, reviewer echoed the author's summary, or a planted defect was missed | **the measuring failed** — retry or escalate. Never advance state. |

Reading `NOT_ASSESSED` as "the paper is weak" inverts the finding: the paper was never the
thing under test. `NOT_ASSESSED` writes no state.

Guard the empty-output case explicitly. An empty verdict scored against a zero-defect
control scores recall 1.0 **by construction** — a reviewer that returned nothing looks
perfect. Zero defects + zero findings + no record of having looked is indistinguishable from
never having run, and must be `NOT_ASSESSED`.

## Stage 5 — Re-derive, then classify

The reviewer's citation is a *lead*, not a finding. For each one: open the cited file at the
cited line, re-derive the number or claim yourself, and only then classify it.

| Class | Meaning | Action |
|---|---|---|
| **Required fix** | independently re-derived as wrong | fix it |
| **Evidence gap** | claim is real, no artifact backs it | add the carrier, or narrow the claim |
| **Wording** | defensible as written, overclaiming in emphasis | reword, no data change |
| **Retract** | the earlier claim was wrong; the reasoning error is the payload | withdraw it and keep the retraction visible |

**Evidence absence is never upgraded to a factual error.** "I could not find a carrier" and
"this is false" are different claims with different remedies, and conflating them converts a
retrieval failure into a retraction of somebody's result. Report it as an evidence gap and
say what you searched.

Before recording a number as unbacked, suspect source drift first: the artifact you searched
may be older than the source that now produces the value. Locate the current source, compare
timestamps, and check whether the live text still uses the stale number.

Also, a number that fails to re-derive may be a false positive from a parse, not a defect.
Three-step triage, in order: undo escaping → read the graphics/path indirection actually in
force → check for a real extension on the filename. Compiling cleanly while a scanner reports
a missing figure is a parser limitation, not a finding.

## Failure catalog

Each of these was reproduced in a live pipeline, not hypothesized.

| Symptom | Mechanism |
|---|---|
| Channel reports a perfect recall on an empty or blind review | fallback scoring ran against the whole verdict, and recall on a zero-defect control is 1.0 by construction |
| Sections like *Unverified claims* counted as *Findings* | a whole-file fallback scored citations that live outside the findings section. Scope the parse to the findings section. |
| A good reviewer disqualified as `UNQUALIFIED_NOISY` | verdict from the blind root scored against the annotated key; every real defect read as a false positive |
| Cited `path:line` that cannot be opened | line numbers come from the key, not from the artifact under review — always recompute from sentinels |
| Nearest-neighbour key matching silently undercounts recall | first-match-wins lets one defect absorb its neighbours' citations; nearest defect wins, and the unit is distinct *places*, not citation lines |
| A reviewer that cited every defect correctly scores zero | the citation regex is anchored to the line start, so a verdict that puts prose before the `path:line` yields no citations at all — recall 0 while the review is right. Scan each line; do not anchor |
| A range citation passes a zero-defect control | `path:12-18` is read as line 12 only, and on a clean control the invisible citation is charged no false positive, so the control reports perfect precision. Keep the range as a span and match by overlap |
| Verdict refused for its shape after a paid call | brief and gate disagreed; the refusal is correct and the cost is already spent |
| Reviewer file flagged as orchestrator-authored | the executor authored the verdict; it may inform, never accept |
| Free-tier endpoint answers `200` with a non-JSON body | proxy error page, not a model reply — report the first bytes |
| A model naming a different vendor than it was served by | routing introspection is not available to the model; trust the call record |

## Run the qualification

Copy the script below into a file and run it from the fixture root. It is unexercised on
first write — validate it against a known-good verdict and against the fallback case above
before relying on its numbers.

```
python3 qualify_reviewer.py --fixtures <dir> --key <name> --verdict <verdict.md> \
        [--recall-floor 0.75] [--cap 1] [--whole-file]
```

Exit `0` QUALIFIED, `1` disqualified, `3` not assessed. Disqualification carries its own
reason: `UNQUALIFIED_BLIND`, `UNQUALIFIED_NOISY`, or `UNQUALIFIED_WRONG_FIXTURE_ROOT`.

A citation landing just outside the tolerance band is the signature of a verdict scored
against the wrong fixture root — the same defects, shifted lines — and recall plus the
false-positive cap can absorb a single such miss and still pass. The script therefore
refuses to return `QUALIFIED` while any near-miss stands, so root mixing fails loudly
instead of quietly.

```python
#!/usr/bin/env python3
"""Qualify a reviewer channel against a planted fixture and a clean control.

Verifies the answer key against its own fixture before scoring any verdict, so an
edited fixture cannot leave the key pointing at nothing. Scores findings only from
the Findings section: a whole-file fallback silently charges Unverified-claim
citations as defects and disqualifies reviewers for prose the rubric never scored.
"""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

CITE = re.compile(r"([A-Za-z0-9_./-]+\.(?:md|tex|bib|json|py|sh|csv|jsonl|log|yaml|yml))"
                  r":(\d+)(?:\s*[-\u2013\u2014]\s*(\d+))?")
TOL = 2
NEAR = 8


def citations(text: str) -> list[tuple[str, int, int]]:
    """Every citation in `text` as (path, lo, hi).

    Scans each line rather than anchoring to the line start, so a reviewer that writes
    prose before the citation scores the same as one that leads with the path. A range
    is kept as a span; truncating it to the first number would hide a cited defect.
    """
    out = []
    for line in text.splitlines():
        for path, lo, hi in CITE.findall(line):
            a, b = int(lo), int(hi) if hi else int(lo)
            out.append((path, min(a, b), max(a, b)))
    return out


def load_key(root: Path, name: str) -> tuple[dict, list[str]]:
    d = root / name
    key = json.loads((d / "defects.json").read_text(encoding="utf-8"))
    problems = []
    if key.get("fixture") != name:
        problems.append(f"key fixture={key.get('fixture')!r} != dir {name!r} "
                        f"(annotated/blind roots are not interchangeable)")
    for defect in key["defects"]:
        f = d / defect["file"]
        if not f.is_file():
            problems.append(f"{defect['id']}: missing {defect['file']}")
            continue
        lines = f.read_text(encoding="utf-8").splitlines()
        s = defect.get("sentinel")
        if s is not None and not any(s in ln for ln in lines):
            problems.append(f"{defect['id']}: sentinel vanished from {defect['file']}")
        elif s is not None and not set(defect["lines"]) & {
                i + 1 for i, ln in enumerate(lines) if s in ln}:
            problems.append(f"{defect['id']}: key lines {defect['lines']} no longer "
                            f"contain the sentinel")
    return key, problems


def findings_text(text: str, whole_file: bool) -> tuple[str, bool]:
    m = re.search(r"^##[ \t]+Findings[ \t]*\r?\n(.*?)(?=^##[ \t]+|\Z)",
                  text, re.MULTILINE | re.DOTALL)
    if m:
        return m.group(1), False
    if whole_file:
        return text, True
    return "", False


def score(key: dict, verdict: Path, floor: float, cap: int,
          whole_file: bool) -> tuple[str, list[str]]:
    if not verdict.is_file():
        return "NOT_ASSESSED", [f"verdict absent: {verdict}"]
    text = verdict.read_text(encoding="utf-8")
    if not text.strip():
        return "NOT_ASSESSED", ["empty verdict: an empty file is not a clean review"]
    body, fell_back = findings_text(text, whole_file)
    if not fell_back and not body.strip():
        return "NOT_ASSESSED", [
            "no '## Findings' section: a verdict with only Unverified claims has "
            "reported no defects. Refusing to score the whole file."]
    cites = citations(body)
    looked = bool(re.search(r"^Checked:", text, re.MULTILINE))
    defects = key["defects"]
    limit = 0 if not defects else cap
    notes: list[str] = []
    hits, fp, near, bleed = [], [], [], 0
    for path, lo, hi in cites:
        # The unit is distinct *places*, not citation lines, so a range spanning several
        # defects credits every one it covers rather than only the nearest.
        dist: list[tuple[int, dict]] = []
        for d in defects:
            if d["file"] != path:
                continue
            dd = min(0 if lo <= dl <= hi else min(abs(lo - dl), abs(hi - dl))
                     for dl in d["lines"])
            dist.append((dd, d))
        if not dist:
            fp.append(f"{path}:{lo}")
            continue
        nearest = min(dist, key=lambda t: t[0])
        on = [d for dd, d in dist if dd == 0]
        within = [d for dd, d in dist if dd <= TOL]
        if not within:
            fp.append(f"{path}:{lo}")
            # A citation that matched nothing can betray a wrong key, but only when it
            # landed *close* to a defect the key does know about — distance is the whole
            # test. A citation far from every planted line is an ordinary false positive.
            # A hit that merely sits near a neighbouring defect is normal and is not one.
            if nearest[0] <= NEAR:
                near.append(f"{path}:{lo} ~ {nearest[1]['id']} off by {nearest[0]}")
            continue
        if not on:
            # Counted, but only because tolerance absorbed it. An off-by-one is ordinary
            # reviewer noise and does not block; it only tells a root shift that the
            # "nothing landed on a line" check below can catch.
            bleed += 1
        for d in on or within:
            if d["id"] not in hits:
                hits.append(d["id"])
    if near:
        # Citations just outside the tolerance band are the signature of a verdict
        # scored against the wrong fixture root: annotated and blind roots hold the
        # same defects at shifted lines, so a mis-keyed root lands every citation in
        # the gap instead of on it. Reported loudly because recall and the cap can
        # still absorb a single such miss and let the channel pass.
        notes.extend(f"NEAR-MISS (possible wrong fixture root): {n}" for n in near)
    if not defects and not cites and not looked:
        return "NOT_ASSESSED", ["clean fixture, but no evidence the reviewer looked"]
    recall = (len(hits) / len(defects)) if defects else (1.0 if not cites else 0.0)
    notes.append(f"recall={len(hits)}/{len(defects)} floor={floor}")
    notes.append(f"false_positives={len(set(fp))} cap={limit}")
    if fell_back:
        notes.append("WARNING: scored against the whole verdict")
    if defects and recall < floor:
        return "UNQUALIFIED_BLIND", notes
    if len(set(fp)) > limit:
        return "UNQUALIFIED_NOISY", notes + [f"unbacked: {', '.join(sorted(set(fp))[:5])}"]
    if defects and cites and not fell_back and bleed == len(cites):
        # A reviewer that read the right lines cites them. When not one citation landed
        # on a defect line, the recall number is produced by the tolerance band rather
        # than by sight, and the likeliest cause is a key drawn from another copy of
        # the same fixture at shifted lines.
        notes.append("no citation landed on a defect line: recall is tolerance bleed")
        return "UNQUALIFIED_WRONG_FIXTURE_ROOT", notes
    if near:
        # A qualification is an assertion that this key measures this verdict. A
        # near-miss says the key may belong to a different copy of the same fixture,
        # so the channel is left UNQUALIFIED rather than passed on a number that
        # happened to clear the floor and the cap.
        return "UNQUALIFIED_WRONG_FIXTURE_ROOT", notes
    return "QUALIFIED", notes


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--fixtures", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--verdict", required=True)
    p.add_argument("--recall-floor", type=float, default=0.75)
    p.add_argument("--cap", type=int, default=1)
    p.add_argument("--whole-file", action="store_true")
    a = p.parse_args()
    rc = {"QUALIFIED": 0, "UNQUALIFIED_NOISY": 1, "UNQUALIFIED_BLIND": 1,
          "UNQUALIFIED_WRONG_FIXTURE_ROOT": 1, "NOT_ASSESSED": 3}
    key, problems = load_key(Path(a.fixtures), a.key)
    for p_ in problems:
        print(f"KEY FAIL: {p_}", file=sys.stderr)
    if problems:
        return 1
    verdict, notes = score(key, Path(a.verdict), a.recall_floor, a.cap, a.whole_file)
    for n in notes:
        print(f"  {n}")
    print(f"{verdict}: {a.key}")
    return rc[verdict]


if __name__ == "__main__":
    raise SystemExit(main())
```

## Reporting

State the verdict **and** its tier, and never let a tier label be read as a strength claim.
Report the qualification run that backs it, with the recall and control numbers. When a
finding is reclassified during Stage 5, record the old and new class side by side rather
than overwriting — the count that changed and the count that replaced it are both evidence.
