"""
pipeline_a.py — Demo Call → v1 Account Memo + v1 Agent Spec

Usage:
    python -m scripts.pipeline_a --transcript sample_data/demo/ACC-001_demo.txt
    python -m scripts.pipeline_a --transcript sample_data/demo/ACC-001_demo.txt --account-id ACC-001
"""

import argparse
import os
import sys
from dotenv import load_dotenv

from scripts.extractor import extract_from_demo
from scripts.prompt_generator import build_agent_spec
from scripts.utils import load_text, save_json, derive_account_id, v1_dir

load_dotenv()


def run(transcript_path: str, account_id: str = None, output_root: str = None) -> dict:
    """
    Process a demo call transcript and produce v1 assets.
    Returns a summary dict with paths to created files.
    """
    output_root = output_root or os.getenv("OUTPUT_DIR", "./outputs/accounts")

    # 1. Determine account ID
    if not account_id:
        account_id = derive_account_id(transcript_path)
    print(f"\n[Pipeline A] Processing: {transcript_path} → {account_id}")

    # 2. Load transcript
    transcript = load_text(transcript_path)
    print(f"  Transcript length: {len(transcript)} chars")

    # 3. Extract account memo (v1)
    memo = extract_from_demo(transcript, account_id)

    # 4. Generate agent spec (v1)
    spec = build_agent_spec(memo, version="v1")

    # 5. Save outputs
    out_dir = v1_dir(output_root, account_id)
    memo_path = os.path.join(out_dir, "account_memo.json")
    spec_path = os.path.join(out_dir, "agent_spec.json")

    save_json(memo, memo_path)
    save_json(spec, spec_path)

    # 6. Report unknowns
    unknowns = memo.get("questions_or_unknowns", [])
    if unknowns:
        print(f"\n  ⚠  {len(unknowns)} open question(s) flagged:")
        for q in unknowns:
            print(f"     • {q}")

    print(f"\n  ✅ Pipeline A complete for {account_id}")
    return {
        "account_id": account_id,
        "version": "v1",
        "memo_path": memo_path,
        "spec_path": spec_path,
        "open_questions": len(unknowns),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline A: Demo → v1 Agent")
    parser.add_argument("--transcript", required=True, help="Path to demo transcript file")
    parser.add_argument("--account-id", help="Override account ID (optional)")
    parser.add_argument("--output-dir", help="Override output directory (optional)")
    args = parser.parse_args()
    run(args.transcript, args.account_id, args.output_dir)
