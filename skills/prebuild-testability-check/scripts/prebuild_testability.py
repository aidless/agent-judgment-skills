#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pre-build testability kernel -- zero machine time, zero writes.

Answers one class of question before any cell/shot/GO is spent: could the run you
are about to ask for DECIDE anything, given what is already carried on disk?

Three modes, one shared arithmetic:
  additivity   -- two measured legs shipped as ONE arm: is the joint dose
                  predictable as the sum, and would that sum fund anything?
  pricing      -- one candidate dose: priced into decision units, is it above the
                  floor of the panel that would have to measure it?
  escalation   -- an unresolved arm/candidate: does MORE n ever cross the bar, or
                  does the bar sit outside the interval already measured?

Every input number must come from a carrier (file read by the caller and passed in
via --input). Nothing here runs a simulation, touches Kaggle, or invents a prior:
a missing premise returns None in its own field and an INSTRUMENT_GAP verdict,
never a guessed constant.

    python3 prebuild_testability.py --input spec.json
    python3 prebuild_testability.py --selftest-only
    python3 prebuild_testability.py --prove-red

Exit codes: 0 verdict produced (or all fixtures behaved as declared),
2 a prove-red fault escaped, 3 no verdict (gap / premises missing / row counts short).
"""
from __future__ import annotations

import argparse
import json
import math
import sys

Z_POWER = 2.802   # two-sided 80%-power normal factor; the convention the KAGG P2_money ruler uses
Z_CI90 = 1.645    # one-sided 90% factor -- "CI90 excludes zero"
GAP = "INSTRUMENT_GAP"


# ---------------------------------------------------------------- kernels

def n_needed(z, sd, target):
    """Cells/trajectories to resolve `target` at power z. None if any premise is absent."""
    if not (sd and target and target > 0 and z):
        return None
    return int(math.ceil((z * sd / target) ** 2))


def mde(z, sd, n):
    """Smallest dose an n-cell panel resolves. None if the panel or sd is unknown."""
    if not (sd and n and n > 0 and z):
        return None
    return round(z * sd / math.sqrt(n), 4)


def se_band(se_a, se_b):
    """SE of a sum with rho unmeasured: print all three ends, decide on the pessimistic one."""
    if not (se_a and se_b):
        return None
    return {
        "rho_minus1": round(abs(se_a - se_b), 4),
        "rho_0": round(math.hypot(se_a, se_b), 4),
        "rho_plus1": round(se_a + se_b, 4),
        "arithmetic": "sqrt(se_a^2+se_b^2+2*rho*se_a*se_b); rho NOT measured, band printed, pessimistic end used",
        "used_for_decisions": "rho_plus1",
    }


def price_at_rung(dose, rungs):
    """Ladder floor only. Never interpolate upward; below the floor is unmeasurable."""
    if dose is None or not rungs:
        return {"dose": dose, "rung": None, "pp": None, "points": None,
                "pct_of_gap": None, "note": GAP + "_no_ladder"}
    ok = [r for r in rungs if r.get("points") is not None and r.get("dose") is not None]
    if not ok:
        return {"dose": dose, "rung": None, "pp": None, "points": None,
                "pct_of_gap": None, "note": GAP + "_no_ladder"}
    kinds = {r.get("rate_kind", "marginal") for r in ok}
    if kinds != {"marginal"}:
        return {"dose": dose, "rung": None, "pp": None, "points": None,
                "pct_of_gap": None, "note": "AVERAGE_NOT_MARGINAL_refused",
                "why": "an average price per unit is not the price of the NEXT unit; the "
                       "substitution was retracted once already, so the ladder refuses to carry it"}
    lo = min(ok, key=lambda r: r["dose"])
    if dose < lo["dose"]:
        return {"dose": dose, "rung": None, "pp": None, "points": None, "pct_of_gap": None,
                "note": "BELOW_LOWEST_RUNG"}
    hi = max(ok, key=lambda r: r["dose"])
    if dose > hi["dose"]:
        return {"dose": dose, "rung": hi["dose"], "pp": hi.get("pp"), "points": hi.get("points"),
                "pct_of_gap": None, "note": "NOT_EXTRAPOLABLE_above_top_rung"}
    r = max((x for x in ok if x["dose"] <= dose), key=lambda x: x["dose"])
    return {"dose": dose, "rung": r["dose"], "pp": r.get("pp"), "points": r.get("points"),
            "pct_of_gap": None, "note": "floored_to_rung_bottom"}


def price_pct_of_gap(priced, gap):
    if priced.get("points") is None or not gap:
        priced["pct_of_gap"] = None
        return priced
    priced["pct_of_gap"] = round(100.0 * priced["points"] / gap, 2)
    return priced


def wider_ci(naive, clustered):
    """Use the wider interval; if the clustered one is narrower it must NOT be the one used."""
    if not naive:
        return {"ci": clustered, "which": "clustered", "why": "naive absent -- only one readable"}
    if not clustered:
        return {"ci": naive, "which": "naive", "why": "clustered absent"}
    w_n = naive[1] - naive[0]
    w_c = clustered[1] - clustered[0]
    if w_c >= w_n:
        return {"ci": clustered, "which": "clustered", "why": "clustered is the wider of the two"}
    return {"ci": naive, "which": "naive",
            "why": "clustered came out NARROWER -- pseudo-replication or a broken cluster unit; "
                   "using it would understate the interval"}


# ---------------------------------------------------------------- mode: additivity

def check_additivity(spec):
    legs = spec.get("legs") or []
    out = {}
    if len(legs) < 2 or any(l.get("mean_delta") is None or l.get("currency") is None for l in legs):
        out["verdict"] = GAP + "_leg_premise_missing"
        out["consequence"] = "no arithmetic performed; go get the leg carrier or do not ask this question"
        return out
    cur = {l["currency"] for l in legs}
    if len(cur) > 1:
        out["verdict"] = "CURRENCY_MISMATCH_currencies"
        out["currencies"] = sorted(cur)
        out["consequence"] = ("refusing to add: " + " vs ".join(sorted(cur)) +
                              " are different books. Convert and state the assumption first.")
        return out

    add = round(sum(l["mean_delta"] for l in legs), 4)
    ses = [l.get("se") for l in legs]
    band = se_band(ses[0], ses[1]) if None not in ses and all(ses) else None
    sd_ref = legs[0].get("sd")
    n_panel = legs[0].get("n")

    ints = spec.get("interactions_measured") or []
    pos = [i["interaction"] for i in ints if (i.get("interaction") or 0) > 0]
    largest_pos = max(pos) if pos else None
    largest_abs = max((abs(i["interaction"]) for i in ints if i.get("interaction") is not None),
                      default=None)

    target = spec.get("target") or {}
    tgt_dose = target.get("dose")
    need_be = round(-add, 4) if add < 0 else 0.0
    need_tgt = round(tgt_dose - add, 4) if tgt_dose is not None else None

    out["currency"] = list(cur)[0]
    out["additive_prediction"] = add
    out["se_band"] = band
    out["interaction_needed"] = {
        "to_break_even": need_be,
        "to_reach_target": need_tgt,
        "target_kind": target.get("kind"),
        "arithmetic": "I_needed = target - sum(legs)",
    }
    out["interaction_prior_from_carriers"] = {
        "n_arms_measured": len(ints),
        "largest_positive": largest_pos,
        "largest_absolute": largest_abs,
        "ratio_needed_over_largest_positive": (round(need_be / largest_pos, 2)
                                               if largest_pos else None),
        "ratio_needed_over_largest_absolute": (round(need_be / largest_abs, 3)
                                               if largest_abs else None),
        "note": ("no measured interaction on this engine => no prior, and NO GUESSED CONSTANT; "
                 "additivity cannot be argued" if not ints else
                 "prior only from arms that actually split the interaction term"),
    }
    n_be = n_needed(spec.get("z", Z_POWER), sd_ref, need_be) if need_be else None
    n_big = n_needed(spec.get("z", Z_POWER), sd_ref, largest_abs)
    mde_panel = mde(spec.get("z", Z_POWER), sd_ref, n_panel)
    out["power"] = {
        "n_to_resolve_the_sum_itself": n_be,
        "n_to_resolve_an_interaction_as_large_as_any_measured": n_big,
        "n_available_on_the_panel_that_measured_the_legs": n_panel,
        "multiple_of_the_panel_needed": (round(n_big / n_panel, 1) if n_big and n_panel else None),
        "mde_on_that_panel": mde_panel,
        "arithmetic": "n = (z x sd / target)^2; MDE = z x sd / sqrt(n)",
    }
    floor = price_pct_of_gap(price_at_rung(mde_panel, spec.get("rungs") or []), spec.get("gap"))
    out["detectability_floor_in_decision_units"] = dict(floor, **{
        "reading": (None if floor.get("pct_of_gap") is None else
                    "anything closing less than this share of the gap is INVISIBLE on the panel "
                    "that measured the legs, whatever its true size")})

    worse = [l.get("arm") for l in legs
             if (l.get("escalation") or {}).get("resolved")
             and _resolved_worse(l["escalation"], l["escalation"].get("better_is", "lower"))]
    testable = bool(n_big and n_panel and n_big <= n_panel)
    out["conditions"] = {
        "additive_prediction_positive": add > 0,
        "a_leg_resolved_worse_on_its_own_ruler": worse,
        "interaction_testable_on_the_existing_panel": testable,
    }
    # Priority is declared BEFORE the reading, so the verdict name cannot be picked
    # after the numbers are on the table.
    if worse:
        out["verdict"] = "NOT_FUNDED_leg_resolved_worse_on_its_own_ruler"
        out["rule_fired"] = 1
    elif add <= 0:
        out["verdict"] = "SUBADDITIVE_sum_of_legs_is_negative"
        out["rule_fired"] = 2
    elif not testable:
        out["verdict"] = "NOT_COMPUTABLE_panel_cannot_resolve_the_interaction"
        out["rule_fired"] = 3
    elif add > 0 and largest_pos and need_be and need_be / largest_pos >= 1:
        out["verdict"] = "NOT_COMPUTABLE_interaction_prior_too_small_to_fund_the_sum"
        out["rule_fired"] = 4
    else:
        out["verdict"] = "ADDITIVE_AND_FUNDED_worth_a_run"
        out["rule_fired"] = 5
    out["consequence"] = ("do not build the joint arm; the run cannot answer the question it was "
                          "asked to answer" if out["verdict"].startswith(("NOT_", "SUBADD"))
                          else "a joint run is testable -- still needs the user's named GO")
    return out


def _resolved_worse(esc, better_is):
    mean = esc.get("mean")
    if mean is None:
        return False
    return (mean > 0) if better_is == "lower" else (mean < 0)


# ---------------------------------------------------------------- mode: pricing

def check_pricing(spec):
    dose = (spec.get("candidate") or {}).get("dose")
    gap = spec.get("gap")
    if dose is None:
        return {"verdict": GAP + "_price_missing",
                "consequence": "no carrier back the dose; nothing to price"}
    rungs = spec.get("rungs") or []
    priced = price_pct_of_gap(price_at_rung(dose, rungs), gap)
    out = {"candidate": spec["candidate"].get("arm"), "priced": priced}
    if priced["note"] == GAP + "_no_ladder":
        out["verdict"] = priced["note"]
        out["consequence"] = "the ladder itself has no carrier this round"
        return out
    if priced["note"] in ("BELOW_LOWEST_RUNG", "AVERAGE_NOT_MARGINAL_refused",
                          "NOT_EXTRAPOLABLE_above_top_rung"):
        out["verdict"] = "NOT_PRICABLE_" + priced["note"]
        out["consequence"] = ("report it as unmeasurable in decision units -- do not round it to 0 "
                             "and do not interpolate a rung that was never measured")
        return out

    sd = (spec.get("panel") or {}).get("sd")
    n = (spec.get("panel") or {}).get("n")
    m = mde(spec.get("z", Z_POWER), sd, n)
    out["panel_resolution"] = {
        "mde": m, "dose_as_pct_of_mde": (round(100.0 * dose / m, 1) if m else None),
        "arithmetic": "MDE = z x sd / sqrt(n)",
    }
    others = spec.get("already_priced") or []
    clash = [o for o in others if o.get("points") is not None and o["points"] == priced["points"]]
    out["rung_collision"] = {
        "same_price_as_an_already_priced_candidate": bool(clash),
        "with": [(c["arm"], c["points"]) for c in clash],
        "meaning": "one lookup, not two evidences -- the ladder has one bottom price per rung",
    }
    if m and dose < m:
        out["verdict"] = "NOT_FUNDED_panel_cannot_resolve_dose"
        out["rule_fired"] = 1
    elif clash:
        out["verdict"] = "NOT_FUNDED_rung_collision_no_new_information"
        out["rule_fired"] = 2
    else:
        out["verdict"] = "PRICED_AND_RESOLVABLE_report_and_ask_for_GO"
        out["rule_fired"] = 3
    out["consequence"] = ("this dose cannot be seen on the panel that prices arms"
                          if "NOT_FUNDED" in out["verdict"] else
                          "informative run -- the GO itself still belongs to the user")
    return out


# ---------------------------------------------------------------- mode: escalation

def bar_from(reference):
    """Promotion bar derived from the reference carrier's OWN CI width, never typed in."""
    if not reference or reference.get("mean") is None or not reference.get("ci90"):
        return None
    mean = reference["mean"]
    half = (reference["ci90"][1] - reference["ci90"][0]) / 2.0
    bar = round(mean - half, 4)
    return {"bar": bar, "arithmetic": "%s - %s" % (mean, round(half, 4)),
            "status": "OK" if bar > 0 else "NOT_A_LEVEL_RULER_reference_not_resolved"}


def check_escalation(spec):
    ref = spec.get("reference")
    cand = spec.get("candidate") or {}
    barc = bar_from(ref)
    if barc is None or barc["status"] != "OK":
        return {"verdict": GAP + "_bar_carrier_missing" if barc is None else barc["status"],
                "reference": ref,
                "consequence": ("the promotion bar has no carrier, so no escalation may be "
                               "requested against it" if barc is None else
                               "the reference's own CI covers zero -- it cannot set a bar")}
    mean = cand.get("mean")
    if mean is None or cand.get("sd") is None:
        return {"verdict": GAP + "_candidate_premise_missing",
                "consequence": "mean/sd of the candidate must come from a carrier"}
    better_is = cand.get("better_is")
    if better_is not in ("lower", "higher"):
        return {"verdict": "AMBIGUOUS_DIRECTION_better_is_not_declared",
                "consequence": ("refusing: without the sign convention the test inverts. Declare "
                               "which end is strength and in which direction it improves.")}
    wc = wider_ci(cand.get("ci90"), cand.get("ci90_clustered"))
    lo, hi = wc["ci"]
    bar = barc["bar"]
    magnitude = (mean <= -bar) if better_is == "lower" else (mean >= bar)
    ci_reaches = (lo <= -bar) if better_is == "lower" else (hi >= bar)
    z = spec.get("z", Z_CI90)
    n_zero = n_needed(z, cand["sd"], abs(mean)) if mean else None
    n_bar = n_needed(z, cand["sd"], bar)
    out = {
        "bar": barc,
        "sign_convention": ("candidate-better is mean<0" if better_is == "lower"
                            else "candidate-better is mean>0"),
        "ci_used": {"which": wc["which"], "ci": wc["ci"], "why": wc["why"]},
        "promotion_test": {
            "magnitude_passes_bar": magnitude,
            "abs_mean_over_bar_pct": round(100.0 * abs(mean) / bar, 2),
            "bar_sized_advantage_inside_existing_ci": ci_reaches,
        },
        "escalation_arithmetic": {
            "n_for_ci90_to_exclude_zero_at_observed_mean": n_zero,
            "n_for_a_bar_sized_effect": n_bar,
            "arithmetic": "n = (%s x sd / target)^2" % z,
            "what_more_cells_buy": ("a tighter interval around the observed mean, never a "
                                    "promotion: the mean itself would have to reach the bar"
                                    if not ci_reaches else
                                    "a real chance of resolving the bar-sized effect"),
        },
    }
    cost = spec.get("cost")
    if cost and cost.get("reference_cells"):
        n_cost = max([x for x in (n_zero, n_bar) if x], default=None)
        cpt = cost.get("cells_per_trajectory") or 1
        out["machine_cost_if_it_could_help"] = {
            "s_per_cell": round(cost.get("reference_elapsed_s", 0) / cost["reference_cells"], 2),
            "n_costed_for": n_cost,
            "n_kind": "the larger of n_for_zero / n_for_bar -- quoting the small one understates the ask",
            "cells_per_trajectory": cpt,
            "idle_hours_for_the_n_above": (
                round(cost.get("reference_elapsed_s", 0) * n_cost * cpt / cost["reference_cells"]
                      / 3600.0, 1) if n_cost else None),
            "linear_scaling_assumption": "cost per cell extrapolated linearly, NOT measured",
        }
    if magnitude:
        out["verdict"] = "ALREADY_AT_BAR_no_escalation_needed"
    elif ci_reaches:
        out["verdict"] = "ESCALATION_TESTABLE_more_n_may_resolve"
    else:
        out["verdict"] = "PROMOTION_RULED_OUT_AT_EXISTING_N_bar_outside_ci_and_mean_far_below_bar"
        out["consequence"] = ("withdraw the machine-time GO: more cells cannot cross this bar. "
                             "The verdict removes a request for sim time, it does not add one.")
    return out


MODES = {"additivity": check_additivity, "pricing": check_pricing, "escalation": check_escalation}


def run(spec):
    mode = spec.get("mode")
    if mode not in MODES:
        return {"verdict": "AMBIGUOUS_mode_not_declared", "mode": mode,
                "known": sorted(MODES)}
    out = {"question": spec.get("question"), "mode": mode,
           "read_only": True, "kaggle_writes": 0, "sim_machine_minutes": 0,
           "z_declared": spec.get("z", Z_POWER if mode != "escalation" else Z_CI90)}
    out.update(MODES[mode](spec))
    return out


# ---------------------------------------------------------------- fixtures (no disk)

def _spec_add(**kw):
    s = {
        "mode": "additivity", "question": "fixture: joint arm of two measured legs",
        "gap": 2265.21,
        "legs": [
            {"arm": "Q", "mean_delta": -6397.1, "currency": "ABS bank USD/paired-game",
             "n": 30, "sd": 15020.0, "se": 2742.3,
             "escalation": {"mean": 0.814, "resolved": True, "better_is": "lower"}},
            {"arm": "L", "mean_delta": -696.9, "currency": "ABS bank USD/paired-game",
             "n": 30, "sd": 12862.2, "se": 2348.3},
        ],
        "target": {"kind": "best_priced_other_candidate", "dose": 2745.1},
        "interactions_measured": [{"arm": "f", "interaction": 6.0},
                                  {"arm": "l", "interaction": -2256.7}],
        "rungs": [{"dose": 5000.0, "pp": 6.986, "points": 575.5, "rate_kind": "marginal"},
                  {"dose": 2000.0, "pp": 2.395, "points": 197.3, "rate_kind": "marginal"},
                  {"dose": 1000.0, "pp": 0.998, "points": 82.2, "rate_kind": "marginal"}],
    }
    s.update(kw)
    return s


def _spec_price(**kw):
    s = _spec_add()
    s["mode"] = "pricing"
    s["candidate"] = {"arm": "carrot", "dose": 1747.7}
    s["panel"] = {"n": 30, "sd": 15020.0}
    s["already_priced"] = [{"arm": "i13b", "points": 197.3}]
    s.update(kw)
    return s


def _spec_esc(**kw):
    s = {
        "mode": "escalation", "question": "fixture: does more n ever promote cand_W",
        "reference": {"mean": 2.300, "ci90": [1.839, 2.761]},
        "candidate": {"arm": "W", "mean": -0.0215, "sd": 0.6285,
                      "ci90": [-0.176, 0.141], "ci90_clustered": [-0.208, 0.167],
                      "better_is": "lower"},
        "cost": {"reference_elapsed_s": 195.8, "reference_cells": 30, "cells_per_trajectory": 5.2},
    }
    s.update(kw)
    return s


def selftest():
    C = []

    def one(cid, got, want, detail=""):
        C.append([cid, want, got is True or got == want, detail if got == want else str(got)])
        return got is True or got == want

    b = bar_from(_spec_esc()["reference"])
    one("bar_is_derived_from_reference_ci", b["bar"], 1.839, "2.300 - 0.461")
    one("bar_refuses_unresolved_reference",
        bar_from({"mean": 0.3, "ci90": [-0.1, 0.7]})["status"],
        "NOT_A_LEVEL_RULER_reference_not_resolved")
    one("bar_missing_carrier_is_none", bar_from(None), None)

    one("escalation_ruled_out_at_existing_n",
        check_escalation(_spec_esc())["verdict"],
        "PROMOTION_RULED_OUT_AT_EXISTING_N_bar_outside_ci_and_mean_far_below_bar")
    e = check_escalation(_spec_esc())
    one("escalation_wider_ci_is_the_clustered_one", e["ci_used"]["which"], "clustered")
    # Both numbers below are read off the WES-1 carrier, not recomputed by hand:
    # n_needed_if_true_effect_were_the_bar = 1 and
    # n_trajectories_needed_for_ci90_to_exclude_zero = 2313.
    one("escalation_n_for_bar_matches_the_carrier",
        e["escalation_arithmetic"]["n_for_a_bar_sized_effect"], 1)
    one("escalation_n_for_zero_matches_the_carrier",
        e["escalation_arithmetic"]["n_for_ci90_to_exclude_zero_at_observed_mean"], 2313)
    # WES-1 carried idle_hours 21.8 h = 195.8 s x (2313 trajectories x 5.2 cells) / 30 cells.
    # The cost must be quoted for the BINDING n, not the flattering one.
    one("escalation_idle_hours_match_the_carrier",
        e["machine_cost_if_it_could_help"]["idle_hours_for_the_n_above"], 21.8)
    one("escalation_costs_the_binding_n", e["machine_cost_if_it_could_help"]["n_costed_for"], 2313)
    one("escalation_withdraws_the_go", e["consequence"].startswith("withdraw the machine-time GO"), True)
    strong = _spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-3.0))
    one("escalation_already_at_bar_when_mean_crosses",
        check_escalation(strong)["verdict"], "ALREADY_AT_BAR_no_escalation_needed")
    reach = _spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-0.3,
                                     ci90_clustered=[-2.0, 0.5]))
    one("escalation_testable_when_bar_sits_inside_ci",
        check_escalation(reach)["verdict"], "ESCALATION_TESTABLE_more_n_may_resolve")
    lower = check_escalation(_spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-3.0,
                                                      better_is="lower")))
    higher = check_escalation(_spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-3.0,
                                                       better_is="higher")))
    one("escalation_declared_sign_drives_the_test",
        [lower["verdict"], higher["verdict"]],
        ["ALREADY_AT_BAR_no_escalation_needed",
         "PROMOTION_RULED_OUT_AT_EXISTING_N_bar_outside_ci_and_mean_far_below_bar"])
    one("escalation_prints_the_sign_it_used", lower["sign_convention"], "candidate-better is mean<0")
    undeclared = _spec_esc(candidate=dict(_spec_esc()["candidate"], better_is=None))
    one("escalation_ambiguous_direction_refuses",
        check_escalation(undeclared)["verdict"], "AMBIGUOUS_DIRECTION_better_is_not_declared")
    one("escalation_no_bar_carrier_is_a_gap",
        check_escalation({"mode": "escalation", "candidate": {"mean": 1, "sd": 1,
                                                              "better_is": "lower"}})["verdict"],
        GAP + "_bar_carrier_missing")

    a = check_additivity(_spec_add())
    one("additivity_fires_the_worse_leg_rule", a["verdict"],
        "NOT_FUNDED_leg_resolved_worse_on_its_own_ruler")
    one("additivity_sum_is_the_sum", a["additive_prediction"], -7094.0)
    one("additivity_se_band_pessimistic_end", a["se_band"]["used_for_decisions"], "rho_plus1")
    one("additivity_ratio_over_largest_positive",
        a["interaction_prior_from_carriers"]["ratio_needed_over_largest_positive"], 1182.33)
    one("additivity_floor_is_a_quarter_of_the_gap",
        a["detectability_floor_in_decision_units"]["pct_of_gap"], 25.41)
    one("additivity_panel_cannot_resolve_interaction",
        a["conditions"]["interaction_testable_on_the_existing_panel"], False)
    bad_cur = _spec_add(legs=[dict(_spec_add()["legs"][0]),
                              dict(_spec_add()["legs"][1], currency="REL me-rival pp")])
    one("additivity_two_currencies_do_not_add", check_additivity(bad_cur)["verdict"],
        "CURRENCY_MISMATCH_currencies")
    one("additivity_missing_leg_is_a_gap",
        check_additivity(_spec_add(legs=[_spec_add()["legs"][0]]))["verdict"],
        GAP + "_leg_premise_missing")
    good = _spec_add(legs=[
        dict(_spec_add()["legs"][0], mean_delta=9000.0, n=300000, sd=150.0, se=1.0,
             escalation={"mean": -0.1, "resolved": True, "better_is": "lower"}),
        dict(_spec_add()["legs"][1], mean_delta=4000.0, n=300000, sd=150.0, se=1.0)])
    one("additivity_FUNDED_branch_is_reachable", check_additivity(good)["verdict"],
        "ADDITIVE_AND_FUNDED_worth_a_run")
    subadd = _spec_add(legs=[dict(_spec_add()["legs"][0],
                                  escalation={"mean": -0.1, "resolved": True, "better_is": "lower"}),
                             _spec_add()["legs"][1]])
    one("additivity_negative_sum_is_subadditive", check_additivity(subadd)["verdict"],
        "SUBADDITIVE_sum_of_legs_is_negative")
    no_prior = check_additivity(_spec_add(
        legs=[dict(_spec_add()["legs"][0], mean_delta=100.0,
                   escalation={"mean": -0.1, "resolved": True, "better_is": "lower"}),
              dict(_spec_add()["legs"][1], mean_delta=10.0)],
        interactions_measured=[]))
    one("additivity_no_carried_prior_is_not_invented",
        no_prior["interaction_prior_from_carriers"]["largest_positive"], None)

    p = check_pricing(_spec_price())
    one("pricing_net_dose_lands_on_the_1000_rung", p["priced"]["rung"], 1000.0)
    one("pricing_pct_of_gap", p["priced"]["pct_of_gap"], 3.63)
    one("pricing_dose_below_panel_mde_is_not_funded", p["verdict"],
        "NOT_FUNDED_panel_cannot_resolve_dose")
    one("pricing_dose_is_a_fraction_of_mde", p["panel_resolution"]["dose_as_pct_of_mde"], 22.7)
    one("pricing_rung_collision_is_one_lookup",
        check_pricing(_spec_price(panel={}))["rung_collision"]
        ["same_price_as_an_already_priced_candidate"], False)
    one("pricing_below_floor_is_not_zero",
        check_pricing(_spec_price(candidate={"arm": "x", "dose": 10.0}))["verdict"],
        "NOT_PRICABLE_BELOW_LOWEST_RUNG")
    one("pricing_above_top_is_not_extrapolated",
        check_pricing(_spec_price(candidate={"arm": "x", "dose": 9e6}))["priced"]["note"],
        "NOT_EXTRAPOLABLE_above_top_rung")
    avg = _spec_price(rungs=[{"dose": 1000.0, "pp": 0.998, "points": 82.2, "rate_kind": "average"}])
    one("pricing_average_rate_is_not_marginal",
        check_pricing(avg)["verdict"], "NOT_PRICABLE_AVERAGE_NOT_MARGINAL_refused")
    one("pricing_missing_dose_is_a_gap",
        check_pricing(_spec_price(candidate={"arm": "x"}))["verdict"], GAP + "_price_missing")

    one("mode_must_be_declared", run({"mode": None})["verdict"], "AMBIGUOUS_mode_not_declared")
    one("every_mode_declares_zero_machine_time",
        [run(_spec_add())["sim_machine_minutes"], run(_spec_price())["sim_machine_minutes"],
         run(_spec_esc())["sim_machine_minutes"], run(_spec_add())["read_only"],
         run(_spec_esc())["kaggle_writes"]], [0, 0, 0, True, 0])
    one("a_gap_verdict_never_carries_arithmetic",
        "power" in check_additivity(_spec_add(legs=[{"arm": "Q"}])), False)
    return C


def prove_red():
    """Each fault is a mutation that MUST change the verdict. A mutation that changes
    nothing means the criterion it tests is decorative."""
    caught, escaped = [], []

    def chk(name, cond):
        (caught if cond else escaped).append(("PROVE_RED_" if cond else "ESCAPED_") + name)

    chk("two_currencies_do_not_add",
        check_additivity(bad := _spec_add(legs=[_spec_add()["legs"][0],
                                               dict(_spec_add()["legs"][1],
                                                    currency="REL me-rival pp")]))["verdict"]
        == "CURRENCY_MISMATCH_currencies")
    chk("sign_direction_matters",
        check_escalation(_spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-3.0,
                                                  better_is="lower")))["verdict"]
        != check_escalation(_spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-3.0,
                                                     better_is="higher")))["verdict"])
    chk("missing_leg_stays_an_instrument_gap",
        check_additivity(_spec_add(legs=[{"arm": "Q"}]))["verdict"].startswith(GAP))
    chk("interaction_prior_must_come_from_carriers",
        check_additivity(_spec_add(interactions_measured=[]))
        ["interaction_prior_from_carriers"]["largest_positive"] is None)
    chk("ladder_must_floor_not_interpolate",
        check_pricing(_spec_price(candidate={"arm": "x", "dose": 1999.0}))["priced"]["rung"] == 1000.0)
    chk("average_rate_is_not_the_marginal_rate",
        check_pricing(_spec_price(
            rungs=[{"dose": 1000.0, "pp": 0.998, "points": 82.2, "rate_kind": "average"}]))["verdict"]
        == "NOT_PRICABLE_AVERAGE_NOT_MARGINAL_refused")
    chk("wider_ci_must_be_the_clustered_one",
        wider_ci([-0.176, 0.141], [-0.05, 0.02])["which"] == "naive")
    near = _spec_esc(candidate=dict(_spec_esc()["candidate"], mean=-0.3,
                                    ci90_clustered=[-2.0, 0.5]))
    chk("bar_value_is_load_bearing",
        check_escalation(near)["verdict"] == "ESCALATION_TESTABLE_more_n_may_resolve"
        and check_escalation(dict(near, reference={"mean": 0.2, "ci90": [0.1, 0.3]}))["verdict"]
        == "ALREADY_AT_BAR_no_escalation_needed")
    chk("denominator_gap_is_load_bearing",
        check_pricing(_spec_price(gap=900.0))["priced"]["pct_of_gap"]
        != check_pricing(_spec_price())["priced"]["pct_of_gap"])
    chk("rung_collision_refuses_double_evidence",
        check_pricing(_spec_price(panel={"n": 1, "sd": 1.0}, candidate={"arm": "x", "dose": 2100.0}))
        ["verdict"] == "NOT_FUNDED_rung_collision_no_new_information")
    chk("n_is_recomputed_not_carried",
        check_escalation(_spec_esc(candidate=dict(_spec_esc()["candidate"], sd=6.285)))
        ["escalation_arithmetic"]["n_for_a_bar_sized_effect"]
        != check_escalation(_spec_esc())["escalation_arithmetic"]["n_for_a_bar_sized_effect"])
    chk("the_FUNDED_branch_is_reachable",
        check_additivity(good := _spec_add(legs=[
            dict(_spec_add()["legs"][0], mean_delta=9000.0, n=300000, sd=150.0, se=1.0,
                 escalation={"mean": -0.1, "resolved": True, "better_is": "lower"}),
            dict(_spec_add()["legs"][1], mean_delta=4000.0, n=300000, sd=150.0, se=1.0)]))
        ["verdict"] == "ADDITIVE_AND_FUNDED_worth_a_run")
    return {"prove_red_caught": caught, "prove_red_escaped": escaped,
            "note": "an escaped line means the gate is decorative -- fix the gate, do not delete the line"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input")
    ap.add_argument("--selftest-only", action="store_true")
    ap.add_argument("--prove-red", action="store_true")
    a = ap.parse_args()

    if a.selftest_only:
        C = selftest()
        red = [c for c in C if not c[2]]
        print(json.dumps({"self_test": {"n": len(C), "all_bool": not red, "red": red},
                          "rc": 0 if not red else 1}, ensure_ascii=False, indent=1))
        return 0 if not red else 1
    if a.prove_red:
        r = prove_red()
        print(json.dumps(dict(r, rc=0 if not r["prove_red_escaped"] else 2), ensure_ascii=False, indent=1))
        return 0 if not r["prove_red_escaped"] else 2
    if not a.input:
        print(json.dumps({"verdict": "NO_INPUT", "usage": "pass --input spec.json"}))
        return 3
    try:
        with open(a.input, "r", encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, ValueError) as exc:
        print(json.dumps({"verdict": GAP + "_input_unreadable", "input": a.input,
                          "why": type(exc).__name__ + ": " + str(exc)[:160],
                          "consequence": "no arithmetic performed -- the spec is the substrate; "
                                         "fix the path or the JSON, do not retype the numbers"},
                         ensure_ascii=False, indent=1))
        return 3
    out = run(spec)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if "verdict" in out and not out["verdict"].startswith(GAP) \
        and "AMBIGUOUS" not in out["verdict"] else 3


if __name__ == "__main__":
    sys.exit(main())
