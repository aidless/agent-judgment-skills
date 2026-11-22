---
version: 0.0.0-local
name: mutation-harness-self-containment
description: A mutation battery carries a verdict per case AND a claim about what it proves; the harness can be wrong about its own claim in ways its PASS/FAIL output never shows. Use when writing, running or reviewing a mutation battery, negative-control suite, or any script meant to make another check go red — whenever a battery reports all cases behaved as declared, or every case red including the control. Covers live tree mutated, no-op restore that still parses, state leaking between cases, host matchers reading fields the checker ignores, stale expectations when coverage improved, cases that re-implement the gate order instead of calling the real entry, output read after finally restored module globals, a stubbed platform with no state transition, a fake clock whose sleep never advances. Not for guard-test-two-direction-mutation or third-party mutation campaigns (mewt / Stryker / mutmut). Trigger phrases include prove-red、变异电池、跑一发看会不会红、restore 写错了、案例之间串味、host 匹配、期望值过期、电池自证、GREEN by declaration、电池跑赝品、正控先红、桩平台、假时钟。
---

# Mutation battery — self-containment

## Overview

A mutation battery earns its keep by driving a checker red. Its output is two numbers per case —
expected vs observed — and both can be right while the battery proves nothing:

- the mutations may not have been applied where the checker reads (live tree edited, or a copy whose
  "restore" is a no-op that still parses);
- the red may have come from the previous case's edit rather than this case's;
- the battery may have decided *which row noticed* by matching a string in a field the checker never
  evaluates, so a covered hole reads as covered;
- or the battery may never have run the thing it claims to drive — it certified its own re-spelling of
  the production sequence, or read its results back from the wrong process.

The rule: **a battery must carry its own receipt that it left the evidence alone, every case must name
where its red is supposed to land, and every case must run the real entry point inside a world whose
boundaries it actually controls.** Without all three, "all cases behaved as declared" is a claim about
the harness, not about the checker.

## The five ways it lies (evidence side)

| # | failure | how it looked in practice | rule |
|---|---|---|---|
| 1 | **Live tree mutated** | a case flipped 9 booleans in the real carrier (reached through a `paper/evidence → source/evidence` symlink) and the "restore" line was `orig = ... if False else None` — syntactically fine, did nothing. Recovered only because a digest had been printed earlier by luck. | run every case in a scratch copy; md5/sha the target tree at battery start and end and **fail the battery** if it moved |
| 2 | **Partial restore** | the per-case reset restored the evidence dir but a case had also edited `paper/main.tex`, so the next case (expected GREEN) failed for the *previous* case's edit | a case declares everything it may touch; the reset restores all of it, or the scratch copy is rebuilt per case |
| 3 | **Host matcher reads the wrong field** | `col in json.dumps(row)` matched the row's `note` prose ("median of the 198 raw pairs"), so a row that never reads a leaf called `median` looked like it did; a documented hole read as covered | match only the fields the checker evaluates (`locator`, `over`, `quantity`, `column`, `per_row`, `where_derived`, `inputs`); additionally assert no red lands on an unrelated artifact — a red from the wrong file means the mutation was not targeted |
| 4 | **Stale expectation** | a case expected GREEN ("nothing reads this leaf"); after coverage was extended it went RED. Correct behaviour, wrong expectation. | when coverage improves, update the expectation **with a note naming the fix**; never delete the case to make the battery green |
| 5 | **Fixture outside the discriminating band** | for a word-adjacency check, the correct sentence had a 21-character filler and a swapped sentence >50; a window of 20 refused a correct row, a much wider one accepted a swap | measure both edges from the real data and state them in the fixture; see `guard-test-two-direction-mutation` for the general band rule |

## The four ways the harness itself lies (driver side)

These are not about where the mutation landed. They are about the scaffolding that runs the case, and
their symptom is a *whole-battery* verdict that means nothing — all green, or all red including the
control.

| # | failure | how it looked in practice | rule |
|---|---|---|---|
| 6 | **Counterfeit driver** | the first version spelled the executor's `main()` gate order out inside its own case helper and drove those transcribed steps; every case behaved exactly as declared, and production was never invoked once. The battery was proving its own transcription. | the case body calls the **production entry**. Patch only boundaries — command runner, clock, state/receipt paths, and a copy of the registry. Prove the entry ran with a counter incremented *inside* the wrapped function; output shape is not evidence, since a copy produces the same shape |
| 7 | **Reading after the restore** | `finally` swapped the module globals (state file, receipt file) back to the live paths *before* the case read its output, so every case read a live, sleeping executor's heartbeat instead of the scratch artifact — 11 cases red, the unmutated positive control among them. That red described the battery, not the checker. | order is **capture, then restore, then classify** — snapshot everything a case reports while still inside the patched world. Paired halt rule: **a red positive control indicts the battery**; fix the harness before any other row is read as a finding |
| 8 | **Stub with no state transition** | the stubbed platform served a fixed table of rows, so the post-write identity check (is my own newest row there, does the row carry my digest, did the timestamp advance past the pre-run newest) failed on a run that had behaved correctly — a normal landing was read as "bytes unrecoverable". Before the write, the artifact the check looks for does not exist yet. | the stub's **write** verb must mutate the same table its **read** verb serves, carry the payload's own identifiers (name, digest) into the new row, and model first-vs-later differentials if the checker compares them. A read-only stub of a read-write system tests your imagination of the system, not the checker |
| 9 | **Frozen fake clock** | the clock was patched but `sleep` was left real or made a no-op, so the wait loop `while utcnow() < next: … sleep(HEARTBEAT)` never terminated; the case died at the subprocess timeout instead of on a verdict, which looks exactly like "the checker hung" | when you fake time, the fake `sleep` must **advance the same** fake clock, and the loop needs a bounded iteration guard that fails loudly (`"clock never advanced"`) rather than hanging or silently spinning |

## Skeleton

```
md5_before  = digest(TARGET)
entry_calls = 0                                  # the battery's own receipt
table       = []                                 # fake platform, READ AND WRITE share it

def fake_run(args):                              # boundary, no network, no credential
    if verb(args) == "submit":
        table.insert(0, row_for(args))           # WRITE changes what READ will serve
    return proc(stdout_for(args, table))

def fake_step(sec):
    clock += sec                                 # sleeping moves the fake clock

for name, mutate, expect_red, host in cases:
    reset_to_pristine(scratch)
    patch(run=fake_run, sleep=fake_step, utcnow=clock.now,
          STATE=scratch_state, RECEIPT=scratch_receipt)      # boundaries only
    mutate()                                                   # scratch + patched copies
    rc = main()                                                # PRODUCTION entry, not a re-spelling
    captured = read(scratch_state, scratch_receipt)            # BEFORE restoring
    restore_everything()
    bad     = [r for r in captured.rows if r.verdict != "PASS"]
    noticed = {r.line for r in bad} & expected_hosts(host)
    leak    = {r.artifact for r in bad} - {target_artifact}
    ok = (bool(bad) == expect_red) and (bool(noticed) if expect_red else True) and not leak
    print(name, "expect", expect_red, "->", bool(bad), "|", len(noticed), "of", len(expected_hosts))

assert entry_calls >= len(cases), "a case that never reached the real entry certifies nothing"
assert digest(TARGET) == md5_before, "the battery touched the real tree"
```

Four details that are not decoration:

1. `expected_hosts` is computed from the registry **before** the mutation, from the same fields the
   checker evaluates. `0 host lines` on a RED case is a battery bug, not a finding.
2. The GREEN cases are the ones that keep the battery honest: a declared hole must report
   `0 receipts read it`, so a later reader can see the hole is where it was documented rather than
   somewhere nobody looked.
3. Print the mutation's own description (which file, which field, old → new). A case whose mutation
   is described only by its name cannot be re-derived by a reviewer.
4. The unmutated positive control runs **alone, first**. Its red is a statement about the harness; batched
   with the rest, an all-red run reads as twelve findings against the checker.

## Procedure

1. Drive the positive control by itself — no mutation, production entry, scratch paths, stubbed
   boundaries. If it is red, stop and fix the battery; nothing after it means anything yet.
2. Before the first case: copy the target to a scratch root; record digests of everything the cases may
   touch; patch only I/O boundaries and redirect state/receipt/log paths to scratch files deleted per
   case.
3. Give the fake platform a write verb that mutates the table its read verb serves, carrying the
   payload's own identifiers forward; if time is faked, fake sleep must advance that same clock, with a
   bounded guard on any wait loop.
4. Compute each case's expected host set from the pre-mutation artifacts.
5. Run cases against the real entry point — never a harness-local transcription of its steps — with a
   full reset between them; capture every field the case reports before restoring anything.
6. Classify: RED-and-noticed (good), RED-but-unnoticed (the mutation hit a place nobody certifies —
   that IS the finding), GREEN-when-RED-expected (the checker is blind), RED-when-GREEN-expected
   (either coverage improved, so update with a note, or the mutation was not confined to the declared
   hole), ALL-RED-INCLUDING-CONTROL (the battery is broken; interpret nothing in this run).
7. After the last case: re-digest and assert unchanged; assert the production entry was invoked at least
   once per case; only then print the summary line.
8. Keep the battery in the same repository as the thing it drives, and re-run it after any change to
   the checker's criteria.

## Not for

- The rule that one guard test needs two directional mutations: `guard-test-two-direction-mutation`.
- Running a third-party mutation-testing campaign against source code under a test runner:
  `mewt` / `Stryker` / `mutmut` mutate code, not evidence files, and their survivors mean something
  else.
- Deciding whether a *finding count* moved for a legitimate reason: `verify-criterion-change-before-trusting-it`.
