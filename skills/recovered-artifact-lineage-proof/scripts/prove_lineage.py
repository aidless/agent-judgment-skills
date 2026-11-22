#!/usr/bin/env python3
"""Deterministic readings for the lineage ladder in SKILL.md.

Verdicts are the highest tier the evidence actually reaches. A tier that
cannot be measured is NOT_MEASURABLE, never silently passed.

rc  0 PROVEN | 1 NOT_PROVEN | 2 usage/IO | 3 CIRCULAR | 4 INCONCLUSIVE
"""
import ast
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LINEAGE = re.compile(r'已合并入|merged into', re.I)
STDLIBISH = re.compile(r'^[a-z_][a-z0-9_]*$')


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def imports_module(path, module):
    """Does this file contain a top-level `from <module> import ...`?"""
    try:
        tree = ast.parse(Path(path).read_text(errors='replace'))
    except (SyntaxError, OSError):
        return False
    for n in tree.body:
        if isinstance(n, ast.ImportFrom) and n.module == module and n.level == 0:
            return True
    return False


def declared_fields(path, cls):
    """Class-level annotated assignments of `cls` (dataclass fields included)."""
    tree = ast.parse(Path(path).read_text(errors='replace'))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            out = []
            for st in node.body:
                if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                    out.append(st.target.id)
            return out
    return None


def consumed_attrs(path, cls):
    """Attribute names read off anything traceable to `cls`.

    Traces arg/variable annotations, then one pass of aliases (`self.cfg = cfg`).
    This is a LOWER BOUND -- a read through a chain deeper than that is not
    counted, so a non-empty MISSING refutes while an empty one does not prove.
    Returns None (NOT_MEASURABLE) when nothing at all is traceable, because an
    empty set would otherwise pass any candidate.
    """
    tree = ast.parse(Path(path).read_text(errors='replace'))
    owners = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation is not None:
            if ast.unparse(node.annotation) == cls:
                owners.add(node.arg)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if ast.unparse(node.annotation) == cls:
                owners.add(node.target.id)
    if not owners:
        return None
    # one alias pass: `self.cfg = cfg` makes `self.cfg.x` a read of cfg.x
    for _ in range(2):
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and ast.unparse(node.value) in owners:
                for tgt in node.targets:
                    owners.add(ast.unparse(tgt))
    hits = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and ast.unparse(node.value) in owners:
            hits.add(node.attr)
    return hits


def imported_names(path, module):
    """Names pulled out of `module` by a top-level import in this file."""
    out = []
    tree = ast.parse(Path(path).read_text(errors='replace'))
    for n in tree.body:
        if isinstance(n, ast.ImportFrom) and n.module == module and n.level == 0:
            out += [a.name for a in n.names]
    return out


def only_stdlib_imports(path):
    tree = ast.parse(Path(path).read_text(errors='replace'))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split('.')[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            mods.add(n.module.split('.')[0])
    std = set(sys.stdlib_module_names)
    return sorted(m for m in mods if m not in std and STDLIBISH.match(m))


def record_flags(rec):
    """Bidirectional-pair and applied:false readings on a recovery record."""
    import json
    data = json.loads(Path(rec).read_text())
    rows = data.get('recovered', data if isinstance(data, list) else [])
    warns = []
    if isinstance(data, dict) and data.get('applied') is False:
        warns.append('record applied=false -- it is a plan, nothing landed')
    seen = {}
    for r in rows:
        key = tuple(sorted([r.get('run'), r.get('source_run')])) + (r.get('name'),)
        seen[key] = seen.get(key, 0) + 1
    bi = [k for k, c in seen.items() if c > 1]
    if bi:
        warns.append(f'{len(bi)} bidirectional pairs -- A<-B and B<-A is an '
                     f'arbitrary attribution, not lineage (e.g. {bi[0]})')
    return warns


def import_probe(candidate, module):
    """Real `import <module>` with bytecode disabled so the tree stays clean."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    pre = (candidate.parent / '__pycache__')
    had = pre.is_dir()
    p = subprocess.run([sys.executable, '-c', f'import {module}'],
                       cwd=str(candidate.parent), env=env, capture_output=True,
                       text=True)
    if not had and pre.is_dir():
        import shutil
        shutil.rmtree(pre, ignore_errors=True)
    return p.returncode, (p.stderr or '').strip().splitlines()[-1:]


def prove(anchor, candidate, module, copy=None, record=None, run_probe=True):
    R = []
    tier = 'NAME_ONLY'
    verdict = 'NOT_PROVEN'
    cls = None

    if candidate.name != module + '.py':
        R.append(f'X 0 basename {candidate.name} is not {module}.py -- not a candidate')
        return verdict, tier, R

    R.append(f'0 NAME_ONLY  candidate basename matches -- refutes nothing, proves nothing')

    # 2 lineage self-description (informational: establishes topic, not which copy)
    for rd in list(anchor.parent.glob('README*')) + list(candidate.parent.glob('README*')):
        for i, line in enumerate(rd.read_text(errors='replace').splitlines(), 1):
            if LINEAGE.search(line):
                R.append(f'2 LINEAGE    {rd.name}:{i} "{line.strip()[:70]}" '
                         '-- topic only, not which copy')
                break

    # 1 containment: candidate sits where the anchor resolves the module from
    same_dir = candidate.parent == anchor.parent
    imports = imports_module(anchor, module)
    if not imports:
        R.append(f'X 1 CONTAIN  {anchor.name} has no top-level `from {module} import` '
                 '-- this file is not the consumer')
        return verdict, tier, R
    if same_dir:
        tier = 'CONTAINMENT'
        verdict = 'PROVEN'
        R.append(f'1 CONTAINMENT {candidate.name} sits in the anchor\'s own directory '
                 f'{anchor.parent} -- the shape Python resolves `from {module}` to')
    else:
        R.append(f'X 1 CONTAIN  candidate is in {candidate.parent}, not beside the '
                 f'anchor {anchor.parent} -- name match only')
        return verdict, tier, R

    # 1b circularity: the anchor must predate the delivered copy, and be that copy
    circular = False
    if copy is not None:
        if md5(copy) != md5(anchor):
            verdict, tier, circular = 'CIRCULAR', 'NAME_ONLY', True
            R.append(f'! 1b CIRCULAR delivered copy md5 {md5(copy)[:12]} != anchor '
                     f'{md5(anchor)[:12]} -- the sibling premise is about another file')
        elif copy.stat().st_mtime <= anchor.stat().st_mtime:
            verdict, tier, circular = 'CIRCULAR', 'NAME_ONLY', True
            R.append('! 1b CIRCULAR copy mtime is not later than the upstream anchor '
                     '-- byte-identity only proves one batch of bytes, not lineage')
        else:
            R.append(f'1b ANCHOR-AGE upstream {anchor.stat().st_mtime_ns // 10**9} '
                     f'predates delivered copy {copy.stat().st_mtime_ns // 10**9} '
                     '-- anchor is independent of the recovery act')
    else:
        R.append('! 1b NOT_MEASURABLE no --copy given -- cannot rule out circular bytes')

    if record:
        for w in record_flags(record):
            R.append(f'! RECORD     {w}')

    # 3 interface closure
    names = imported_names(anchor, module)
    cls = names[0] if names else None
    declared = declared_fields(candidate, cls) if cls else None
    consumed = consumed_attrs(anchor, cls) if cls else None
    if cls and declared is not None and consumed:
        missing = sorted(consumed - set(declared))
        extra = sorted(set(declared) - consumed)
        if missing:
            R.append(f'X 3 CLOSURE  {cls} declares {len(declared)}, consumer reads '
                     f'{len(consumed)}, MISSING {missing} -- not the module it imports')
            if verdict == 'PROVEN':
                verdict, tier = 'NOT_PROVEN', 'CONTAINMENT(refuted by closure)'
            return verdict, tier, R
        tier = 'INTERFACE'
        R.append(f'3 CLOSURE    {cls} declares {len(declared)} fields, superset of the '
                 f'{len(consumed)} read ({sorted(consumed)}) -- reads counted are a '
                 'LOWER BOUND, empty MISSING does not prove closure'
                 + (f'; declared but unread: {extra}' if extra else ''))
    elif consumed is None:
        R.append(f'! 3 NOT_MEASURABLE nothing in {anchor.name} is annotated as {cls} '
                 '-- attribute closure cannot be read, do not count it as passed')
    else:
        R.append(f'! 3 NOT_MEASURABLE {cls} has no class-level annotated fields '
                 '-- not a dataclass-shaped declaration')

    # 4 import probe
    if run_probe:
        third = only_stdlib_imports(candidate)
        if third:
            R.append(f'! 4 NOT_MEASURABLE_ENV candidate imports {third}; cannot probe '
                     'without installing them (installing is a separate GO)')
        else:
            rc, err = import_probe(candidate, module)
            if rc == 0:
                tier = 'IMPORT'
                R.append(f'4 IMPORT     `import {module}` OK from {candidate.parent}')
            else:
                R.append(f'X 4 IMPORT     failed -- {err}')
                if verdict == 'PROVEN':
                    verdict = 'NOT_PROVEN'

    if circular:
        verdict, tier = 'CIRCULAR', 'NAME_ONLY(circular bytes)'
        R.append('= TIER HELD   later levels read consistent, but they cannot promote a '
                 'verdict whose premise is circular')
    return verdict, tier, R


def fixture(w, fields, reads, extra_fields=()):
    """Write a fake package: anchor.py (imports `config`) and config.py."""
    cfg = ['from dataclasses import dataclass', '', '@dataclass', 'class ModelConfig:']
    cfg += [f'    {f}: int = 0' for f in fields] or ['    pass']
    (w / 'config.py').write_text('\n'.join(cfg) + '\n')
    body = '\n'.join(f'    x = cfg.{r}' for r in reads)
    (w / 'anchor.py').write_text(
        'from config import ModelConfig\n\n\ndef run(cfg: ModelConfig):\n' + body + '\n    return x\n')
    for f in extra_fields:
        (w / 'config.py').write_text(
            (w / 'config.py').read_text() + f'\n    {f}: int = 1\n')


def selftest():
    import json
    import shutil
    import time
    fails = []

    def chk(name, cond, detail):
        print(('PASS  ' if cond else 'FAIL  ') + name + '  ' + detail)
        if not cond:
            fails.append(name)

    w = Path(tempfile.mkdtemp(prefix='lin'))
    try:
        good = w / 'good'
        good.mkdir()
        fixture(good, ['name', 'n_estimators'], ['name', 'n_estimators'])
        # --copy must be a later-written identical file, so mimic a real recovery
        time.sleep(0.02)
        cp = w / 'cp'
        cp.mkdir()
        shutil.copy2(good / 'anchor.py', cp / 'anchor.py')
        os.utime(cp / 'anchor.py', (time.time() + 5, time.time() + 5))
        os.utime(good / 'anchor.py', (time.time() - 5000, time.time() - 5000))
        v, t, _ = prove(good / 'anchor.py', good / 'config.py', 'config',
                        copy=cp / 'anchor.py')
        chk('clean fixture reaches IMPORT and PROVEN',
            v == 'PROVEN' and t == 'IMPORT', f'{v}/{t}')

        # inject: a consumed field removed from the candidate -> must name MISSING
        bad = w / 'bad'
        bad.mkdir()
        fixture(bad, ['name'], ['name', 'n_estimators'])
        v, t, r = prove(bad / 'anchor.py', bad / 'config.py', 'config')
        chk('removed field -> closure names MISSING and refutes PROVEN',
            v == 'NOT_PROVEN' and any('MISSING' in x and 'n_estimators' in x for x in r),
            f'{v}/{t}')

        # opposite direction: candidate declares extra nobody reads -> still passes
        over = w / 'over'
        over.mkdir()
        fixture(over, ['name', 'n_estimators'], ['name'], extra_fields=['unused_a', 'unused_b'])
        v, t, r = prove(over / 'anchor.py', over / 'config.py', 'config')
        chk('extra declared fields still PASS closure (not over-tightened)',
            not any(x.startswith('X 3') for x in r) and t in ('INTERFACE', 'IMPORT')
            and any('declared but unread' in x for x in r), f'{v}/{t}')

        # same-name file in another directory -> name match only
        else_dir = w / 'elsewhere'
        else_dir.mkdir()
        shutil.copy2(good / 'config.py', else_dir / 'config.py')
        v, t, r = prove(good / 'anchor.py', else_dir / 'config.py', 'config')
        chk('same-name candidate elsewhere -> NOT_PROVEN',
            v == 'NOT_PROVEN' and t == 'NAME_ONLY', f'{v}/{t}')

        # circular: anchor no older than the delivered copy
        same = time.time() + 10
        os.utime(good / 'anchor.py', (same, same))
        os.utime(cp / 'anchor.py', (same, same))
        v, t, r = prove(good / 'anchor.py', good / 'config.py', 'config', copy=cp / 'anchor.py')
        chk('anchor not older than copy -> CIRCULAR', v == 'CIRCULAR', f'{v}/{t}')

        # the real circular shape: two runs both claiming to recover from each other
        rec = w / 'sibling_recovery.json'
        rec.write_text(json.dumps({'applied': False, 'recovered': [
            {'run': 'A', 'source_run': 'B', 'name': 'x.py'},
            {'run': 'B', 'source_run': 'A', 'name': 'x.py'}]}))
        warns = record_flags(rec)
        chk('recovery record flags applied=false and the bidirectional pair',
            len(warns) == 2, str(warns)[:80])

        # a read through `self.cfg = cfg` is still a read -- annotation-only would miss it
        ali = w / 'alias'
        ali.mkdir()
        fixture(ali, ['name', 'n_estimators'], ['name'])
        (ali / 'anchor.py').write_text(
            (ali / 'anchor.py').read_text() +
            'class Holder:\n'
            '    def __init__(self, cfg: ModelConfig):\n'
            '        self.cfg = cfg\n'
            '        z = self.cfg.n_estimators\n')
        got = consumed_attrs(ali / 'anchor.py', 'ModelConfig')
        chk('alias chain self.cfg.x counted as a read',
            got == {'name', 'n_estimators'}, str(sorted(got)))
    finally:
        shutil.rmtree(w, ignore_errors=True)
    print(f'\n{len(fails)} failed of 7')
    return 1 if fails else 0


def main(argv):
    if '--selftest' in argv:
        return selftest()
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--anchor', type=Path, required=True,
                    help='the consumer script, as found upstream')
    ap.add_argument('--candidate', type=Path, required=True)
    ap.add_argument('--module', required=True)
    ap.add_argument('--copy', type=Path, help='delivered copy of the anchor')
    ap.add_argument('--record', type=Path, help='recovery record json to cross-check')
    ap.add_argument('--no-run', action='store_true', help='skip the import probe')
    a = ap.parse_args(argv[1:])
    for p in (a.anchor, a.candidate):
        if not p.is_file():
            print(f'ERR  {p} is not a file')
            return 2
    v, t, r = prove(a.anchor, a.candidate, a.module, a.copy, a.record, not a.no_run)
    for line in r:
        print(line)
    print(f'\nmd5 anchor={md5(a.anchor)[:12]} candidate={md5(a.candidate)[:12]}')
    print(f'VERDICT {v}  TIER {t}')
    return {'PROVEN': 0, 'NOT_PROVEN': 1, 'CIRCULAR': 3, 'INCONCLUSIVE': 4}[v]


if __name__ == '__main__':
    sys.exit(main(sys.argv))
