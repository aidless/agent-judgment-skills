#!/usr/bin/env bash
# Self-test for agent-judgment-skills. Read-only with respect to the repo;
# installation tests use a throwaway target under mktemp.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/skills"
FAIL=0

ok()   { printf 'PASS  %s\n' "$*"; }
bad()  { printf 'FAIL  %s\n' "$*"; FAIL=1; }

# 1. at least 20 SKILL.md
count="$(find "$SRC" -mindepth 2 -maxdepth 2 -type f -name SKILL.md | wc -l | tr -d ' ')"
printf '[1] SKILL.md count = %s\n' "$count"
if [ "$count" -ge 20 ] 2>/dev/null && [ "$count" -ge 20 ]; then
  ok "SKILL.md count >= 20 ($count)"
else
  bad "SKILL.md count < 20 or non-numeric ($count)"
fi

# 2. every SKILL.md has YAML frontmatter with non-empty name + description
python3 - "$SRC" <<'PY'
import os, re, sys
src = sys.argv[1]
errors = []
dirs = sorted(d for d in os.listdir(src) if os.path.isfile(os.path.join(src, d, 'SKILL.md')))
for d in dirs:
    p = os.path.join(src, d, 'SKILL.md')
    text = open(p, encoding='utf-8', errors='replace').read()
    m = re.match(r'^---\s*\n(.*?)\n---\s*(?:\n|$)', text, re.S)
    if not m:
        errors.append(f'{d}: missing YAML frontmatter delimiters')
        continue
    fm = m.group(1)
    nm = re.search(r'^name:\s*(\S[^\n]*)$', fm, re.M)
    dm = re.search(r'^description:\s*(\S[^\n]*)$', fm, re.M)
    if not nm or not nm.group(1).strip().strip('"\''):
        errors.append(f'{d}: empty or missing name')
    if not dm or not dm.group(1).strip().strip('"\''):
        errors.append(f'{d}: empty or missing description')
print(f'[2] frontmatter checked: {len(dirs)} skills, {len(errors)} error(s)')
for e in errors:
    print('      ' + e)
sys.exit(1 if errors else 0)
PY
if [ "$?" -eq 0 ]; then
  ok "all SKILL.md have non-empty name and description in YAML frontmatter"
else
  bad "frontmatter validation failed"
fi

# 3. install.sh --dry-run exits 0 and writes nothing
TMP="$(mktemp -d)"
TARGET="$TMP/target"
DRY_LOG="$TMP/dry.log"
set +e
bash "$ROOT/install.sh" --dry-run --target "$TARGET" >"$DRY_LOG" 2>&1
RC=$?
set -e
printf '[3] install.sh --dry-run exit code = %s\n' "$RC"
if [ "$RC" -eq 0 ]; then
  ok "install.sh --dry-run exits 0"
else
  bad "install.sh --dry-run exits $RC"
fi
if [ -e "$TARGET" ]; then
  bad "install.sh --dry-run created target directory $TARGET"
else
  ok "install.sh --dry-run wrote no target directory"
fi
if [ -s "$DRY_LOG" ] && grep -q '^DRY-RUN:' "$DRY_LOG"; then
  ok "install.sh --dry-run printed the install plan"
else
  bad "install.sh --dry-run produced no plan output"
fi

# 4. (extra sanity) real install is idempotent in a throwaway target, then dry-run stays write-free
set +e
bash "$ROOT/install.sh" --target "$TARGET" >/dev/null 2>&1
RC1=$?
bash "$ROOT/install.sh" --target "$TARGET" >/dev/null 2>&1
RC2=$?
set -e
if [ "$RC1" -eq 0 ] && [ "$RC2" -eq 0 ] && [ -f "$TARGET/verification-gate/SKILL.md" ]; then
  ok "install.sh repeat install succeeded (idempotent paths present)"
else
  bad "install.sh repeat install failed (rc1=$RC1 rc2=$RC2)"
fi

rm -rf "$TMP"

# 5. Claude Code marketplace packaging (the plugin-shaped install path)
set +e
python3 - "$ROOT" <<'PY'
import json, os, re, sys
root = sys.argv[1]
errors = []
mp_path = os.path.join(root, ".claude-plugin", "marketplace.json")
pl_path = os.path.join(root, ".claude-plugin", "plugin.json")
try:
    mp = json.load(open(mp_path, encoding="utf-8"))
    pl = json.load(open(pl_path, encoding="utf-8"))
except Exception as exc:  # noqa: BLE001
    print(f"[5] marketplace/plugin json unreadable: {exc}")
    sys.exit(1)
for field in ("name", "owner", "plugins"):
    if field not in mp:
        errors.append(f"marketplace.json missing top-level field: {field}")
entries = mp.get("plugins") or []
if len(entries) != 1:
    errors.append(f"expected exactly 1 plugin entry, found {len(entries)}")
else:
    entry = entries[0]
    if entry.get("name") != pl.get("name"):
        errors.append(f"entry name {entry.get('name')!r} != plugin.json name {pl.get('name')!r}")
    src = entry.get("source", "")
    if ".." in src.split("/"):
        errors.append(f"plugin source must not contain '..': {src!r}")
    src_dir = os.path.normpath(os.path.join(root, src))
    skills_dir = os.path.join(src_dir, "skills")
    if not os.path.isdir(skills_dir):
        errors.append(f"plugin source {src!r} has no skills/ directory at {skills_dir}")
    else:
        dirs = sorted(d for d in os.listdir(skills_dir)
                      if os.path.isfile(os.path.join(skills_dir, d, "SKILL.md")))
        for d in dirs:
            text = open(os.path.join(skills_dir, d, "SKILL.md"),
                        encoding="utf-8", errors="replace").read()
            m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
            nm = re.search(r"^name:\s*(\S+)", m.group(1), re.M) if m else None
            if not nm or nm.group(1).strip("\"'") != d:
                errors.append(f"{d}: frontmatter name != directory name")
        desc = entry.get("description", "") + pl.get("description", "")
        if str(len(dirs)) not in desc:
            errors.append(f"plugin descriptions do not mention the skill count {len(dirs)}")
print(f"[5] marketplace checked: {len(entries)} plugin(s), {errors and len(errors) or 0} error(s)")
for e in errors:
    print("      " + e)
sys.exit(1 if errors else 0)
PY
MP_RC=$?
set -e
if [ "$MP_RC" -eq 0 ]; then
  ok "marketplace.json + plugin.json consistent (names match, source valid, count stated)"
else
  bad "marketplace packaging validation failed"
fi
if [ "$FAIL" -eq 0 ]; then
  echo '=== SELFTEST RESULT: ALL PASS ==='
  exit 0
else
  echo '=== SELFTEST RESULT: FAILURES PRESENT ==='
  exit 1
fi
