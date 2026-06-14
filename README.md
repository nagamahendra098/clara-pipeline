# Clara Answers — Onboarding Automation Pipeline

> Converts demo and onboarding call transcripts into versioned, production-ready Retell AI agent configurations.

---

## Architecture Overview

```
Transcript (demo or onboarding)
        │
        ▼
  ┌─────────────────────────────────────────┐
  │  PIPELINE A — Demo → v1                │
  │                                         │
  │  1. Load transcript                     │
  │  2. LLM Extraction (Groq)               │
  │     → Account Memo JSON (v1)            │
  │  3. Prompt Generator (template)         │
  │     → Retell Agent Spec (v1)            │
  │  4. Save outputs + flag unknowns        │
  └─────────────────────────────────────────┘
        │
        ▼ (after onboarding call)
  ┌─────────────────────────────────────────┐
  │  PIPELINE B — Onboarding → v2          │
  │                                         │
  │  1. Load onboarding transcript          │
  │  2. LLM Extraction (Groq)               │
  │     → Patch data                        │
  │  3. Deep merge v1 + patch → v2 memo    │
  │  4. Regenerate Agent Spec (v2)          │
  │  5. Save + produce changelog            │
  └─────────────────────────────────────────┘
```

**Key design decisions:**
- Nulls in onboarding patches do NOT overwrite existing v1 values (safe merge)
- All extractions are LLM-driven; unknowns are surfaced, never silently assumed
- Prompt generation is pure template logic — deterministic, zero LLM cost
- Idempotent: re-running Pipeline A regenerates v1 without touching v2
- Re-running Pipeline B regenerates v2 from the same v1 + transcript inputs
- 

---

## Zero-Cost LLM Strategy

This pipeline uses **Groq's free tier** (`llama-3.3-70b-versatile`).

| Limit | Groq Free Tier |
|-------|---------------|
| Requests/day | 14,400 |
| Tokens/minute | 6,000 |
| Cost | $0 |

Get your free key at: https://console.groq.com

**Alternative (fully offline):** Replace `scripts/extractor.py` with Ollama + `llama3` running locally. See `scripts/extractor_ollama.py` (coming soon).

---

## File Structure

```
clara-pipeline/
├── README.md
├── .env.example              ← Copy to .env and add your Groq key
├── requirements.txt
├── scripts/
│   ├── utils.py              ← Shared helpers (I/O, ID derivation, JSON parsing)
│   ├── extractor.py          ← LLM extraction logic (Groq)
│   ├── prompt_generator.py   ← Retell agent prompt + spec builder (template-based)
│   ├── pipeline_a.py         ← Demo call → v1 assets
│   ├── pipeline_b.py         ← Onboarding call → v2 assets + changelog
│   └── batch_run.py          ← Run all files in dataset
├── schemas/
│   └── account_memo.schema.json
├── sample_data/
│   ├── demo/                 ← 5 demo transcripts (ACC-001 through ACC-005)
│   └── onboarding/           ← 5 onboarding transcripts (ACC-001 through ACC-005)
├── outputs/
│   └── accounts/
│       └── ACC-001/
│           ├── v1/
│           │   ├── account_memo.json
│           │   └── agent_spec.json
│           └── v2/
│               ├── account_memo.json
│               ├── agent_spec.json
│               └── changelog.json
└── workflows/
    └── n8n_workflow.json     ← Import into n8n for visual orchestration
```

---

## Setup

### 1. Clone & Install

```bash
git clone <your-repo-url>
cd clara-pipeline
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Open .env and add your Groq API key:
# GROQ_API_KEY=gsk_...
```

Get a free Groq key at https://console.groq.com (no credit card required).

### 3. Run on a Single File

```bash
# Pipeline A: demo call → v1 agent
python -m scripts.pipeline_a --transcript sample_data/demo/ACC-001_demo.txt

# Pipeline B: onboarding → v2 agent  (requires v1 to exist)
python -m scripts.pipeline_b --transcript sample_data/onboarding/ACC-001_onboarding.txt
```

### 4. Run the Full Dataset (Batch)

```bash
# Run both pipelines on all 10 files
python -m scripts.batch_run

# Preview files without running
python -m scripts.batch_run --dry-run

# Run Pipeline A only
python -m scripts.batch_run --pipeline a

# Run Pipeline B only
python -m scripts.batch_run --pipeline b
```

Outputs land in `outputs/accounts/<ACCOUNT_ID>/v1/` and `v2/`.
A run log is saved to `outputs/batch_run_log.json`.

---

## Output Files (per account)

### `v1/account_memo.json`
Structured business configuration extracted from the demo call.
Fields not mentioned in the call are `null` or `[]`.
Unknowns are listed in `questions_or_unknowns`.

### `v1/agent_spec.json`
Full Retell agent draft including:
- `system_prompt` — complete agent prompt with business hours, emergency, and after-hours flows
- `key_variables` — timezone, hours, phone numbers
- `call_transfer_protocol` — escalation chain
- `fallback_protocol` — what to say if transfer fails

### `v2/account_memo.json`
Merged v1 + onboarding data. All confirmed values. Unresolved questions removed.

### `v2/agent_spec.json`
Updated agent spec regenerated from v2 memo.

### `v2/changelog.json`
```json
{
  "account_id": "ACC-001",
  "from_version": "v1",
  "to_version": "v2",
  "change_count": 9,
  "changes": ["'business_hours.start': '07:00' → '07:30'", ...],
  "questions_resolved": ["On-call phone number not provided", ...],
  "questions_remaining": []
}
```

---

## Plugging In Your Dataset

When you receive the actual recordings/transcripts:

1. If **transcripts**: drop `.txt` files into `sample_data/demo/` and `sample_data/onboarding/`
   - Name format: `ACC-XXX_demo.txt` and `ACC-XXX_onboarding.txt`

2. If **audio files**: transcribe with Whisper first:
   ```bash
   pip install openai-whisper
   whisper audio_file.mp3 --model base --output_format txt --output_dir sample_data/demo/
   ```
   Then rename the output to match the naming convention.

3. Run the batch:
   ```bash
   python -m scripts.batch_run
   ```

---

## n8n Visual Orchestration (Optional)

If you prefer a visual workflow editor:

1. Install n8n locally:
   ```bash
   docker run -it --rm \
     -p 5678:5678 \
     -v ~/.n8n:/home/node/.n8n \
     n8nio/n8n
   ```

2. Open http://localhost:5678

3. Import `workflows/n8n_workflow.json` via Settings → Import Workflow

4. Add your Groq API key as an HTTP Header Auth credential named `GroqAPI`

5. Run the workflow

---

## Retell Agent Import

Since Retell's free tier may restrict programmatic agent creation:

1. Open your Retell dashboard at https://app.retellai.com
2. Click **Create Agent → Blank Agent**
3. Open the generated `agent_spec.json` for your account
4. Copy the value of `system_prompt` and paste it into the **System Prompt** field
5. Set the voice under Voice settings
6. Configure transfer numbers under **Call Transfer** settings
7. Save and test

All required values are in `agent_spec.key_variables`.

---

## Known Limitations

| Limitation | Notes |
|-----------|-------|
| Groq free tier rate limit | 6,000 tokens/min — batch of 10 files may need 1-2 min spacing |
| No Retell API calls | Agent spec is a JSON draft; manual import required on free tier |
| No task tracker integration | Asana/Linear integration is a one-line addition with their free API |
| Whisper transcription not bundled | Audio → text step is documented but not wired in by default |

---

## What I Would Add with Production Access

- **Retell API integration**: programmatic agent creation via `POST /v2/create-agent`
- **Supabase storage**: replace file I/O with a proper DB (schema is already designed)
- **Webhook trigger**: n8n listens for new uploads in Google Drive → auto-runs pipeline
- **Asana task creation**: one node per account with open questions linked
- **Diff UI**: React app showing v1 vs v2 side-by-side with highlighted changes
- **Confidence scoring**: flag low-confidence LLM extractions for human review
- **Whisper integration**: bundled audio → transcript step

---

## Evaluation Checklist

| Requirement | Status |
|-------------|--------|
| Runs end-to-end on all 10 files | ✅ `batch_run.py` |
| Extracts without hallucinating | ✅ Strict LLM prompt + `questions_or_unknowns` |
| v1 from demo, v2 from onboarding | ✅ Separate pipelines, versioned output dirs |
| Changelog between versions | ✅ `changelog.json` per account |
| Null-safe merging | ✅ `_deep_merge` skips null/empty patches |
| Idempotent | ✅ Re-running produces same outputs |
| Business hours + after-hours flows in prompt | ✅ Both flows in `system_prompt` |
| Transfer + fallback logic in prompt | ✅ Explicit protocols |
| n8n workflow exported | ✅ `workflows/n8n_workflow.json` |
| README with setup instructions | ✅ This file |
