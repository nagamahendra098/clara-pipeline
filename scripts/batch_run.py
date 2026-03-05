"""
batch_run.py — Run Pipeline A and/or B over the full dataset.

Usage:
    python -m scripts.batch_run                      # Run both pipelines on all files
    python -m scripts.batch_run --pipeline a         # Demo calls only
    python -m scripts.batch_run --pipeline b         # Onboarding calls only
    python -m scripts.batch_run --dry-run            # Preview without running
"""

import argparse
import os
import json
import glob
import traceback
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

# These imports happen at runtime to allow dry-run mode without Groq key
def _run_a(path, output_dir):
    from scripts.pipeline_a import run
    return run(path, output_root=output_dir)

def _run_b(path, output_dir):
    from scripts.pipeline_b import run
    return run(path, output_root=output_dir)


def discover_files(data_dir: str) -> tuple[list, list]:
    """Return (demo_files, onboarding_files) sorted by name."""
    demo = sorted(glob.glob(os.path.join(data_dir, "demo", "*.txt")))
    onboarding = sorted(glob.glob(os.path.join(data_dir, "onboarding", "*.txt")))
    return demo, onboarding


def run_batch(pipeline: str = "both", data_dir: str = None, output_dir: str = None, dry_run: bool = False):
    data_dir = data_dir or os.getenv("SAMPLE_DATA_DIR", "./sample_data")
    output_dir = output_dir or os.getenv("OUTPUT_DIR", "./outputs/accounts")

    demo_files, onboarding_files = discover_files(data_dir)

    print("\n" + "═" * 60)
    print("  Clara Pipeline — Batch Run")
    print("═" * 60)
    print(f"  Demo files found:       {len(demo_files)}")
    print(f"  Onboarding files found: {len(onboarding_files)}")
    print(f"  Pipeline:               {pipeline.upper()}")
    print(f"  Dry run:                {dry_run}")
    print("═" * 60)

    if dry_run:
        print("\nDEMO FILES:")
        for f in demo_files:
            print(f"  • {f}")
        print("\nONBOARDING FILES:")
        for f in onboarding_files:
            print(f"  • {f}")
        return

    results = []
    errors = []

    # ── Pipeline A ──
    if pipeline in ("a", "both"):
        print("\n── Pipeline A: Demo → v1 ──")
        for path in demo_files:
            try:
                result = _run_a(path, output_dir)
                result["status"] = "success"
                result["pipeline"] = "A"
                results.append(result)
            except Exception as e:
                errors.append({"file": path, "pipeline": "A", "error": str(e)})
                print(f"  ❌ ERROR on {path}: {e}")
                traceback.print_exc()

    # ── Pipeline B ──
    if pipeline in ("b", "both"):
        print("\n── Pipeline B: Onboarding → v2 ──")
        for path in onboarding_files:
            try:
                result = _run_b(path, output_dir)
                result["status"] = "success"
                result["pipeline"] = "B"
                results.append(result)
            except Exception as e:
                errors.append({"file": path, "pipeline": "B", "error": str(e)})
                print(f"  ❌ ERROR on {path}: {e}")
                traceback.print_exc()

    # ── Summary ──
    print("\n" + "═" * 60)
    print("  BATCH SUMMARY")
    print("═" * 60)
    successes = [r for r in results if r.get("status") == "success"]
    print(f"  ✅ Succeeded: {len(successes)}")
    print(f"  ❌ Failed:    {len(errors)}")

    if errors:
        print("\n  Errors:")
        for e in errors:
            print(f"    • [{e['pipeline']}] {e['file']}: {e['error']}")

    # Save run log
    log = {
        "run_at": datetime.now(timezone.utc).isoformat(),
        "pipeline": pipeline,
        "results": results,
        "errors": errors,
    }
    log_path = os.path.join(output_dir, "..", "batch_run_log.json")
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "w") as f:
        json.dump(log, f, indent=2)
    print(f"\n  Log saved: {log_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Batch run Clara pipelines")
    parser.add_argument("--pipeline", choices=["a", "b", "both"], default="both")
    parser.add_argument("--data-dir", help="Override sample data directory")
    parser.add_argument("--output-dir", help="Override output directory")
    parser.add_argument("--dry-run", action="store_true", help="Preview files without running")
    args = parser.parse_args()
    run_batch(args.pipeline, args.data_dir, args.output_dir, args.dry_run)
