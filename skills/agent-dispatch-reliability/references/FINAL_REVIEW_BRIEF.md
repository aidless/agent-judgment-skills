# Review brief — <artifact> (rev <n>), run <run_id>, phase <phase>

This brief was written before dispatch. Read it fully before opening the artifact.

You are reviewing, not revising. You did not write the artifact. You are not
given the author's reasoning, notes, or self-assessment — only paths.

## What you are checking

A revised `<artifact>`, in response to findings from `<previous verdict path>`.
Confirm the fixes hold and catch anything still wrong. A reworded claim is not
a fix; a withdrawal is a legitimate fix.

## Files you may read (and ONLY these)

- `<artifact>`
- `<primary input, e.g. source/main.tex>`
- `<refs.bib>` — <one-line reason>
- <further files, one per line, each with a reason>

Cite everything as a path **relative to the run root** `<run_root>`, e.g.
`source/main.tex:22` — not `main.tex:22`. A citation that does not resolve from
the run root makes your verdict unusable, and an unmaintained path will get a
substantively correct review rejected.

If the artifact cites a file **not** in the list above: that is a scope
observation, not a defect of the artifact. Note it once and move on. Report
`NOT_ASSESSED` only if the claim is load-bearing and you were expected to
verify it. Never infer a missing file from a name you were not given — the
author's filenames may differ from your expectation, and a file you were not
pointed at may exist under another name.

## Pre-dispatch verified facts (established before dispatch, with sources)

Some verdict gates decide "self-review" by scanning the verdict's opening for the
word `orchestrator`. Do not use that word — for the author or for anything else —
anywhere in your verdict; call these `pre-dispatch verified facts`.

Checked at <UTC timestamp>. Do not re-verify these. DO check that the artifact
uses them consistently and does not overstate them:

| fact | how it was established |
|---|---|
| <fact> | `<command>` at <path>, <UTC timestamp> |
| <fact> | `<command>`, <UTC timestamp> |

If the artifact contradicts one of these, that is a defect — and the
pre-dispatch check is wrong, which must surface.

## Checks to perform

1. <each fix, phrased so it can be confirmed by opening a cited line>
2. <spot-check, asked as a specific count, so "looked at everything" cannot be
   the claim>
3. Anything a hostile reader at the target venue would reject out of hand.
4. No invented facts: no artifact locations, venue rules, results, or external
   spec claims without a source in the files listed above.

## Work in this order (not optional)

1. **First**, before analysing anything, open the reserved output file and write
   a skeleton: the banner line below with `verdict=NOT_ASSESSED`, plus
   `## Findings`. This guarantees a deliverable exists even if the turn is cut
   short.
2. Then run the checks and **overwrite** the file with the real verdict.
3. If you run out of room, an honest `NOT_ASSESSED` listing what you did check
   beats a missing file: a missing file is read as "this review never happened"
   and the phase stays open forever.

## Verdict

Write to the reserved slot path given below — do not invent a path, do not write
anywhere else. Reply with the same lines.

`<slot path printed by the pre-dispatch slot reservation>`

First line, exactly one of these three — and no other value (`FAIL` is not
legal):

```
REVIEW_TIER=isolated-subagent cross_family_channel=absent verdict=PASS
REVIEW_TIER=isolated-subagent cross_family_channel=absent verdict=BLOCKED
REVIEW_TIER=isolated-subagent cross_family_channel=absent verdict=NOT_ASSESSED
```

Then:

- `## Findings` — **every bullet is a defect**, each leading with its
  run-root-relative `path:line`. What you checked and found sound goes on one
  `Checked:` line instead; a "this line is fine" bullet is scored as a false
  positive.
- `## Decision` — one line.
- `Reviewer=<handle>` — copy the handle verbatim, once. It is what binds this
  verdict to the slot it was reserved for.
- If you are a model outside this harness, add `Scope=<what you were allowed to
  see>` and set `cross_family_channel=present`. Do not claim a model family you
  cannot evidence; `UNKNOWN` is an acceptable answer here.
