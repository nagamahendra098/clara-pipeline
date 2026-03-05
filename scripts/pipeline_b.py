"""
pipeline_b.py — Onboarding Call → v2 Account Memo + v2 Agent Spec + Changelog

Usage:
    python -m scripts.pipeline_b --transcript sample_data/onboarding/ACC-001_onboarding.txt
    python -m scripts.pipeline_b --transcript sample_data/onboarding/ACC-001_onboarding.txt --account-id ACC-001
"""

import argparse
import os
import copy
from dotenv import load_dotenv

from scripts.extractor import extract_from_onboarding
from scripts.prompt_generator import build_agent_spec
from scripts.utils import (
    load_text, load_json, save_json,
    derive_account_id, v1_dir, v2_dir, now_iso
)

load_dotenv()


# ──────────────────────────────────────────────
# Deep merge + changelog helpers
# ──────────────────────────────────────────────

def _deep_merge(base: dict, patch: dict) -> tuple[dict, list]:
    """
    Recursively merge patch into base.
    - Lists are REPLACED (not appended) when onboarding provides them.
    - Nulls in patch do NOT overwrite existing values.
    Returns (merged_dict, list_of_changes).
    """
    merged = copy.deepcopy(base)
    changes = []

    for key, new_val in patch.items():
        if key in ("account_id", "version", "extracted_at", "source"):
            continue  # envelope fields — handled separately

        old_val = base.get(key)

        if new_val is None or new_val == [] or new_val == {}:
            # Patch provides nothing — keep existing
            continue

        if isinstance(new_val, dict) and isinstance(old_val, dict):
            sub_merged, sub_changes = _deep_merge(old_val, new_val)
            merged[key] = sub_merged
            changes.extend([f"{key}.{c}" for c in sub_changes])
        elif new_val != old_val:
            merged[key] = new_val
            changes.append(
                f"'{key}': {_fmt(old_val)} → {_fmt(new_val)}"
            )

    return merged, changes


def _fmt(val) -> str:
    if val is None:
        return "null"
    if isinstance(val, list):
        return f"[{len(val)} item(s)]"
    s = str(val)
    return s[:80] + "…" if len(s) > 80 else s


def build_changelog(account_id: str, changes: list, v1_memo: dict, v2_memo: dict) -> dict:
    return {
        "account_id": account_id,
        "from_version": "v1",
        "to_version": "v2",
        "updated_at": now_iso(),
        "change_count": len(changes),
        "changes": changes,
        "questions_resolved": [
            q for q in v1_memo.get("questions_or_unknowns", [])
            if q not in v2_memo.get("questions_or_unknowns", [])
        ],
        "questions_remaining": v2_memo.get("questions_or_unknowns", []),
    }


# ──────────────────────────────────────────────
# Main pipeline
# ──────────────────────────────────────────────

def run(transcript_path: str, account_id: str = None, output_root: str = None) -> dict:
    output_root = output_root or os.getenv("OUTPUT_DIR", "./outputs/accounts")

    if not account_id:
        account_id = derive_account_id(transcript_path)
    print(f"\n[Pipeline B] Processing: {transcript_path} → {account_id}")

    # 1. Load existing v1 memo (must exist)
    v1_memo_path = os.path.join(v1_dir(output_root, account_id), "account_memo.json")
    if not os.path.exists(v1_memo_path):
        raise FileNotFoundError(
            f"v1 memo not found for {account_id}. Run Pipeline A first.\n"
            f"Expected: {v1_memo_path}"
        )
    v1_memo = load_json(v1_memo_path)
    print(f"  Loaded v1 memo from: {v1_memo_path}")

    # 2. Load and extract onboarding transcript
    transcript = load_text(transcript_path)
    onboarding_patch = extract_from_onboarding(transcript, account_id)

    # 3. Merge v1 + onboarding patch → v2
    v2_memo, changes = _deep_merge(v1_memo, onboarding_patch)
    v2_memo["account_id"] = account_id
    v2_memo["version"] = "v2"
    v2_memo["extracted_at"] = now_iso()
    v2_memo["source"] = "demo_call + onboarding_call"

    # 4. Build v2 agent spec
    v2_spec = build_agent_spec(v2_memo, version="v2")

    # 5. Build changelog
    changelog = build_changelog(account_id, changes, v1_memo, v2_memo)

    # 6. Save outputs
    out_dir = v2_dir(output_root, account_id)
    memo_path = os.path.join(out_dir, "account_memo.json")
    spec_path = os.path.join(out_dir, "agent_spec.json")
    changelog_path = os.path.join(out_dir, "changelog.json")

    save_json(v2_memo, memo_path)
    save_json(v2_spec, spec_path)
    save_json(changelog, changelog_path)

    # 7. Report
    print(f"\n  📋 {len(changes)} field(s) updated:")
    for c in changes:
        print(f"     • {c}")

    resolved = changelog["questions_resolved"]
    remaining = changelog["questions_remaining"]
    if resolved:
        print(f"\n  ✅ {len(resolved)} open question(s) resolved")
    if remaining:
        print(f"  ⚠  {len(remaining)} question(s) still open:")
        for q in remaining:
            print(f"     • {q}")

    print(f"\n  ✅ Pipeline B complete for {account_id}")
    return {
        "account_id": account_id,
        "version": "v2",
        "memo_path": memo_path,
        "spec_path": spec_path,
        "changelog_path": changelog_path,
        "changes_made": len(changes),
        "questions_remaining": len(remaining),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline B: Onboarding → v2 Agent")
    parser.add_argument("--transcript", required=True, help="Path to onboarding transcript file")
    parser.add_argument("--account-id", help="Override account ID (optional)")
    parser.add_argument("--output-dir", help="Override output directory (optional)")
    args = parser.parse_args()
    run(args.transcript, args.account_id, args.output_dir)
