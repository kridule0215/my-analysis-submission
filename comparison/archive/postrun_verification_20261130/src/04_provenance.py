#!/usr/bin/env python3
"""Phase 4: package and recorded AI-model provenance.

Separates what a run *declares* from what can be verified from metadata.
"""
from __future__ import annotations

import json

import pandas as pd

from common import RUNS, artifact, read_json, write_csv

PACKAGE_KEYS = ["python", "platform", "pandas", "numpy", "scipy", "scikit_learn", "sklearn"]


def guided_env() -> dict:
    return read_json(artifact("guided", "environment"))["package_versions"]


def autonomous_env() -> dict:
    df = pd.read_csv(artifact("autonomous", "environment"))
    return {str(k): str(v) for k, v in zip(df["item"], df["value"])}


def fresh_env() -> dict:
    return json.loads(artifact("fresh", "environment").read_text(encoding="utf-8"))


def pick(env: dict, *names: str) -> str:
    for name in names:
        for key in env:
            if key.lower().replace("-", "_") == name.lower().replace("-", "_"):
                return str(env[key])
    return "not recorded"


def main() -> None:
    envs = {"guided": guided_env(), "autonomous": autonomous_env(), "fresh": fresh_env()}
    inputs = pd.read_csv(RUNS["guided"]["project"].parent / "my-analysis-comparison/results/comparison/input_hashes.csv")
    inputs = inputs.set_index("run")

    rows = []

    def add(item: str, values: dict[str, str], evidence: str, sources: dict[str, str]) -> None:
        rows.append({
            "item": item,
            "guided": values.get("guided", ""),
            "autonomous": values.get("autonomous", ""),
            "fresh": values.get("fresh", ""),
            "evidence_class": evidence,
            "guided_source": sources.get("guided", ""),
            "autonomous_source": sources.get("autonomous", ""),
            "fresh_source": sources.get("fresh", ""),
        })

    pkg_sources = {
        "guided": "results/execution/guided/cv/environment.json",
        "autonomous": "results/execution/autonomous/audit/environment.csv",
        "fresh": "results/execution/fresh_session/model_log/environment.txt",
    }
    for label, *names in [
        ("Python version", "python"),
        ("Platform", "platform"),
        ("pandas version", "pandas"),
        ("NumPy version", "numpy"),
        ("SciPy version", "scipy"),
        ("scikit-learn version", "scikit_learn", "sklearn"),
    ]:
        add(
            label,
            {r: pick(envs[r], *names) for r in envs},
            "metadata",
            pkg_sources,
        )

    add(
        "Declared AI assistant name",
        {
            "guided": "Big Pickle (later-stage logs only)",
            "autonomous": "DeepSeek V4.1 Flash Free",
            "fresh": "DeepSeek V4.1 Flash Free",
        },
        "declared",
        {
            "guided": "results/execution/guided/sensitivity/summary.json provenance.ai_assistant",
            "autonomous": "results/execution/autonomous/agent_log/model_calls.md",
            "fresh": "results/execution/fresh_session/model_log/agent_calls.jsonl",
        },
    )
    add(
        "Declared provider / model ID",
        {
            "guided": "opencode / big-pickle",
            "autonomous": "opencode / deepseek-v4.1-flash-free",
            "fresh": "opencode / deepseek-v4.1-flash-free",
        },
        "declared",
        {
            "guided": "results/execution/guided/sensitivity/summary.json",
            "autonomous": "results/execution/autonomous/run_manifest.json",
            "fresh": "results/execution/fresh_session/model_log/agent_calls.jsonl",
        },
    )
    add(
        "AI assistant version / build",
        {"guided": "not available in this session", "autonomous": "not recorded", "fresh": "not recorded"},
        "declared",
        {
            "guided": "results/execution/guided/sensitivity/summary.json",
            "autonomous": "results/execution/autonomous/agent_log/model_calls.md",
            "fresh": "results/execution/fresh_session/model_log/agent_calls.jsonl",
        },
    )
    add(
        "Historical per-message AI attribution verified",
        {
            "guided": "No; selector history unverified. Initial screenshot showed GLM-5.3-Flash Free and the selector later reverted to Big Pickle.",
            "autonomous": "Harness session metadata only; no independent build metadata",
            "fresh": "Harness session metadata only; no independent build metadata",
        },
        "declared",
        {
            "guided": "mistakes.md section 11",
            "autonomous": "results/execution/autonomous/agent_log/model_calls.md",
            "fresh": "results/execution/fresh_session/model_log/agent_calls.jsonl",
        },
    )
    add(
        "Full prompt texts preserved",
        {"guided": "No; stage summaries only", "autonomous": "Yes; agent_log/prompts/01 and 02", "fresh": "No; prompt summaries in agent_calls.jsonl"},
        "metadata",
        {
            "guided": "results/execution/guided/**/model_call_log.md",
            "autonomous": "results/execution/autonomous/agent_log/prompts/",
            "fresh": "results/execution/fresh_session/model_log/agent_calls.jsonl",
        },
    )
    add(
        "Model-call log present",
        {"guided": "Yes, per stage", "autonomous": "Yes", "fresh": "Yes"},
        "metadata",
        {
            "guided": "results/execution/guided/cv/model_call_log.md",
            "autonomous": "results/execution/autonomous/agent_log/model_calls.md",
            "fresh": "results/execution/fresh_session/model_log/agent_calls.jsonl",
        },
    )
    add(
        "Bootstrap seed",
        {r: "20261206" for r in envs},
        "declared",
        {
            "guided": "results/execution/guided/uncertainty/bootstrap_summary.json",
            "autonomous": "results/execution/autonomous/uncertainty/bootstrap_settings.json",
            "fresh": "results/execution/fresh_session/model_log/seeds.csv",
        },
    )
    add(
        "Randomness in model fitting",
        {r: "None declared; GroupKFold without shuffle and deterministic lbfgs" for r in envs},
        "declared",
        {
            "guided": "results/execution/guided/cv/environment.json",
            "autonomous": "results/execution/autonomous/metrics/model_spec.json",
            "fresh": "results/execution/fresh_session/model_log/seeds.csv",
        },
    )
    add(
        "Raw input SHA-256",
        {r: inputs.loc[r, "raw_sha256"] for r in envs},
        "metadata",
        {r: str(RUNS[r]["raw"]) for r in envs},
    )
    add(
        "plan.md SHA-256",
        {r: inputs.loc[r, "plan_sha256"] for r in envs},
        "metadata",
        {r: str(RUNS[r]["project"] / "plan.md") for r in envs},
    )
    add(
        "AGENTS.md SHA-256",
        {r: inputs.loc[r, "agents_sha256"] for r in envs},
        "metadata",
        {r: str(RUNS[r]["project"] / "AGENTS.md") for r in envs},
    )

    df = pd.DataFrame(rows)
    write_csv(df, "provenance.csv")

    # Compact package comparison for the report.
    pkg = df[df["item"].isin(["Python version", "Platform", "pandas version", "NumPy version", "SciPy version", "scikit-learn version"])]
    print(pkg[["item", "guided", "autonomous", "fresh"]].to_string(index=False))
    print(f"\nWrote provenance.csv ({len(df)} rows)")


if __name__ == "__main__":
    main()
