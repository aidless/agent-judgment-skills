---
version: 0.0.0-local
name: frozen-baseline-integrity-audit
description: Any verdict of the form "X changed / X was fixed / the rewrite achieved Y" is a difference against a baseline copy; if that copy can be edited in place, the difference can be made to say anything — including "the fix is in both copies". Use before trusting a diff against an ingest copy, snapshot, vendor mirror or archived original; before writing a restore or a re-baseline; when a manifest hash disagrees with the bytes on disk; when a test asserts that two copies hold the same repair; when a tool falls back to the frozen copy because the working tree is absent. Classifies each drift as RESTORE / MIGRATE_FIRST / NOT_RESTORABLE, with the non-negotiable order archive → migrate-out-and-verify → restore → re-verify. Not for recovering a ledger after truncation (safe-append-and-recover-shared-ledger), not for deciding which of several candidates is an original (recovered-artifact-lineage-proof), and not for a gate that flipped while its input file's mtime predates the flip (gate-input-provenance-and-third-state). Trigger phrases include source/ 是不是原样、冻结副本、verbatim copy、manifest 对不上、两份清单、基线漂移、ingest 副本、snapshot 校验、镜像目录、还原基线、drift。
---

# Frozen baseline integrity

## Overview

A working tree is usually a copy of something: an ingested draft, a data snapshot, a vendor mirror.
Verdicts are then differences — “the rewrite is 8 pages longer”, “the fix landed”, “only the queue
column moved”. A baseline that can be edited in place makes every one of those verdicts unanchored,
and the edit is invisible from the verdict itself.

Measured instance (2026-09-28, a 60-run corpus): **102 of 3909 manifest entries in 45 runs** had
`source/` bytes that disagreed with the hash their own manifest declared — and for all 102 the
upstream original still matched the declared hash. Two independent sources agreeing with each other
and disagreeing with the copy on disk is what distinguishes an edited copy from a stale manifest.

## The two-source rule

| declared vs upstream | on-disk vs declared | verdict |
|---|---|---|
| agree | differs | the copy on disk was **edited in place** (not a stale manifest) |
| disagree | anything | **NOT_RESTORABLE** — two sources conflict; name both, restore nothing |
| agree | agrees | clean; the copy is verbatim as far as two sources can tell |
| absent | differs | NOT_ASSESSED for this entry — say so; never treat absence as agreement |

Corollary that catches real cases: **a test or check asserting that "both copies carry the repair" is
itself evidence the repair was applied to the baseline.** In the corpus, the single test that failed
after a restore was the one asserting exactly that; the fix was not to re-edit the baseline but to
measure the live tree.

## Classify before writing anything

| class | test | action |
|---|---|---|
| **RESTORE** | the edited bytes already have a home outside the frozen tree (a live working copy, or a file elsewhere that is byte-identical) | archive the drifted bytes, then restore from upstream, then re-verify against the declared hash |
| **MIGRATE_FIRST** | the edited bytes exist **only** inside the frozen tree (a draft that never got a working copy; a ledger with no twin) | copy out → verify the copy byte-identical → restore. Refusing this class is what keeps a repair from becoming data loss |
| **NOT_RESTORABLE** | upstream missing, or upstream hash ≠ declared hash | report; write nothing |

Never delete the drifted bytes: archive them under the run (e.g. `.aris/<name>_drift/<stamp>/`) with
their digest, so "what changed" stays answerable after the repair.

## Non-negotiable order

1. hash every candidate copy (declared, upstream, disk, and any same-named copy in staging/package
   dirs) — **before** comparing parsed content, because two copies can differ only in serialization
   and reporting that as tampering is a false alarm;
2. archive the drifted bytes;
3. MIGRATE_FIRST only: copy out and verify byte-identical;
4. restore from upstream (open the upstream read-only; never write to it);
5. re-verify against the declared hash and print the resulting per-run board.

## Consequences to carry, not hide

- **Measurement follows the live tree.** Tools that fall back to the frozen copy (because the working
  tree is absent) measure *pre-repair* text; after a restore those fallbacks change what they report.
  Say that out loud when it happens; a flip there is the truth surfacing, not a regression.
- **Re-run the gates the repair can reach** and report before/after per run. In the corpus, restoring
  the baselines left the four actively-driven runs unchanged (receipts and body lengths identical),
  and the one guaranteed output was zero.
- **Gate semantics that stay honest:** rc 1 while any RESTORE or NOT_RESTORABLE entry survives; rc 3
  when nothing can be measured (no manifest anywhere) — that is NOT_ASSESSED, never a pass; and
  MIGRATE_FIRST as an **advisory count**, because those bytes are the only copy of somebody's work.

## Not for

- Appending to / recovering a shared ledger after truncation: `safe-append-and-recover-shared-ledger`.
- Deciding which candidate file is the original the consumer imported: `recovered-artifact-lineage-proof`.
- A gate that flipped red/green while its input file's mtime predates the flip:
  `gate-input-provenance-and-third-state`.
- Which subject a ruler is actually measuring: `measurement-ruler-attribution`.
