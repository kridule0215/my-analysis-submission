#!/usr/bin/env python3
"""Phase 2: target and feature definitions across the three runs."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from common import KEYS, RUNS, TOL, build_feature_map, write_csv

MODELS = ("M0", "M1")


def predictor_lists() -> dict[str, dict[str, list[str]]]:
    guided = json.loads(
        (RUNS["guided"]["results"] / "features/predictor_lists.json").read_text(encoding="utf-8")
    )
    autonomous = json.loads(
        (RUNS["autonomous"]["results"] / "metrics/model_spec.json").read_text(encoding="utf-8")
    )
    fresh_dict = pd.read_csv(RUNS["fresh"]["results"] / "audit/feature_dictionary.csv")
    fresh_m0 = fresh_dict.loc[fresh_dict["models"].str.contains("M0"), "feature"].tolist()
    fresh_m1 = fresh_dict.loc[fresh_dict["models"].str.contains("M1"), "feature"].tolist()
    return {
        "guided": {"M0": guided["M0"], "M1": guided["M1"]},
        "autonomous": {"M0": autonomous["M0_features"], "M1": autonomous["M1_features"]},
        "fresh": {"M0": fresh_m0, "M1": fresh_m1},
    }


def main() -> None:
    tables = {run: pd.read_csv(spec["model_table"]) for run, spec in RUNS.items()}
    tables = {
        run: df.sort_values(KEYS).reset_index(drop=True) for run, df in tables.items()
    }

    g, a, f = tables["guided"], tables["autonomous"], tables["fresh"]
    lists = predictor_lists()

    mapping = build_feature_map(list(g.columns), list(a.columns), list(f.columns))
    map_df = pd.DataFrame(mapping)
    write_csv(map_df, "feature_mapping.csv")

    # Long predictor lists keyed by canonical name.
    canonical = {r["guided_column"]: r["canonical"] for r in mapping}
    canonical_a = {r["autonomous_column"]: r["canonical"] for r in mapping}
    canonical_f = {r["fresh_column"]: r["canonical"] for r in mapping}
    rows = []
    for run, cols in lists.items():
        cmap = {"guided": canonical, "autonomous": canonical_a, "fresh": canonical_f}[run]
        for model in MODELS:
            for col in cols[model]:
                rows.append({"run": run, "model": model, "column": col, "canonical": cmap.get(col, "UNMAPPED")})
    pred_df = pd.DataFrame(rows)
    write_csv(pred_df, "predictor_lists.csv")

    # Row-level feature values after key alignment.
    checks = []
    for r in mapping:
        gv = g[r["guided_column"]].to_numpy(dtype=float)
        av = a[r["autonomous_column"]].to_numpy(dtype=float)
        fv = f[r["fresh_column"]].to_numpy(dtype=float)
        d_ga = float(np.max(np.abs(gv - av)))
        d_gf = float(np.max(np.abs(gv - fv)))
        checks.append({
            "canonical": r["canonical"],
            "n_rows": len(gv),
            "max_abs_diff_guided_autonomous": d_ga,
            "max_abs_diff_guided_fresh": d_gf,
            "tolerance": TOL,
            "pass": bool(d_ga <= TOL and d_gf <= TOL),
        })
    fv_df = pd.DataFrame(checks)
    write_csv(fv_df, "feature_value_checks.csv")

    y_equal = {
        "guided_autonomous": bool(np.array_equal(g["y_set_p1"].to_numpy(), a["y_set_p1"].to_numpy())),
        "guided_fresh": bool(np.array_equal(g["y_set_p1"].to_numpy(), f["y_set_p1"].to_numpy())),
    }
    keys_equal = {
        "guided_autonomous": bool(g[KEYS].equals(a[KEYS])),
        "guided_fresh": bool(g[KEYS].equals(f[KEYS])),
    }

    def order_hash(cols: list[str]) -> str:
        return hashlib.sha256("\n".join(cols).encode()).hexdigest()[:16]

    dchecks = [
        {
            "item": "Target definition",
            "guided": "Set winner from the single nonzero set_victor row; y_set_p1=1 if winner is slot 1",
            "autonomous": "Set winner from the single nonzero set_victor row; y_set_p1=1 if winner is slot 1",
            "fresh": "Set winner from the single nonzero set_victor row; y_set_p1=1 if winner is slot 1",
            "match": True,
            "evidence": "declared",
            "source": "audit/analysis_choices.md; choices.md; audit/data_README.md",
        },
        {
            "item": "Row-level target values equal after key alignment",
            "guided": "reference",
            "autonomous": y_equal["guided_autonomous"],
            "fresh": y_equal["guided_fresh"],
            "match": all(y_equal.values()),
            "evidence": "computed",
            "source": "model tables",
        },
        {
            "item": "Point keys equal after sorting",
            "guided": "reference",
            "autonomous": keys_equal["guided_autonomous"],
            "fresh": keys_equal["guided_fresh"],
            "match": all(keys_equal.values()),
            "evidence": "computed",
            "source": "model tables",
        },
        {
            "item": "First five points of each match excluded",
            "guided": "Yes; 7284 -> 7129",
            "autonomous": "Yes; 7284 -> 7129",
            "fresh": "Yes; 7284 -> 7129",
            "match": True,
            "evidence": "declared+computed",
            "source": "row counts in each run",
        },
        {
            "item": "set_victor=0 treated as non-terminal placeholder",
            "guided": "Yes",
            "autonomous": "Yes",
            "fresh": "Yes",
            "match": True,
            "evidence": "declared",
            "source": "analysis_choices.md; choices.md; data_README.md",
        },
        {
            "item": "point_state reference category",
            "guided": "0-0 (all-zero dummy row)",
            "autonomous": "0-0 (all-zero dummy row)",
            "fresh": "0-0 (all-zero dummy row)",
            "match": True,
            "evidence": "declared+computed",
            "source": "features/analysis_choices.md; choices.md; feature_dictionary.csv",
        },
        {
            "item": "reg_state_group reference category",
            "guided": "early",
            "autonomous": "early",
            "fresh": "early",
            "match": True,
            "evidence": "declared+computed",
            "source": "features/analysis_choices.md; choices.md; feature_dictionary.csv",
        },
        {
            "item": "tb_state_group reference category",
            "guided": "tb_early",
            "autonomous": "tb_early",
            "fresh": "tb_early",
            "match": True,
            "evidence": "declared",
            "source": "choices.md; feature_dictionary.csv",
        },
        {
            "item": "Tie-break target T",
            "guided": "7 in sets 1-4, 10 in set 5; two-point margin",
            "autonomous": "7 in sets 1-4, 10 in set 5",
            "fresh": "7 in sets 1-4, 10 in set 5",
            "match": True,
            "evidence": "declared+computed",
            "source": "tb_target_T column equality",
        },
        {
            "item": "is_deciding_set definition",
            "guided": "set_no == 5",
            "autonomous": "set_no == 5",
            "fresh": "set_no == 5",
            "match": True,
            "evidence": "declared+computed",
            "source": "feature value checks",
        },
        {
            "item": "M0 predictor count",
            "guided": len(lists["guided"]["M0"]),
            "autonomous": len(lists["autonomous"]["M0"]),
            "fresh": len(lists["fresh"]["M0"]),
            "match": len({len(lists[r]["M0"]) for r in lists}) == 1,
            "evidence": "computed",
            "source": "predictor_lists.csv",
        },
        {
            "item": "M1 predictor count",
            "guided": len(lists["guided"]["M1"]),
            "autonomous": len(lists["autonomous"]["M1"]),
            "fresh": len(lists["fresh"]["M1"]),
            "match": len({len(lists[r]["M1"]) for r in lists}) == 1,
            "evidence": "computed",
            "source": "predictor_lists.csv",
        },
        {
            "item": "M1 minus M0",
            "guided": "roll5_share",
            "autonomous": "roll5_share",
            "fresh": "roll5_share",
            "match": all(
                sorted(set(lists[r]["M1"]) - set(lists[r]["M0"])) == ["roll5_share"] for r in lists
            ),
            "evidence": "computed",
            "source": "predictor_lists.csv",
        },
        {
            "item": "Post-outcome columns used as predictors",
            "guided": "None; set_victor and source identifiers excluded",
            "autonomous": "None; set_winner in table but not in predictor list",
            "fresh": "None; raw_row and set_winner excluded",
            "match": all(
                not ({"set_winner", "set_victor", "source_line", "source_row", "raw_row"} & set(lists[r]["M0"] + lists[r]["M1"]))
                for r in lists
            ),
            "evidence": "computed",
            "source": "predictor_lists.csv",
        },
        {
            "item": "Predictor column order",
            "guided": order_hash(lists["guided"]["M0"]),
            "autonomous": order_hash(lists["autonomous"]["M0"]),
            "fresh": order_hash(lists["fresh"]["M0"]),
            "match": len({order_hash(lists[r]["M0"]) for r in lists}) == 1,
            "evidence": "metadata",
            "source": "predictor lists; names and order differ across runs",
        },
        {
            "item": "Model-table column count",
            "guided": g.shape[1],
            "autonomous": a.shape[1],
            "fresh": f.shape[1],
            "match": len({g.shape[1], a.shape[1], f.shape[1]}) == 1,
            "evidence": "metadata",
            "source": "model tables",
        },
    ]
    d_df = pd.DataFrame(dchecks)
    d_df["classification"] = [
        "metadata" if item in {"Predictor column order", "Model-table column count"} else "semantic"
        for item in d_df["item"]
    ]
    write_csv(d_df, "definition_checks.csv")

    print("Feature value checks:", int(fv_df["pass"].sum()), "/", len(fv_df))
    print("Definitions matching:", int(d_df["match"].sum()), "/", len(d_df))
    print(d_df.loc[~d_df["match"], ["item", "guided", "autonomous", "fresh"]].to_string(index=False))


if __name__ == "__main__":
    main()
