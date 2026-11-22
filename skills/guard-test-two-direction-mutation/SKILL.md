---
version: 0.0.0-local
name: guard-test-two-direction-mutation
description: Give every newly added guard test two directional mutations before calling it done — break the mechanism you just added, and break the production criterion. The counter-fixture must be pinned inside the band only the real criterion can separate (threshold 168 takes 100 and 200, not 0.2), otherwise the second mutation stays green and the proof is decorative. Use when writing or reviewing a guard test, gate, checker, selftest, prove-red harness, or audit item, and especially when about to say a new check can go red or has discriminating power. Not for ordinary feature TDD, where red-then-green is the normal cycle, and not for changing an already-shipped criterion. Trigger phrases include 守卫测试、加闸、能变红、判别力、证明这条检查会红、prove-red、反证夹具、注入反例.
---

# Guard Test — Two Directional Mutations

## Overview

A new guard test is not finished when it passes. It is finished when you have watched it **fail
twice, for two different reasons**. One direction proves the check sees the mechanism you built; the
other proves the check has its own teeth independent of that mechanism.

Running only the first direction is the common way a decorative proof ships.

## Why two, and not one

| Direction | Mutation | What a pass of the *opposite* mutation would mean |
|---|---|---|
| A — your mechanism | Remove/short-circuit the isolation, scoping, dedup, or normalization you just added | The check never exercised your mechanism; it was answered by something else |
| B — production criterion | Change the production threshold, sign, caliber, or comparison operator | The check has no independent discriminating power — it is a constant, not a verdict |

A green mutation is the finding. A red mutation is only the receipt.

## Procedure

### 1. Enumerate both mutations before writing the test

Write them as concrete edits, not intentions, and record them where the test lives.

- Direction A is always available for a mechanism you added. If you cannot name the edit, you have not
  built a separable mechanism.
- Direction B requires a tunable in production code. If there is genuinely none, note that now and use
  the escape hatch in step 6.

### 2. Run A. It must go red

The most common reason A fails to go red is an **assertion scoped too wide**. A page-wide, corpus-wide,
or result-set-wide assertion can be satisfied by a neighbouring unit that happens to emit the same
string, number, or shape. Scope the assertion to the unit under test, then A goes red.

### 3. Run B. It must go red

If B stays green, the check has no independent power. Do not accept step 2 alone as sufficient — that is
exactly the shortcut this skill exists to close.

### 4. Pin the counter-fixture to the band only the real criterion can separate

A fixture value is a real test of criterion B only if the value sits in the region where the **correct**
threshold and a plausible **broken** threshold disagree.

For a "fresh versus stale" threshold T, the fresh-side fixture must satisfy:

```
broken_threshold  <  fresh_fixture  <  T
```

Worked instance, measured: `T = 168`, mutation B lowers the threshold to `0.4`.

- `fresh = 0.2` — fails. `0.2 < 0.4`, so the broken threshold still classifies the fixture as fresh and
  the suite stays green. The fixture sits below *every* lowered threshold, so it is structurally blind to B.
- `fresh = 100` — passes. `0.4 < 100 < 168`, so lowering the threshold to 0.4 flips the verdict and the
  test goes red.

The arithmetic generalizes, the numbers do not. When the criterion is not a numeric threshold, the
equivalent requirement is the same: the fixture must land where only the real rule separates it from the
plausible break.

### 5. Restore production, re-run green, then run the full suite

Report actual tallies — cases green, suite total with skips, any audit count — not "verified".

### 6. Escape hatch, stated not skipped

If one direction is constructively invisible — for example production exposes no threshold, sign, or
caliber to perturb — record that fact and its reason in the test file. Never let a direction disappear
without a line saying why it could not be constructed.

## Reference case

A page rendered a staleness badge from two different cards, each with its own threshold, both emitting
the identical sentence.

- Card under test: threshold 168, real reading 17.2 h, correctly rendered as fresh.
- Neighbouring card: threshold 72, real on-disk artifact 78 h old, correctly rendered as stale.

The test asserted page-wide for the absence of the sentence, so the neighbouring card's legitimately
rendered badge satisfied it in both directions. Fixing this needed **two** things at once:

1. **Scoping** the assertion to its own card — direction A. Removing the scope: `Ran 8 tests,
   FAILED (failures=2)`.
2. **Re-pinning the fixture** from `0.2` to `100` — direction B. With `0.2`, the mutation
   `168 -> 0.4` left the suite fully green. With `100`, the same mutation went red. A further check
   confirmed the fixture is not merely tuned to one break: raising the threshold to 200 keeps `100` red,
   while `0.2` would still sit below and stay blind.

After restoring production: 8/8 green, full suite 1235 tests OK (skipped=2), audit 38 items / 0 red.

The lesson worth carrying: **A and B fail for unrelated reasons, and only B is the one that a
convenient-looking fixture value silently defeats.**

## Related

- Changing an already-shipped criterion (widen or narrow a regex, restate a rule, move a threshold) is
  `verify-criterion-change-before-trusting-it`, not this skill.
- Narrowing an over-wide assertion down to the unit under test — which external reads have to be
  isolated along the way, and how to guard the scoping helper itself — is
  `page-assertion-card-scoping`. This skill owns the two mutations only once the scope is correct.
- Ordinary feature development is plain TDD; red-then-green is expected there and needs no mutation pair.
