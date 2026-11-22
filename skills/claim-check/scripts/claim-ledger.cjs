#!/usr/bin/env node
/**
 * claim-ledger.cjs — 声明台账规范化与可机器拒绝的校验器
 *
 * 用法:
 *   node claim-ledger.cjs <claims.json>        校验台账
 *   node claim-ledger.cjs --id ref1 ref2 ...   只打印 coverage_id（调试编码用）
 *   node claim-ledger.cjs --self-test          内置自检
 *
 * 编码方案取自 cloudflare/security-audit-skill 的 coverage ledger（MIT），
 * 精简重写：去除六阶段审计流程，只保留「同一对象恒得同一 ID」这一性质。
 *
 * 零依赖。设计意图：让「我核过了」从口头声明变成可被 exit code 拒绝的断言。
 */

"use strict";

const fs = require("node:fs");

// ---------------------------------------------------------------- 约束上限
const LIMITS = Object.freeze({
  inputBytes: 5 * 1024 * 1024,
  claims: 2000,
  listItems: 500,
  textLength: 1024,
  errors: 100,
});

// ---------------------------------------------------------------- 正则常量
// 禁止控制符(仅 Cc，不误伤换行)、零宽与方向控制(Cf)、行/段分隔符、默认可忽略码位
const FORBIDDEN = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{Default_Ignorable_Code_Point}]/u;
// 必须含至少一个非空白、非控制、非默认可忽略字符
const VISIBLE = /[^\p{White_Space}\p{Cc}\p{Cf}\p{Default_Ignorable_Code_Point}]/u;
// 原子键名只允许小写字母、数字、下划线、短横线，须以字母开头
const ASPECT_KEY = /^[a-z][a-z0-9_-]{0,31}$/;
// 四态 + 待核
const VERDICTS = new Set(["verified", "partial", "unverified", "false", "pending"]);
// pending 之外必须给 as_of；pending 之外必须给 source
const EVIDENCE_KINDS = new Set(["url", "command", "local_file", "none"]);

const REQUIRED_STRING_FIELDS = [
  "assertion",
  "subject",
  "predicate",
  "object",
  "boundary",
  "scope",
  "as_of",
];

// ---------------------------------------------------------------- 基础工具
function hasOwn(obj, key) {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

function isObject(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function hasValidUnicodeScalarValues(value) {
  let index = 0;
  while (index < value.length) {
    const first = value.charCodeAt(index++);
    if (first >= 0xd800 && first <= 0xdbff) {
      if (index >= value.length) return false;
      const second = value.charCodeAt(index++);
      if (second < 0xdc00 || second > 0xdfff) return false;
    } else if (first >= 0xdc00 && first <= 0xdfff) {
      return false;
    }
  }
  return true;
}

/**
 * 原子引用规范化：拒绝不可见、控制符、首尾空白、非 NFC。
 * 不做大小写折叠、不做 slug 化——两者都会造成对象身份碰撞。
 */
function isCanonicalRef(value, maxLength = LIMITS.textLength) {
  return (
    typeof value === "string" &&
    value.length > 0 &&
    value.length <= maxLength &&
    value.trim() === value &&
    hasValidUnicodeScalarValues(value) &&
    VISIBLE.test(value) &&
    !FORBIDDEN.test(value) &&
    value.normalize("NFC") === value
  );
}

/** RFC 3986 百分号编码，仅保留 unreserved，其余字节用大写 %HH */
function encodeRef(value) {
  if (!isCanonicalRef(value)) throw new TypeError(`invalid canonical ref: ${JSON.stringify(value)}`);
  let out = "";
  for (const byte of Buffer.from(value, "utf8")) {
    const unreserved =
      (byte >= 0x41 && byte <= 0x5a) ||
      (byte >= 0x61 && byte <= 0x7a) ||
      (byte >= 0x30 && byte <= 0x39) ||
      byte === 0x2d ||
      byte === 0x2e ||
      byte === 0x5f ||
      byte === 0x7e;
    out += unreserved ? String.fromCharCode(byte) : `%${byte.toString(16).toUpperCase().padStart(2, "0")}`;
  }
  return out;
}

// ---------------------------------------------------------------- 台账核心
const REF_FIELDS = ["subject", "predicate", "object", "boundary", "scope"];
const OPTIONAL_REF_FIELDS = ["aspect"];

/**
 * coverage_id = subject::predicate::object::boundary::scope[::aspect]
 * 五(+1) 个维度全部固定，缺一不可 -> 杜绝「同一对象因维度缺失而得到两个 ID」。
 */
function claimId(entry) {
  const refs = {};
  for (const field of REF_FIELDS) {
    if (!hasOwn(entry, field)) throw new TypeError(`missing ref field: ${field}`);
    refs[field] = entry[field];
  }
  const fields = [...REF_FIELDS];
  if (hasOwn(entry, "aspect") && entry.aspect !== null) {
    if (!ASPECT_KEY.test(entry.aspect)) throw new TypeError(`invalid aspect key: ${entry.aspect}`);
    refs.aspect = entry.aspect;
    fields.push("aspect");
  }
  return fields.map((f) => encodeRef(refs[f])).join("::");
}

function decodeId(id) {
  return id.split("::").map((part) => decodeURIComponent(part));
}

function isIsoDate(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const d = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === value;
}

/** fingerprint：同一根因在各状态下保持同一值。不得包含行号、轮次、agent、裁决。 */
function isValidFingerprint(value) {
  return typeof value === "string" && /^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$/.test(value);
}

// ---------------------------------------------------------------- 校验主体
function validateLedger(root, today) {
  const errors = [];
  const push = (msg) => {
    if (errors.length < LIMITS.errors) errors.push(msg);
  };

  if (!Array.isArray(root)) {
    push("$: ledger must be a top-level JSON array");
    return errors;
  }
  if (root.length > LIMITS.claims) push(`$: exceeds ${LIMITS.claims} claims`);
  if (root.length === 0) push("$: ledger is empty — an empty ledger is not a coverage claim");

  const seenId = new Map();
  const seenFingerprint = new Map();
  const seenRefs = new Map();

  root.slice(0, LIMITS.claims).forEach((entry, index) => {
    const at = `$[${index}]`;
    if (!isObject(entry)) {
      push(`${at}: expected object`);
      return;
    }

    for (const field of REQUIRED_STRING_FIELDS) {
      if (!hasOwn(entry, field)) {
        push(`${at}.${field}: missing required field`);
        continue;
      }
      if (field === "as_of") {
        if (entry[field] !== "unknown" && !isIsoDate(entry[field])) {
          push(`${at}.as_of: must be YYYY-MM-DD or the literal "unknown"`);
        }
        continue;
      }
      if (!isCanonicalRef(entry[field])) {
        push(`${at}.${field}: not a canonical reference (empty/whitespace/control/non-NFC)`);
      }
    }

    if (hasOwn(entry, "aspect") && entry.aspect !== null && !ASPECT_KEY.test(entry.aspect)) {
      push(`${at}.aspect: must match ${ASPECT_KEY}`);
    }

    // ---- ID 唯一性
    let id = null;
    try {
      id = claimId(entry);
    } catch (err) {
      push(`${at}: cannot derive coverage_id (${err.message})`);
    }
    if (id) {
      if (seenId.has(id)) {
        push(`${at}.coverage_id: duplicate ${id} (also at $[${seenId.get(id)}])`);
      } else {
        seenId.set(id, index);
      }
      const refKey = JSON.stringify([entry.subject, entry.predicate, entry.object, entry.boundary, entry.scope, entry.aspect ?? null]);
      if (seenRefs.has(refKey) && seenRefs.get(refKey) !== id) {
        push(`${at}: same semantic tuple produced different coverage_id — canonical identity collision`);
      }
      seenRefs.set(refKey, id);
    }

    // ---- 裁决
    if (!hasOwn(entry, "verdict")) {
      push(`${at}.verdict: missing required field`);
    } else if (!VERDICTS.has(entry.verdict)) {
      push(`${at}.verdict: must be one of ${[...VERDICTS].join("|")}`);
    }

    // ---- 证据块
    const evidence = entry.evidence;
    const verdict = entry.verdict;
    const isPending = verdict === "pending";

    if (!Array.isArray(evidence) || evidence.length === 0) {
      if (!isPending) push(`${at}.evidence: non-pending claim requires at least one evidence entry`);
      else if (!Array.isArray(evidence)) push(`${at}.evidence: must be an array`);
    } else {
      if (evidence.length > LIMITS.listItems) push(`${at}.evidence: exceeds ${LIMITS.listItems} entries`);
      evidence.slice(0, LIMITS.listItems).forEach((ev, i) => {
        const evAt = `${at}.evidence[${i}]`;
        if (!isObject(ev)) {
          push(`${evAt}: expected object`);
          return;
        }
        if (!EVIDENCE_KINDS.has(ev.kind)) {
          push(`${evAt}.kind: must be one of ${[...EVIDENCE_KINDS].join("|")}`);
        }
        if (typeof ev.locator !== "string" || !isCanonicalRef(ev.locator)) {
          push(`${evAt}.locator: missing or non-canonical`);
        }
        if (ev.kind !== "none" && ev.kind !== undefined) {
          // 每条结论必须落到一个可点开的 URL 或一条可重跑的命令
          if (!hasOwn(ev, "locator") || ev.locator === "") {
            push(`${evAt}.locator: evidence kind ${ev.kind} requires a locator`);
          }
        }
        if (hasOwn(ev, "observed_at") && ev.observed_at !== "unknown" && !isIsoDate(ev.observed_at)) {
          push(`${evAt}.observed_at: must be YYYY-MM-DD or "unknown"`);
        }
      });
    }

    // ---- 未证实/待核必须给精确缺口
    if (isPending || verdict === "unverified") {
      const gap = entry.unresolved;
      if (typeof gap !== "string" || !isCanonicalRef(gap)) {
        push(`${at}.unresolved: ${verdict} claims must name the exact unresolved fact`);
      }
    }

    // ---- 不实必须给反驳证据（不能只说"不实"）
    if (verdict === "false") {
      const ref = entry.refuted_by;
      if (typeof ref !== "string" || !isCanonicalRef(ref)) {
        push(`${at}.refuted_by: false claims must cite the refuting evidence`);
      }
    }

    // ---- pending 纪律：除 pending 外不接受空 source；pending 不参与任何计数结论
    if (typeof entry.source !== "string" || !isCanonicalRef(entry.source)) {
      push(`${at}.source: must name the evidence tier / origin (e.g. vendor-index, gh-api, local)`);
    }

    // ---- as_of 纪律：非 pending 且 as_of 未知，必须显式标记
    if (!isPending && entry.as_of === "unknown" && entry.as_of_unknown_reason === undefined) {
      push(`${at}.as_of_unknown_reason: as_of "unknown" must state why the baseline date is unavailable`);
    }

    // ---- today 早于 as_of = 逻辑不可能
    if (today && isIsoDate(entry.as_of) && today < entry.as_of) {
      push(`${at}.as_of: ${entry.as_of} is in the future relative to ${today}`);
    }

    // ---- fingerprint
    if (hasOwn(entry, "fingerprint")) {
      if (!isValidFingerprint(entry.fingerprint)) {
        push(`${at}.fingerprint: must match ^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$`);
      } else if (seenFingerprint.has(entry.fingerprint)) {
        push(`${at}.fingerprint: duplicate ${entry.fingerprint} (also at $[${seenFingerprint.get(entry.fingerprint)}])`);
      } else {
        seenFingerprint.set(entry.fingerprint, index);
      }
    }
  });

  return errors;
}

// ---------------------------------------------------------------- 运行入口
function run(filePath) {
  let raw;
  try {
    const stat = fs.statSync(filePath);
    if (stat.size > LIMITS.inputBytes) {
      console.error(`FAIL: input exceeds ${LIMITS.inputBytes} bytes`);
      return 1;
    }
    raw = fs.readFileSync(filePath, "utf8");
  } catch (err) {
    console.error(`FAIL: cannot read ${filePath}: ${err.message}`);
    return 1;
  }

  let root;
  try {
    root = JSON.parse(raw);
  } catch (err) {
    console.error(`FAIL: invalid JSON: ${err.message}`);
    return 1;
  }

  const today = new Date().toISOString().slice(0, 10);
  const errors = validateLedger(root, today);
  if (errors.length === 0) {
    console.log(`OK: ${root.length} claim(s) validated`);
    return 0;
  }
  for (const err of errors) console.error(`FAIL: ${err}`);
  return 1;
}

function selfTest() {
  const base = {
    assertion: "Qwen3-4B QLoRA 270 step token acc 84.1%",
    subject: "project/qwen3-4b-qlora",
    predicate: "token-accuracy",
    object: "0.841",
    boundary: "eval/gsm8k-test-split",
    scope: "run/2026-10-a",
    verdict: "verified",
    as_of: "2026-10-13",
    source: "local",
    evidence: [{ kind: "local_file", locator: "~/project-review-20261013/metrics/qlora.json", observed_at: "2026-10-13" }],
  };
  const cases = [];
  const ok = (name, ledger) => cases.push([name, ledger, 0]);
  const bad = (name, ledger) => cases.push([name, ledger, 1]);

  ok("minimal valid", [base]);
  ok("aspect variant coexists", [base, { ...base, aspect: "cost" }]);
  bad("duplicate identity", [base, { ...base }]);
  bad("missing predicate", [(({ predicate, ...r }) => r)(base)]);
  bad("pending without unresolved", [{ ...base, verdict: "pending", evidence: [] }]);
  ok("pending with unresolved", [{ ...base, verdict: "pending", evidence: [], unresolved: "官方定价页未取到" }]);
  bad("false without refutation", [{ ...base, verdict: "false" }]);
  bad("no evidence on verified", [{ ...base, evidence: [] }]);
  bad("trailing whitespace ref", [{ ...base, subject: "project/qwen3-4b-qlora " }]);
  bad("zero width ref", [{ ...base, object: "0.841\u200b" }]);
  bad("non-NFC ref", [{ ...base, assertion: "Cafe\u0301 0.841" }]);
  bad("future as_of", [{ ...base, as_of: "2099-01-01" }]);
  bad("unknown as_of without reason", [{ ...base, as_of: "unknown" }]);
  ok("unknown as_of with reason", [{ ...base, as_of: "unknown", as_of_unknown_reason: "帖内未给出测量日期" }]);
  bad("duplicate fingerprint", [{ ...base, fingerprint: "qwen3.qlora.acc" }, { ...base, aspect: "cost", fingerprint: "qwen3.qlora.acc" }]);
  bad("empty ledger", []);
  bad("verdict typo", [{ ...base, verdict: "mostly-true" }]);

  let failed = 0;
  for (const [name, ledger, expectFail] of cases) {
    const errors = validateLedger(ledger, "2026-10-24");
    const actuallyFailed = errors.length > 0;
    if (actuallyFailed !== Boolean(expectFail)) {
      console.error(`SELFTEST FAIL: ${name} — expected ${expectFail ? "rejection" : "acceptance"}, got ${actuallyFailed ? errors[0] : "acceptance"}`);
      failed += 1;
    } else {
      console.log(`ok - ${name}${expectFail ? ` (rejected: ${errors[0]})` : ""}`);
    }
  }

  // 编码幂等性与可逆性
  const id = claimId(base);
  if (claimId(base) !== id) {
    console.error("SELFTEST FAIL: id not deterministic");
    failed += 1;
  }
  const decoded = decodeId(id);
  if (decoded.join("|") !== [base.subject, base.predicate, base.object, base.boundary, base.scope].join("|")) {
    console.error("SELFTEST FAIL: id not reversible");
    failed += 1;
  }
  console.log(`id(${cases.length} cases) = ${id}`);

  const total = cases.length + 2;
  console.log(`\n${total - failed}/${total} passed`);
  return failed === 0 ? 0 : 1;
}

function main(argv) {
  const [first, ...rest] = argv;
  if (!first || first === "--help" || first === "-h") {
    console.log("usage: node claim-ledger.cjs <claims.json> | --id <ref>... | --self-test");
    return first ? 0 : 2;
  }
  if (first === "--self-test") return selfTest();
  if (first === "--id") {
    if (rest.length !== 4 && rest.length !== 5) {
      console.error("--id requires 4 or 5 refs: subject predicate object boundary scope [aspect]");
      return 2;
    }
    const [subject, predicate, object, boundary, scope, aspect] = rest;
    console.log(claimId({ subject, predicate, object, boundary, scope, ...(aspect ? { aspect } : {}) }));
    return 0;
  }
  return run(first);
}

if (require.main === module) process.exit(main(process.argv.slice(2)));

module.exports = { claimId, decodeId, encodeRef, isCanonicalRef, validateLedger, isValidFingerprint };
