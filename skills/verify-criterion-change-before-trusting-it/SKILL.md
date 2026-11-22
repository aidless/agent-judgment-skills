---
version: 0.2
name: verify-criterion-change-before-trusting-it
description: Verify a change to a criterion rather than a feature — gates, scanners, checkers, guard tests, judge prompts, and file-selection logic that emit a verdict or a count. Use when widening or narrowing a regex, rule, or threshold, when unifying how tools pick an input, when adding a guard, when a finding count moved and reads as progress, or before running an existing tool to capture a before-baseline. Forces six proofs — decision points enumerated, exemptions declared in-file, the guard proven to bite by naming a file, the A/B control side proven alive, the tally direction checked against a frozen corpus snapshot, and the baseline run proven side-effect free. Trigger phrases include 改判据、加闸、放宽或收紧正则、守卫测试、选择顺序、发现数变了、取基线. Also when the thing being changed is a verdict or enum name — renaming a decision token is a criterion change, and a consumer that substring-matches it can read a disqualification as a pass. Trigger phrases include 改判决词、重命名枚举值、子串匹配判决词、活稿零缺陷、闸非零而表报零.
metadata:
  version: "0.2"
  project-root: /home/liuzewen/Projects/agi-paper-pipeline
  root-note: 正文第 141 行举的那个"第三态不可绑定"的例子来自该工程，会随仓库移动。举例前先 stat 一次；路径失效就换当前工程里的同类例子，不要让一个查无此处的例子承重。
---

# Verify a Criterion Change Before Trusting It

## Overview

Editing a *measurement* — a gate, scanner, checker, guard test, or the logic that picks which file
it reads — makes its next verdict a statement about the new criterion, not about what is being
measured. A green can mean "the rule stopped seeing it"; a red can mean "the tool crashed". This
skill is the six proofs to run before quoting any post-change number, writing it into a report, or
calling something fixed.

Applies when the edit's object is the instrument and its output is a verdict or a count. Does not
apply to ordinary feature TDD, where a red test turning green is itself the signal.

## The test for every proof

> Would this proof fail if my change were wrong in the way it is most likely wrong?

Write the expected-red case before making the change. A proof that cannot fail is decoration.

## Step 1 — Enumerate every place the subject is decided

One decision point per behaviour is the goal; in practice each tool re-implemented it slightly
differently, and fixing the one you noticed leaves the others reporting the old world.

1. Grep for the decision, not the symptom: candidate lists, defaults, existence filters, hardcoded
   paths, `args.X or default` forms.
2. Classify every hit: wrong order / reads only the old source / already routed through the shared
   helper / a tool that *writes*.
3. Keep the classified list with counts read from disk — it is the scope statement, and the count
   is what a later reader checks against.

Never estimate the scope from one file's shape. A "roughly ten files" guess turned into 10
wrong-order + 11 sole-reader + 3 writers on the real scan.

## Step 2 — Collapse to one selector, with exemptions that cost something

- Route all readers through one function; readers that legitimately stay put must declare it **in
  their own source** (a marker line the guard checks), not only in the guard's exemption list. An
  allowlist grants nothing if the reason isn't next to the code that uses it.
- Pin residual debt by name **and** count, asserted from an actual disk scan, so it can only shrink.
  A silently-empty debt list must be distinguishable from a full one — so print the scan result.
- Judge "which one is live" by position, not by directory name. Naming a directory as the marker
  silently exempts every corpus item that never had the alternative.
- Where two inputs must belong to the same object (a tex and its pdf), select them as a pair from
  one call. Independent selectors mix objects and produce a confident, wrong verdict.
- Writers are a separate decision: flipping a writer's selection order redirects a repair that was
  computed against a different file. List them and leave them for a human unless told otherwise.

## Step 3 — Prove the guard bites, three ways

A guard that cannot bite becomes the reason the next migration looks finished.

1. **Red before green**: run it before the fix; it must fail, naming files.
2. **Revert one call site** to the old form, in a scratch copy, and confirm the failure message
   names *that* file. Then restore.
3. **Teach it the new good form.** The guard's own pattern must recognise the shared helper and
   every alias of it. Checked only for the literal new path, it reported nine already-migrated
   files as debt — the blind spot it was written to close, reproduced inside the detector.

Also: any line you inject into many files must be self-contained. An injected
`sys.path.insert(0, str(Path(__file__).resolve().parent))` broke nine files at once because
`Path` wasn't imported there. Run every migrated file, don't re-read them.

## Step 4 — Prove the A/B control side was alive

The classic invalid A/B: the control copy crashes on import, both "sides" then read the same on-disk
record, and you conclude "identical, so the change is inert". Two of these happened in one night.

Before comparing outputs, assert on the control side itself:

- no `Traceback` in its output;
- its exit code came from the tool, not a pipeline (`cmd | tail -8; echo $?` reads `tail`);
- both sides' outputs differ — or you independently proved they must not.

Patch and run the real file with an absolute path, never a temp copy: copies lose sibling-module
resolution. "Both counts are 46" is worthless until each side is shown to have executed.

## Step 5 — Direction first, then attribution, on a frozen snapshot

- Widening a criterion can only add findings; narrowing can only remove them. A count moving the
  impossible way is evidence about the criterion — nothing more.
- **Direction does not name the cause.** A 5→1 blocking drop after a widening was attributed to the
  widening; the real cause was prose edits inside the same window (the runs already had zero absent
  named files, so no regex could have blocked them). The direction check was right; the story wasn't.
- Separate the two variables: freeze a corpus snapshot, run old and new criterion against it, and
  compare **finding sets** (subset relations), not counts. Monotonicity on the snapshot is the
  criterion's property. Then diff the live corpus over the window for content edits, separately.
- When a class is split into "has a disclosure" and "contradicts it", never gate the second on
  `not first` — that hides exactly the sentence that matters.
- Report the new count beside the old one; don't overwrite it. Say which moved because of the ruler.

## Step 6 — A baseline run is an action

Before running any existing tool to capture "before" numbers:

1. Read its argparse for `--apply` / `--write` / `--out`; check whether it rewrites its own derived
   record even in dry-run mode.
2. Snapshot the record files it owns (and mtimes), then diff after.

A dry run of a recovery tool left the corpus untouched but rewrote its own JSON so that
`recovered` held pending items — and a passing test turned red, which then read as if someone had
committed a change. "Read-only" is not the same as "no side effects". The red was still useful: it
located a tool contradicting its own docstring, which is the defect to fix, not the test.

## Special case — the criterion you changed is a verdict *name*

Decision tokens (`QUALIFIED`, `FALSE_PRESENT_NAMED`, an rc class) are a contract with every consumer
that compares them, so touching one owes the six proofs above. The two failure shapes point opposite
ways.

- **Sniffing instead of comparing.** `doctor_reviewer.py` judged its own fixtures with
  `all("QUALIFIED" in r for _, r in rows)` over *formatted messages*. `UNQUALIFIED_NOISY` contains
  `QUALIFIED`, so it printed `PASS: reviewer channel qualified` one second after refusing both
  fixtures (3 false positives where the cap is 1, 2 on the clean control where the cap is 0). A token
  that is a substring of its own negation can never be sniffed — that reading turns "we could not
  tell" into a licence to record 44 manuscripts' verdicts as accepted against a judge measured at
  precision 0.50.
- **Pinning a name nobody exports.** `author_decision_table.py` compared `class == 'FALSE_PRESENT'`
  while the gate had long written `FALSE_PRESENT_NAMED`, and printed `release=0` for a day beside a
  gate at `rc=1`; a run holding three named-but-absent files vanished from the summary. Equality
  against a literal you do not share is a silent zero, not a strict check.

Repair in this order —

1. The producer exports the vocabulary beside the place that decides (`QUALIFIED`, `VERDICTS`, `RC`)
   and says why in a comment right there.
2. Consumers import it and compare with `==` / `!=`. Where the rule is "any member of a family",
   match the documented prefix instead — that is what actually landed for `FALSE_PRESENT`, so do not
   claim `==` is the only shape. A prefix survives a rename inside the family and stops being exact;
   name that trade-off where the match is written.
3. Add a source guard for the old form and teach it the new one — recipe "1-2" in
   `references/instrument-recipes.md` is the same rule applied to selectors.
4. Re-check direction. A count that *falls* after a rename or a widening is not progress. "3 of 5
   runs fail" displaced "5" only because the URL regex required a scheme and so never saw the
   scheme-less form two live papers use; the 5 was right. Before accepting a lower number, show the
   extraction can see the syntax this corpus actually contains.

Say what the guard does not cover, in the same breath as the green. In the pipeline above its pattern
names `QUALIFIED` alone (a new token needs its own), it scans top-level `tools/` and `gates/` only,
and the `FALSE_PRESENT` family still has no exported constant — the producer plus four tools and
four tests each retype the literal. That debt is the next rename's bug, not a closed item.

## Cross-cutting rules

- **A crash's exit code is not a verdict.** A gate whose final `print` raised `NameError` reported
  red for 1.5 hours while measuring nothing, and eleven unit tests stayed green because none of them
  reached that line. Add a smoke test that runs `main()` and asserts only "no Traceback + the tally
  line appears". Don't assert the rc *value* — that is a judgement about the corpus.
- **Re-count with the tool's own regex.** An ad-hoc grep miscounts on optional arguments
  (`\bibitem[Anon(2026)]{key}`), BRE braces (`\{`), and LaTeX escapes (`\_` — an unescaped
  `grep "foo_bar"` returns 0 and the resulting "the paper never mentions it" is false). Verify a new
  exclusion fires on one known sample before trusting a zero.
- **Never pass a criterion by rewording.** If a repair moves a claim outside the pattern, it is
  indistinguishable from a real fix. Re-read the whole edited sentence and ask whether the promise
  is still there, now invisible; pair each widening with negative controls for the opposite
  direction, added in the same edit.
- **Positive controls must not pin permanent defect.** Assert that the *wording* is still recognised
  on some item, and that repaired items land in a visible class rather than vanishing from the
  report.
- **Unbindable findings get a third state.** Report the candidate set, the mention count, and a
  provable floor (`dangling = max(0, orphans - mentions)`); block on the floor. Never guess
  attribution to turn a gate green.

## Reporting

State, with artifact paths: the enumerated counts, which proofs were run and their output, the
tally before/after and which variable moved, and anything left undeclared. A number you cannot
point at a run's stdout for is a claim, not a measurement.

## Worked example

`tools/manuscripts.py` (one selector, `pair_for`, position-based `is_live`) and
`tests/test_manuscript_order.py` (order rule, declaration rule, debt pinned by scan count, plus a
test for the unbindable third state) under `/home/liuzewen/Projects/agi-paper-pipeline` show every
step above landed. Treat those paths as an example shape, not a dependency.

## Resources

`references/instrument-recipes.md` — copyable skeletons: the guard test with its bite-proof
procedure, the A/B harness with control-side liveness assertions, the frozen-snapshot monotonicity
check, the pre-baseline inspection, and the re-count-with-the-tool's-own-regex pattern. Load it when
writing the guard or the A/B, not before deciding whether they are needed.
