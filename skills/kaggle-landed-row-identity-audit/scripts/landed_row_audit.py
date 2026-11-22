#!/usr/bin/env python3
"""落地行身份可接性审计（0 发，零网零盘，除 rows/live 与 precheck 的显式路径）。

一句话：把"发出去那一行**能不能被接回注册字节**"做成一台有第三态的量具，
它同时管发之前（值不值得花这张票）和发之后（这一行能不能被引用）。

三种错各来自一次真事故：
  A 只有价、榜上没有候选行，也被折成 B=PASS；
  B 对整份预注册抓正则，把提交 ref（纯数字、合法十六进制）当成摘要，四条线判成"可接"是假阳性；
  C 榜面回执按逗号裸切 —— description 里有引号内逗号，实测少一行、status 读成残片、分数读成 None。

纪律：每个判据都要有一条"必须判红"的注入；自检不许读盘、不许读网（见 --prove-red）。
"""
import argparse
import csv as _csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

MIN_HEX_DEFAULT = 12          # 低于此位数在多行多线之间会撞
ID_KEY_RE = re.compile(r"(md5|sha256|digest|identity|token)", re.I)
ASSERTED_KEY_RE = re.compile(r"self_asserted|asserted|declared", re.I)
STOP_TOKENS = {"json", "prereg", "preregistration", "none", "true", "false", "cand", "arm"}


# ───────────────────────── 身份素材：只认键名声明身份的字段 ─────────────────────────
def walk_keyed(obj, key=""):
    """深度遍历，产出 (所在键名, 叶子值)。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_keyed(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_keyed(v, key)
    else:
        yield key, obj


def arm_name_tokens(arm_values):
    names = set()
    for a in arm_values or []:
        for tok in re.findall(r"[A-Za-z][A-Za-z0-9_.\-]{2,}|\d{3,}", str(a or "")):
            if tok.lower() in STOP_TOKENS:
                continue
            names.add(tok.lower())
    return names


def identity_material(arm_values, digest_pairs, min_hex=MIN_HEX_DEFAULT, field_gate=True,
                      digit_guard=True, asserted_tier=True):
    """digest_pairs ＝ walk_keyed(预注册) 的 (键名, 值)。

       三条收紧：① 只取键名声明身份的字段（提交 ref／CRC 位／内核版本号都不是身份）；
       ② 纯数字一律不当摘要（Kaggle 的 ref/版本都是纯数字，也是合法十六进制）；
       ③ 短于 min_hex 丢弃（CASMI 那条 `script_md5 fba9626596` 只有 10 位，多行多线之间会撞）。
       第四档：命中摘要由 `self_asserted_*` 声明 ⇒ 只证明"载体这么写"，不证明"发出去的就是它"。
       后三个开关只为 `--prove-red` 的拆变异而存在，生产路径一律用默认值。"""
    names = arm_name_tokens(arm_values)
    strong, weak, prov = set(), set(), {}
    for key, val in digest_pairs or []:
        s = str(val or "").lower().strip()
        if not re.fullmatch(r"[0-9a-f]{%d,64}" % min_hex, s):
            continue
        if digit_guard and re.fullmatch(r"\d+", s):
            continue
        k = str(key or "").lower()
        if field_gate and not ID_KEY_RE.search(k):
            continue
        prov.setdefault(s[:16], set()).add(k)
        (weak if (asserted_tier and ASSERTED_KEY_RE.search(k)) else strong).add(s[:16])
    weak -= strong
    return {"name_tokens": sorted(names), "digest_tokens": sorted(strong | weak),
            "strong_digests": sorted(strong), "weak_digests": sorted(weak),
            "provenance": {k: sorted(v) for k, v in prov.items()}}


def identity_material_from_doc(doc, min_hex=MIN_HEX_DEFAULT, field_gate=True):
    arms = []
    txt = json.dumps(doc or {}, ensure_ascii=False)
    for m in re.finditer(r'"arm"\s*:\s*"([^"]{3,80})"', txt):
        arms.append(m.group(1))
    return identity_material(arms, list(walk_keyed(doc or {})), min_hex, field_gate)


# ───────────────────────── 回执读数：先过形状闸，再谈有没有 ─────────────────────────
def read_receipt(text, require_status_shape=True):
    """`kaggle competitions submissions -c <slug> --csv` 的原文 → (rows, state)。

       必须用 csv 解析器（description 里有引号内逗号）；表头没有 `ref` 或首行 status 不以
       `SubmissionStatus.` 开头 ⇒ 整表判读不到，这是**第三态**，不许读成"这线没有落地行"。"""
    lines = (text or "").strip().splitlines()
    if not lines or "ref" not in lines[0]:
        return None, "NO_HEADER"
    try:
        rows = list(_csv.DictReader(io.StringIO("\n".join(lines))))
    except Exception as e:
        return None, "CSV_PARSE_%s" % type(e).__name__
    if require_status_shape and rows and \
            not str(rows[0].get("status") or "").startswith("SubmissionStatus."):
        return None, "COLUMN_PROOF_FAILED_status_column_not_submission_status"
    for r in rows:
        sc = r.get("publicScore")
        try:
            r["score"] = float(sc)
        except (TypeError, ValueError):
            r["score"] = None
    return rows, "OK"


def naive_split_rows(text):
    """反面教材：按逗号裸切。只给 --prove-red 用，证明 csv 那道闸在承重。"""
    out = []
    for ln in (text or "").strip().splitlines()[1:]:
        f = ln.split(",")
        out.append({"ref": f[0] if f else None, "fileName": f[1] if len(f) > 1 else None,
                    "date": f[2] if len(f) > 2 else None, "description": f[3] if len(f) > 3 else None,
                    "status": f[4] if len(f) > 4 else None,
                    "score": (float(f[5]) if len(f) > 5 and re.fullmatch(r"\d*\.?\d+", f[5] or "") else None)})
    return out


def live_receipt(slug, timeout=240):
    """唯一一条联网路径，只有显式 --slug 才走；读不到一律落第三态，不猜。"""
    import subprocess
    try:
        p = subprocess.run([sys.executable, "-m", "kaggle", "competitions", "submissions",
                            "-c", slug, "--csv"], capture_output=True, text=True, timeout=timeout)
    except Exception as e:
        return None, "SUBPROCESS_%s" % type(e).__name__
    if p.returncode != 0:
        return None, "rc=%d" % p.returncode
    rows, st = read_receipt(p.stdout or "")
    return rows, st


# ───────────────────────── 落地行的四态判决（+ 两个非判决态） ─────────────────────────
def classify_row(row, ident):
    """返回 (state, evidence)。没有出处的 JOINABLE 不算判决——evidence 必带命中的那个素材。"""
    hay = " ".join(str(row.get(k) or "") for k in ("fileName", "description")).lower()
    s_hit = sorted([d for d in ident.get("strong_digests", []) if d in hay], key=len, reverse=True)
    w_hit = sorted([d for d in ident.get("weak_digests", []) if d in hay], key=len, reverse=True)
    n_hit = sorted([n for n in ident.get("name_tokens", []) if n and n in hay], key=len, reverse=True)
    if s_hit:
        return "JOINABLE_by_measured_digest", {"matched": s_hit[0], "kind": "digest_strong",
                                              "declared_by_keys": ident["provenance"].get(s_hit[0], [])}
    if w_hit:
        return "JOINABLE_by_self_asserted_digest_recompute_before_quoting", {
            "matched": w_hit[0], "kind": "digest_self_asserted",
            "declared_by_keys": ident["provenance"].get(w_hit[0], [])}
    if n_hit:
        return "JOINABLE_by_arm_name_only", {"matched": n_hit[0], "kind": "arm_name"}
    if not ident["digest_tokens"] and len(ident["name_tokens"]) < 2:
        return "NOT_CLASSIFIABLE_identity_material_too_thin", {}
    return "ROW_CARRIES_NO_REGISTERED_IDENTITY", {}


LANDED_STATES = ("RECEIPT_UNREADABLE_no_landed_anchor_claim", "NO_LANDED_ROWS_line_never_submitted",
                 "LANDED_ANCHOR_AVAILABLE_row_joinable_by_measured_digest",
                 "LANDED_ANCHOR_self_asserted_digest_recompute_before_quoting",
                 "LANDED_ANCHOR_weak_arm_name_only_do_not_quote_as_paired",
                 "NO_LANDED_ROW_CARRIES_ANY_REGISTERED_ARM")


def landed_anchor_verdict(ident, rows, read_state):
    """这一行的分数能不能当 B（比上一代好）的**落地锚**。先判尺，再判有没有行，最后判身份。"""
    if read_state != "OK" or rows is None:
        return "RECEIPT_UNREADABLE_no_landed_anchor_claim", []
    if not rows:
        return "NO_LANDED_ROWS_line_never_submitted", []
    hits = [classify_row(r, ident) for r in rows]
    ev = [{"ref": r.get("ref"), "fileName": r.get("fileName"), "score": r.get("score"),
           "state": s, "evidence": e} for (s, e), r in zip(hits, rows) if s.startswith("JOINABLE")]
    if any(s == "JOINABLE_by_measured_digest" for s, _ in hits):
        return "LANDED_ANCHOR_AVAILABLE_row_joinable_by_measured_digest", ev
    if any(s.startswith("JOINABLE_by_self_asserted") for s, _ in hits):
        return "LANDED_ANCHOR_self_asserted_digest_recompute_before_quoting", ev
    if any(s.startswith("JOINABLE_by_arm_name") for s, _ in hits):
        return "LANDED_ANCHOR_weak_arm_name_only_do_not_quote_as_paired", ev
    return "NO_LANDED_ROW_CARRIES_ANY_REGISTERED_ARM", []


def bar_for(scores, lower_better=None):
    """`best` 这个词只有方向已知才许用。方向缺省 ⇒ 只给两端极值，不冠"最好"。"""
    s = [x for x in (scores or []) if isinstance(x, (int, float))]
    if not s:
        return None
    if lower_better is None:
        return {"state": "DIRECTION_UNKNOWN_extremes_only", "min": min(s), "max": max(s)}
    return {"state": "best_by_declared_direction", "lower_is_better": lower_better,
            "best": min(s) if lower_better else max(s)}


# ───────────────────────── 发之前：这条命令的 -m 带没带够身份 ─────────────────────────
def parse_message(cmd):
    """三态返回；解析失败**不**等于"没有 -m"，那是我自己的尺坏。"""
    if not cmd:
        return None, "NO_COMMAND"
    m = re.search(r'-m\s+"([^"]*)"', cmd)
    if m:
        return m.group(1), "PARSED_double_quoted"
    m = re.search(r"-m\s+'([^']*)'", cmd)
    if m:
        return m.group(1), "PARSED_single_quoted"
    m = re.search(r"-m\s+(\S+)", cmd)
    if m:
        return m.group(1), "PARSED_bare_word_unquoted_check_by_hand"
    return None, "NO_-m_flag_in_command"


def identity_in_message(msg):
    if msg is None:
        return {"state": "MESSAGE_UNPARSED_do_not_claim_absent", "hex": [], "short_hex": [], "refs": []}
    allhex = re.findall(r"\b[0-9a-fA-F]{%d,64}\b" % MIN_HEX_DEFAULT, msg)
    strong = [h for h in allhex if not re.fullmatch(r"\d+", h)]
    short = [x for x in re.findall(r"\b[0-9a-fA-F]{6,%d}\b" % (MIN_HEX_DEFAULT - 1), msg)
             if not re.fullmatch(r"\d+", x)]        # 纯数字是提交 ref，不是"短摘要"
    digits = re.findall(r"\b\d{7,10}\b", msg)
    if strong:
        st = "MESSAGE_CARRIES_DIGEST_SHAPE"
    elif short:
        st = "MESSAGE_CARRIES_TOO_SHORT_hex_%d_do_not_trust" % max(len(x) for x in short)
    else:
        st = "MESSAGE_HAS_NO_IDENTITY_MATERIAL"
    return {"state": st, "hex": strong[:4], "short_hex": short[:4], "refs": digits[:4]}


def digest_of(path, algo="md5"):
    p = Path(path) if path else None
    if not p or not p.is_file():
        return None
    h = hashlib.new(algo)
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def digest_bytes(data, algo="md5"):
    """自检用的同一把尺——夹具喂字节，不喂路径，保证 `--selftest` 不碰盘也不碰网。"""
    return hashlib.new(algo, data).hexdigest()


def declared_digests(doc):
    """预注册里键名声明为身份的摘要（含 `sha256_16` 这种截断形状），带键名出处。"""
    out = {}
    for k, v in walk_keyed(doc or {}):
        if re.search(r"(md5|sha256|digest)", str(k or ""), re.I) and \
                re.fullmatch(r"[0-9a-fA-F]{6,64}", str(v or "").strip()):
            out.setdefault(str(v).lower(), []).append(str(k))
    return out


PREFIX_MIN = 8        # 任一侧是另一侧的前缀即算同一把摘要（真载体：预注册写 32 位全 md5，-m 只带 16 位前缀）


def digests_agree(a, b):
    a, b = str(a or "").lower(), str(b or "").lower()
    n = min(len(a), len(b))
    return n >= PREFIX_MIN and a[:n] == b[:n]


def joinability(cmd, prereg_doc, payload_path=None):
    msg, pstate = parse_message(cmd)
    dec = declared_digests(prereg_doc)
    ids = identity_in_message(msg)
    names = {n.lower() for n in re.findall(r'"arm"\s*:\s*"([^"]{3,80})"',
                                           json.dumps(prereg_doc or {}, ensure_ascii=False))}
    name_hit = sorted([n for n in names if n and n in (msg or "").lower()], key=len, reverse=True)
    recomputed = None
    if payload_path:
        md5, sh = digest_of(payload_path, "md5"), digest_of(payload_path, "sha256")
        recomputed = {"path_exists": md5 is not None, "md5": md5, "sha256_prefix": (sh or "")[:16]}
    on_disk = [x for x in ((recomputed or {}).get("md5"), (recomputed or {}).get("sha256_prefix")) if x]
    match = [h for h in ids["hex"]
             if any(digests_agree(h, k) for k in dec) or any(digests_agree(h, v) for v in on_disk)]
    if pstate.startswith("NO_"):
        return {"state": "CANNOT_JUDGE_" + pstate, "detail": ids}
    if ids["state"] == "MESSAGE_CARRIES_DIGEST_SHAPE" and match:
        prov = sorted({k for d, ks in dec.items() if digests_agree(match[0], d) for k in ks})
        return {"state": "WILL_LAND_joinable_by_digest_in_this_command",
                "detail": dict(ids, matched=match[:2], declared_by_keys=prov,
                               name_in_message=name_hit[:2], recomputed=recomputed)}
    if ids["state"] == "MESSAGE_CARRIES_DIGEST_SHAPE":
        return {"state": "WILL_LAND_digest_in_message_matches_nothing_declared_or_on_disk",
                "detail": dict(ids, recomputed=recomputed,
                               note="摘要形状在，但既不在预注册声明里也不是现算值 ⇒ 落地接不回")}
    if name_hit:
        return {"state": "WILL_LAND_weak_arm_name_only_do_not_quote_as_paired",
                "detail": dict(ids, name_in_message=name_hit[:2], recomputed=recomputed)}
    return {"state": "WILL_LAND_NOT_JOINABLE_ticket_buys_untraceable_row",
            "detail": dict(ids, recomputed=recomputed, n_declared_digests=len(dec))}


def rider_command(cmd, arm, payload_path=None, extra="", prereg_doc=None, idempotent=True,
                  payload_bytes=None):
    """把身份**补进** -m：原消息保留，追加臂名 ＋ **预注册已声明且与现算相符**的那个摘要。
       优先用声明过的那把尺（落地锚按声明摘要去接）；对不上写 MISMATCH，取不到字节写
       UNRECOMPUTABLE —— 绝不留空，也绝不硬造一个新数字冒充身份。"""
    msg, _ = parse_message(cmd)
    if idempotent:
        msg = re.sub(r"\s*\|\s*RIDER.*$", "", msg or "").strip()   # 先剥旧 RIDER，重跑必得同一条
    dec = declared_digests(prereg_doc) if prereg_doc else {}
    if payload_bytes is not None:
        md5, sh = digest_bytes(payload_bytes, "md5"), digest_bytes(payload_bytes, "sha256")
    else:
        md5, sh = digest_of(payload_path, "md5"), digest_of(payload_path, "sha256")
    pick, how = None, None
    for cand in ((md5, "md5"), ((sh or "")[:16] or None, "sha256_16"), (sh, "sha256")):
        if cand[0] and any(cand[0].lower() == k or k.startswith(cand[0].lower())
                           or cand[0].lower().startswith(k) for k in dec):
            pick, how = cand[0], cand[1]
            break
    add = "RIDER arm=%s" % arm
    if pick:
        add += " %s=%s" % (how, pick)
    elif (payload_path or payload_bytes is not None) and (md5 or sh):
        add += " md5=%s declared_digest_did_not_match_recomputed=MISMATCH" % md5
    else:
        add += " md5=UNRECOMPUTABLE(kernel_or_absent)"
    if extra:
        add += " " + extra
    new_msg = ((msg or "") + " | " + add).strip(" |")
    if re.search(r'-m\s+"[^"]*"', cmd or ""):
        return re.sub(r'-m\s+"[^"]*"', lambda m: '-m "%s"' % new_msg.replace('"', "'"), cmd, count=1)
    if re.search(r"-m\s+'[^']*'", cmd or ""):
        return re.sub(r"-m\s+'[^']*'", lambda m: '-m "%s"' % new_msg.replace('"', "'"), cmd, count=1)
    return cmd


# ───────────────────────── 发之后：按该线自己登记的规则出判决 ─────────────────────────
def rule_rows_diff(new, base, n_rows, lower_better=False):
    if new is None or base is None:
        return "NO_SCORE_YET_do_not_use_row_age_as_latency"
    q = 1.0 / float(n_rows)
    d = round((new - base) / q)
    if abs(d) < 1:
        return "B_TIE_board_unchanged_declared_flips_hit_hard_cases"
    better = (d < 0) if lower_better else (d > 0)
    return "B_FLIPS_LEVEL_candidate_better_on_board" if better else "B_REFUTED_candidate_worse_on_board"


def rule_step_quantised(new, base, step, sigma=None):
    if new is None or base is None:
        return "NO_SCORE_YET"
    d = new - base
    if abs(d) < step / 2.0:
        return "UNRESOLVED_within_one_printed_step"
    direction = "better" if d > 0 else "worse"
    return ("RESOLVED_%s_vs_registered_base" % direction if sigma
            else "RESOLVED_%s_weak_no_sigma" % direction)


def rule_same_day_floor(new_row, base_row, floor, direction="higher", same_day_gate=True):
    if not new_row or not base_row:
        return "UNVERIFIED_no_pair_to_read"
    d = (new_row.get("score") or 0) - (base_row.get("score") or 0)
    if same_day_gate and str(new_row.get("date", ""))[:10] != str(base_row.get("date", ""))[:10]:
        return "NOT_A_TEST_cross_day_drift_unmatched_do_not_claim_B"
    if abs(d) <= floor:
        return "BOARD_HAS_NOT_VOTED_within_same_day_floor"
    if direction == "lower":
        return "B_FLIPS_candidate_better_on_board" if d < 0 else "B_REFUTED_candidate_worse_on_board"
    return "B_FLIPS_candidate_better_on_board" if d > 0 else "B_REFUTED_candidate_worse_on_board"


def rule_bar(new, bar):
    if new is None:
        return "NO_SCORE_YET"
    if new > bar:
        return "ABOVE_registered_bar_level_improvement"
    if new == bar:
        return "AT_bar_level_only"
    return "BELOW_registered_bar_candidate_refuted_as_improvement"


RULES = ("rows_diff_over_n", "step_quantised", "same_day_floor", "bar")


# ───────────────────────── 夹具：合成行，不读盘、不读网 ─────────────────────────
def fixtures():
    cmd = 'kaggle competitions submit -c x -f p.csv -m "arm v23_by_assembly.csv sha256 508116eace5e0d14 vs v14"'
    good = {"arm": "v23_by_assembly.csv", "byte_identity": {"md5_now": "aa" * 16},
            "arms": [{"arm": "v23_by_assembly.csv", "sha256_16": "508116eace5e0d14"}]}
    dirty = identity_material(["v23"], [("md5_now", "abcdef1234567890"),
                                        ("submission_ref", "56356853" + "0" * 4),
                                        ("script_md5", "fba9626596"),
                                        ("crc_pad", "abcdef1234567890ab")])
    self_doc = {"byte_identity": {"self_asserted_md5": "21d6bb4a0dbf81ca1111111111111111"}}
    meas_doc = {"byte_identity": {"md5_now": "c7dc2d9f7b7a9024c63ef195ce3b85b6"}}
    row_meas = {"ref": "1", "fileName": "submission.csv", "score": 0.79,
                "description": "GroupSurvival_v1 md5=c7dc2d9f7b7a9024 single_declared_change"}
    row_self = {"ref": "2", "fileName": "submission.py", "score": 654.1,
                "description": "v355 pre-send pull md5 21d6bb4a0dbf81ca"}
    row_name = {"ref": "3", "fileName": "submission.csv", "score": 0.5, "description": "GroupSurvival_v1 rerun"}
    row_bare = {"ref": "4", "fileName": "submission.csv", "score": 0.6, "description": "see ref 58774743"}
    csv_text = ('ref,fileName,date,description,status,publicScore,privateScore\n'
                '56550123,submission.csv,2026-09-27 04:00:00,"Batch B rep2: identical carrier bytes'
                ' (no code change); carrier bytes 56356853, same code",SubmissionStatus.COMPLETE,\n'
                '56550999,submission.csv,2026-09-27 05:00:00,"arm k100 sha256_16=6b5a4348d98ec4bf",'
                'SubmissionStatus.SCORED,0.185,\n')
    return dict(cmd=cmd, good=good, dirty=dirty, self_doc=self_doc, meas_doc=meas_doc, row_meas=row_meas,
                row_self=row_self, row_name=row_name, row_bare=row_bare, csv_text=csv_text)


def self_test():
    f = fixtures()
    t = {}
    meas = identity_material_from_doc(f["meas_doc"])
    sf = identity_material_from_doc(f["self_doc"])
    t["positive_control_measured_digest_is_strong"] = \
        classify_row(f["row_meas"], meas)[0] == "JOINABLE_by_measured_digest"
    t["digest_match_prints_which_material"] = classify_row(f["row_meas"], meas)[1]["matched"] == \
        "c7dc2d9f7b7a9024" and classify_row(f["row_meas"], meas)[1]["declared_by_keys"] == ["md5_now"]
    t["injection_self_asserted_is_a_weaker_state"] = \
        classify_row(f["row_self"], sf)[0] == "JOINABLE_by_self_asserted_digest_recompute_before_quoting" \
        and classify_row(f["row_self"], sf)[1]["declared_by_keys"] == ["self_asserted_md5"]
    t["injection_digit_only_ref_is_never_identity"] = f["dirty"]["digest_tokens"] == ["abcdef1234567890"]
    t["injection_hex_below_min_is_dropped"] = "fba9626596" not in " ".join(f["dirty"]["digest_tokens"])
    t["injection_non_identity_key_is_ignored"] = \
        all(v == ["md5_now"] for v in f["dirty"]["provenance"].values())
    t["arm_name_only_is_weak_not_paired"] = classify_row(
        f["row_name"], identity_material(["GroupSurvival_v1"], list(walk_keyed(f["meas_doc"]))))[0] == \
        "JOINABLE_by_arm_name_only"
    t["injection_bare_row_carries_nothing"] = classify_row(f["row_bare"], meas)[0] == \
        "ROW_CARRIES_NO_REGISTERED_IDENTITY"
    t["injection_thin_material_is_not_a_verdict"] = classify_row(f["row_bare"], identity_material(["x"], []))[0] \
        == "NOT_CLASSIFIABLE_identity_material_too_thin"
    t["injection_price_only_row_cannot_turn_B_green"] = landed_anchor_verdict(meas, [f["row_bare"]], "OK")[0] \
        == "NO_LANDED_ROW_CARRIES_ANY_REGISTERED_ARM"
    t["verdict_self_asserted_is_not_the_strong_state"] = landed_anchor_verdict(sf, [f["row_self"]], "OK")[0] \
        == "LANDED_ANCHOR_self_asserted_digest_recompute_before_quoting"
    t["verdict_unreadable_is_third_state"] = landed_anchor_verdict(meas, None, "rc=1")[0] == \
        "RECEIPT_UNREADABLE_no_landed_anchor_claim"
    t["verdict_empty_rows_is_never_submitted"] = landed_anchor_verdict(meas, [], "OK")[0] == \
        "NO_LANDED_ROWS_line_never_submitted"
    rows, st = read_receipt(f["csv_text"])
    t["receipt_requires_ref_header"] = read_receipt("nope\n1,2,3")[1] == "NO_HEADER"
    t["receipt_column_proof_rejects_misaligned_table"] = read_receipt(
        f["csv_text"].replace("SubmissionStatus.", ""))[1] == \
        "COLUMN_PROOF_FAILED_status_column_not_submission_status"
    t["csv_parse_survives_quoted_comma_in_description"] = st == "OK" and len(rows) == 2 and \
        rows[0]["score"] is None and rows[1]["score"] == 0.185 and \
        rows[0]["status"] == "SubmissionStatus.COMPLETE" and "carrier bytes 56356853," in rows[0]["description"]
    naive = naive_split_rows(f["csv_text"])
    t["naive_comma_split_would_misread_the_same_bytes"] = naive[0]["status"] != "SubmissionStatus.COMPLETE" \
        and naive[0]["description"] != rows[0]["description"] and \
        naive[1]["status"] == "SubmissionStatus.SCORED"   # 没内嵌逗号的那行照样切对 ⇒ 错是逐行的，不是整表红的
    t["join_prefers_digest_over_arm_name"] = joinability(
        'kaggle competitions submit -c x -f p.csv -m "RIDER arm=k100 sha256_16=6b5a4348d98ec4bf"',
        {"arm": "k100", "byte_identity": {"sha256_16": "6b5a4348d98ec4bf"}})["state"] == \
        "WILL_LAND_joinable_by_digest_in_this_command"
    t["injection_digest_matching_nothing_is_flagged"] = joinability(
        'kaggle competitions submit -c x -f p.csv -m "arm v23 sha256 bbbbbbbbbbbbbbbb"',
        f["good"])["state"] == "WILL_LAND_digest_in_message_matches_nothing_declared_or_on_disk"
    noide = 'kaggle competitions submit -c x -f p.csv -m "see ref 56539723"'
    t["injection_no_identity_is_not_joinable_not_unknown"] = joinability(noide, f["good"])["state"] == \
        "WILL_LAND_NOT_JOINABLE_ticket_buys_untraceable_row"
    t["dash_m_double_quoted_is_parsed"] = parse_message(noide)[1] == "PARSED_double_quoted"
    t["unparsed_message_is_not_claimed_absent"] = identity_in_message(None)["state"] == \
        "MESSAGE_UNPARSED_do_not_claim_absent"
    t["missing_dash_m_is_cannot_judge"] = joinability("kaggle competitions submit -c x -f p.csv",
                                                     f["good"])["state"] == "CANNOT_JUDGE_NO_-m_flag_in_command"
    t["single_quoted_message_is_parsed"] = parse_message("-m 'arm v23 sha256 508116eace5e0d14'")[1] == \
        "PARSED_single_quoted"
    # 摘要两侧位数不同是**常态**（预注册写 32 位全 md5，-m 只带 16 位前缀），必须双向对得上
    t["message_prefix_matches_declared_full_digest"] = joinability(
        'kaggle competitions submit -c titanic -f x.csv -m "GroupSurvival_v1 md5=c7dc2d9f7b7a9024"',
        f["meas_doc"])["state"] == "WILL_LAND_joinable_by_digest_in_this_command"
    t["joinable_verdict_prints_declaring_field"] = joinability(
        'kaggle competitions submit -c titanic -f x.csv -m "GroupSurvival_v1 md5=c7dc2d9f7b7a9024"',
        f["meas_doc"])["detail"]["declared_by_keys"] == ["md5_now"]
    t["message_full_digest_matches_declared_prefix"] = joinability(
        'kaggle competitions submit -c x -f p.csv -m "sha256 ' + "508116eace5e0d14" + "f" * 48 + '"',
        {"byte_identity": {"sha256_16": "508116eace5e0d14"}})["state"] == \
        "WILL_LAND_joinable_by_digest_in_this_command"
    t["injection_same_length_different_digest_is_not_a_match"] = joinability(
        'kaggle competitions submit -c x -f p.csv -m "sha256 c7dc2d9e' + "0" * 32 + '"',
        f["meas_doc"])["state"] == "WILL_LAND_digest_in_message_matches_nothing_declared_or_on_disk"
    t["declared_value_below_prefix_floor_is_not_a_match"] = joinability(
        'kaggle competitions submit -c x -f p.csv -m "md5=c7dc2d9f7b7a9024"',
        {"byte_identity": {"md5": "c7dc2d9"}})["state"] == \
        "WILL_LAND_digest_in_message_matches_nothing_declared_or_on_disk"
    rid = rider_command(noide, "v23_by_assembly.csv", None, prereg_doc=f["good"])
    t["rider_keeps_original_message_and_adds_identity"] = "see ref 56539723" in parse_message(rid)[0] and \
        "RIDER arm=v23_by_assembly.csv" in rid
    t["rider_is_idempotent_rerun_adds_no_second_clause"] = rider_command(rid, "v23_by_assembly.csv", None,
                                                                        prereg_doc=f["good"]) == rid
    t["injection_rider_without_idempotency_gates_duplicates"] = rider_command(
        rid, "v23_by_assembly.csv", None, prereg_doc=f["good"], idempotent=False).count("RIDER arm=") == 2
    t["rider_without_payload_says_unrecomputable_not_blank"] = "md5=UNRECOMPUTABLE(kernel_or_absent)" in rid
    # 声明摘要与现算摘要不符 ⇒ 必须明写 MISMATCH 并印出现算值，不许拿一个新数字冒充身份
    mismatch = rider_command(noide, "a.csv", payload_bytes=b"x\n",
                             prereg_doc={"arm": "a.csv", "byte_identity": {"md5_now": "bb" * 16}})
    t["injection_rider_marks_mismatch_instead_of_inventing"] = "MISMATCH" in mismatch and \
        "md5=%s" % digest_bytes(b"x\n", "md5") in mismatch and "bbbbbbbb" not in mismatch
    t["best_landed_unknown_direction_gives_extremes"] = bar_for([0.231, 0.153], None)["state"] == \
        "DIRECTION_UNKNOWN_extremes_only"
    t["lower_is_better_line_never_reads_the_max_as_best"] = bar_for([0.231, 0.153, 0.207], True)["best"] == 0.153
    t["higher_is_better_line_still_uses_the_max"] = bar_for([592.5, 654.1], False)["best"] == 654.1
    t["titanic_one_row_better_flips_level"] = rule_rows_diff(0.77990, 0.77751, 418) == \
        "B_FLIPS_LEVEL_candidate_better_on_board"
    t["titanic_within_one_row_is_tie_not_noise"] = rule_rows_diff(0.77760, 0.77751, 418) == \
        "B_TIE_board_unchanged_declared_flips_hit_hard_cases"
    t["pending_is_not_zero_delta"] = rule_rows_diff(None, 0.77751, 418).startswith("NO_SCORE_YET")
    t["step_rule_without_sigma_is_weak"] = rule_step_quantised(0.09, 0.05, 0.01) == \
        "RESOLVED_better_weak_no_sigma"
    t["step_rule_with_sigma_stops_being_weak"] = rule_step_quantised(0.09, 0.05, 0.01, sigma=0.01) == \
        "RESOLVED_better_vs_registered_base"
    t["step_rule_inside_one_step_is_unresolved"] = rule_step_quantised(0.055, 0.05, 0.01) == \
        "UNRESOLVED_within_one_printed_step"
    same = {"date": "2026-09-27 08:00:00", "score": 620.0}
    base = {"date": "2026-09-27 04:00:00", "score": 600.0}
    cross = {"date": "2026-09-26 08:00:00", "score": 620.0}
    t["same_day_pair_above_floor_can_claim_direction"] = rule_same_day_floor(same, base, 13.8) == \
        "B_FLIPS_candidate_better_on_board"
    t["same_day_inside_floor_is_not_a_vote"] = rule_same_day_floor(
        {"date": "2026-09-27 09:00:00", "score": 610.0}, base, 13.8) == \
        "BOARD_HAS_NOT_VOTED_within_same_day_floor"
    t["cross_day_pair_must_not_claim_direction"] = rule_same_day_floor(same, cross, 13.8) == \
        "NOT_A_TEST_cross_day_drift_unmatched_do_not_claim_B"
    t["lower_is_better_direction_is_not_hardcoded_up"] = rule_same_day_floor(
        {"date": "2026-09-27 08:00:00", "score": 0.10}, {"date": "2026-09-27 04:00:00", "score": 0.15},
        0.005, direction="lower") == "B_FLIPS_candidate_better_on_board"
    t["bar_rule_equal_is_level_only"] = rule_bar(0.79957, 0.79957) == "AT_bar_level_only"
    t["bar_rule_below_refutes_improvement"] = rule_bar(0.74, 0.79957) == \
        "BELOW_registered_bar_candidate_refuted_as_improvement"
    t["every_landed_verdict_is_in_the_state_table"] = landed_anchor_verdict(meas, [f["row_meas"]], "OK")[0] \
        in LANDED_STATES and all(landed_anchor_verdict(meas, r, s)[0] in LANDED_STATES
                                 for r, s in (([f["row_bare"]], "OK"), ([], "OK"), (None, "rc=1")))
    t["all_checks_are_bool"] = all(v is True or v is False for v in t.values())
    return t


def prove_red():
    """每条闸各打一次"拆掉它就会出现假绿"——真代码必须判红，拆掉后必须变绿，两者缺一即该闸不承重。"""
    f = fixtures()
    out = []

    def item(name, real_state, broken_state, red_states):
        out.append({"gate": name, "real": real_state, "broken": broken_state,
                    "carries_weight": real_state in red_states and broken_state not in red_states})

    pairs_min = [("md5_now", "abcdef1234567890"), ("script_md5", "fba9626596")]
    item("min_hex_gate", identity_material(["v23"], pairs_min)["digest_tokens"],
         identity_material(["v23"], pairs_min, min_hex=4)["digest_tokens"], [["abcdef1234567890"]])
    item("digit_ref_guard", identity_material(["v23"], pairs_min + [("md5_now", "563568530000")])["digest_tokens"],
         identity_material(["v23"], pairs_min + [("md5_now", "563568530000")],
                           digit_guard=False)["digest_tokens"], [["abcdef1234567890"]])
    pairs_field = [("submission_ref_hex", "deadbeefcafe1234"), ("crc_pad", "abcdef1234567890ab")]
    item("field_name_gate", identity_material(["v23"], pairs_field)["digest_tokens"],
         identity_material(["v23"], pairs_field, field_gate=False)["digest_tokens"], [[]])
    rows, st = read_receipt(f["csv_text"])
    n = naive_split_rows(f["csv_text"])
    item("csv_parser_gate", st, "NAIVE_OK" if n[0]["status"] == "SubmissionStatus.COMPLETE" else "NAIVE_MISREAD",
         ["OK"])
    item("column_proof_gate", read_receipt(f["csv_text"].replace("SubmissionStatus.", ""))[1],
         "OK" if read_receipt(f["csv_text"].replace("SubmissionStatus.", ""),
                              require_status_shape=False)[1] == "OK" else "STILL_RED",
         ["COLUMN_PROOF_FAILED_status_column_not_submission_status"])
    meas = identity_material_from_doc(f["meas_doc"])
    global PREFIX_MIN
    doc7 = {"byte_identity": {"md5": "c7dc2d9"}}          # 登记侧只有 7 位（短于地板）
    cmd16 = 'kaggle competitions submit -c x -f p.csv -m "md5=c7dc2d9f7b7a9024"'
    keep = PREFIX_MIN
    PREFIX_MIN = 4                                         # 拆地板：7 位重合即算同一把摘要
    broken_floor = joinability(cmd16, doc7)["state"]
    PREFIX_MIN = keep
    item("prefix_floor", joinability(cmd16, doc7)["state"], broken_floor,
         ["WILL_LAND_digest_in_message_matches_nothing_declared_or_on_disk"])
    tier_real = identity_material(["v355"], list(walk_keyed(f["self_doc"])))
    tier_broken = identity_material(["v355"], list(walk_keyed(f["self_doc"])), asserted_tier=False)
    item("self_asserted_tier", classify_row(f["row_self"], tier_real)[0],
         classify_row(f["row_self"], tier_broken)[0],
         ["JOINABLE_by_self_asserted_digest_recompute_before_quoting"])
    noide = 'kaggle competitions submit -c x -f p.csv -m "see ref 56539723"'
    good = {"arm": "v23_by_assembly.csv", "arms": [{"arm": "v23_by_assembly.csv",
                                                    "sha256_16": "508116eace5e0d14"}]}
    rid = rider_command(noide, "v23_by_assembly.csv", None, prereg_doc=good)
    item("rider_idempotency", rider_command(rid, "v23_by_assembly.csv", None, prereg_doc=good).count("RIDER arm="),
         rider_command(rid, "v23_by_assembly.csv", None, prereg_doc=good, idempotent=False).count("RIDER arm="),
         [1])
    same = {"date": "2026-09-27 08:00:00", "score": 620.0}
    cross = {"date": "2026-09-26 08:00:00", "score": 654.1}
    item("same_day_gate", rule_same_day_floor(same, cross, 13.8),
         rule_same_day_floor(same, cross, 13.8, same_day_gate=False),
         ["NOT_A_TEST_cross_day_drift_unmatched_do_not_claim_B"])
    item("direction_gate", bar_for([0.231, 0.153, 0.207], None)["state"], "best_by_declared_direction",
         ["DIRECTION_UNKNOWN_extremes_only"])
    caught = [x["gate"] for x in out if x["carries_weight"]]
    return {"prove_red": len(caught) == len(out), "gates": len(out), "carrying_weight": caught,
            "dead_gates": [x["gate"] for x in out if not x["carries_weight"]], "detail": out}


def main():
    ap = argparse.ArgumentParser(description="Landed-row identity joinability audit (0 sends)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--prove-red", action="store_true")
    ap.add_argument("mode", nargs="?", choices=["precheck", "rows", "adjudicate"])
    ap.add_argument("--cmd")
    ap.add_argument("--prereg")
    ap.add_argument("--payload")
    ap.add_argument("--arm")
    ap.add_argument("--rider", action="store_true")
    ap.add_argument("--slug")
    ap.add_argument("--receipt-file")
    ap.add_argument("--rule", choices=RULES)
    ap.add_argument("--new", type=float)
    ap.add_argument("--base", type=float)
    ap.add_argument("--n-rows", type=float)
    ap.add_argument("--step", type=float)
    ap.add_argument("--sigma", type=float)
    ap.add_argument("--floor", type=float)
    ap.add_argument("--bar", type=float)
    ap.add_argument("--direction", choices=["higher", "lower"])
    a = ap.parse_args()

    if a.selftest:
        t = self_test()
        red = [k for k, v in t.items() if v is not True]
        print(json.dumps({"checks": len(t), "red": red}, ensure_ascii=False))
        return 1 if red else 0
    if getattr(a, "prove_red"):
        p = prove_red()
        print(json.dumps({k: v for k, v in p.items() if k != "detail"}, ensure_ascii=False))
        return 0 if p["prove_red"] else 1
    if a.mode == "precheck":
        if not a.cmd or not a.prereg:
            print(json.dumps({"verdict": "NEEDS_--cmd_and_--prereg"})); return 2
        doc = json.loads(Path(a.prereg).read_text(encoding="utf-8", errors="replace"))
        r = joinability(a.cmd, doc, a.payload)
        if a.rider:
            r["rider_command"] = rider_command(a.cmd, a.arm or str(doc.get("arm")), a.payload, prereg_doc=doc)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0
    if a.mode == "rows":
        if a.receipt_file:
            rows, st = read_receipt(Path(a.receipt_file).read_text(encoding="utf-8", errors="replace"))
        elif a.slug:
            rows, st = live_receipt(a.slug)
        else:
            print(json.dumps({"verdict": "NEEDS_--slug_or_--receipt-file"})); return 2
        doc = json.loads(Path(a.prereg).read_text(encoding="utf-8", errors="replace")) if a.prereg else {}
        ident = identity_material_from_doc(doc)
        v, ev = landed_anchor_verdict(ident, rows, st)
        print(json.dumps({"read_state": st, "n_rows": len(rows) if rows else 0, "verdict": v,
                          "identity_material": {k: ident[k] for k in
                                                ("strong_digests", "weak_digests", "name_tokens")},
                          "joinable_rows": ev}, ensure_ascii=False, indent=1))
        return 0
    if a.mode == "adjudicate":
        if not a.rule:
            print(json.dumps({"verdict": "NEEDS_--rule"})); return 2
        if a.rule == "rows_diff_over_n":
            v = rule_rows_diff(a.new, a.base, a.n_rows or 418, lower_better=(a.direction == "lower"))
        elif a.rule == "step_quantised":
            v = rule_step_quantised(a.new, a.base, a.step or 0.01, sigma=a.sigma)
        elif a.rule == "bar":
            v = rule_bar(a.new, a.bar if a.bar is not None else a.base)
        else:
            v = rule_same_day_floor({"score": a.new, "date": ""}, {"score": a.base, "date": ""},
                                    a.floor or 0.0, direction=a.direction or "higher")
        print(json.dumps({"rule": a.rule, "verdict": v}, ensure_ascii=False))
        return 0
    print(json.dumps({"usage": "python3 landed_row_audit.py --selftest | --prove-red | "
                               "precheck --cmd '...' --prereg f.json [--payload p] [--rider] | "
                               "rows (--slug s | --receipt-file f) --prereg f.json | adjudicate --rule ... "
                               "[--new/--base/--n-rows/--step/--sigma/--floor/--bar/--direction]"}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
