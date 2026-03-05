"""
extractor.py — LLM-based extraction of structured account data from transcripts.

LLM: Groq free tier (llama-3.3-70b-versatile)
Zero-cost: Groq free plan allows 14,400 requests/day.
"""

import os
import json
from groq import Groq
from dotenv import load_dotenv
from scripts.utils import extract_json_from_text, now_iso

load_dotenv()

# ──────────────────────────────────────────────
# Prompt templates
# ──────────────────────────────────────────────

SYSTEM_PROMPT = """You are a data extraction AI for Clara Answers, an AI voice agent platform that handles inbound calls for service-trade businesses (fire protection, HVAC, sprinkler, alarm, electrical companies).

Your task is to extract ONLY explicitly stated information from call transcripts into a structured JSON object.

STRICT RULES:
1. Extract ONLY what is clearly stated. Never infer or assume.
2. If information is missing, leave the field null or empty list [].
3. Flag every ambiguity in questions_or_unknowns.
4. Return ONLY valid JSON — no markdown, no preamble, no explanation.
5. Phone numbers must be preserved exactly as spoken/written.
6. Business hours must be captured in 24-hour HH:MM format if possible."""

DEMO_EXTRACTION_PROMPT = """Extract structured configuration data from this DEMO CALL transcript.

This is an exploratory call — configuration details may be incomplete. That is expected.
Focus on capturing directional understanding, NOT final specs.

Return this exact JSON schema (use null for missing fields, [] for missing lists):

{{
  "company_name": null,
  "business_hours": {{
    "days": [],
    "start": null,
    "end": null,
    "timezone": null
  }},
  "office_address": null,
  "services_supported": [],
  "emergency_definition": [],
  "emergency_routing_rules": {{
    "primary_contact": null,
    "phone_numbers": [],
    "order": [],
    "fallback": null
  }},
  "non_emergency_routing_rules": {{
    "action": null,
    "collect_fields": [],
    "notes": null
  }},
  "call_transfer_rules": {{
    "timeout_seconds": null,
    "retries": null,
    "fail_message": null
  }},
  "integration_constraints": [],
  "after_hours_flow_summary": null,
  "office_hours_flow_summary": null,
  "questions_or_unknowns": [],
  "notes": null
}}

TRANSCRIPT:
{transcript}

Return ONLY the JSON object."""

ONBOARDING_EXTRACTION_PROMPT = """Extract structured configuration data from this ONBOARDING CALL transcript.

This is a configuration-focused call. Details should be precise and final.
Capture exact values: times, phone numbers, escalation order, and any integration constraints.

Return this exact JSON schema (use null for missing fields, [] for missing lists):

{{
  "company_name": null,
  "business_hours": {{
    "days": [],
    "start": null,
    "end": null,
    "timezone": null
  }},
  "office_address": null,
  "services_supported": [],
  "emergency_definition": [],
  "emergency_routing_rules": {{
    "primary_contact": null,
    "phone_numbers": [],
    "order": [],
    "fallback": null
  }},
  "non_emergency_routing_rules": {{
    "action": null,
    "collect_fields": [],
    "notes": null
  }},
  "call_transfer_rules": {{
    "timeout_seconds": null,
    "retries": null,
    "fail_message": null
  }},
  "integration_constraints": [],
  "after_hours_flow_summary": null,
  "office_hours_flow_summary": null,
  "questions_or_unknowns": [],
  "notes": null
}}

TRANSCRIPT:
{transcript}

Return ONLY the JSON object."""


# ──────────────────────────────────────────────
# Extraction functions
# ──────────────────────────────────────────────

def _call_groq(system: str, user: str) -> str:
    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.1,  # Low temp for deterministic extraction
        max_tokens=2048,
    )
    return response.choices[0].message.content


def extract_from_demo(transcript: str, account_id: str) -> dict:
    """Extract account data from a demo call transcript → v1 account memo."""
    print(f"  [LLM] Extracting demo data for {account_id}...")
    raw = _call_groq(
        SYSTEM_PROMPT,
        DEMO_EXTRACTION_PROMPT.format(transcript=transcript),
    )
    extracted = extract_json_from_text(raw)
    return _wrap_memo(extracted, account_id, version="v1", source="demo_call")


def extract_from_onboarding(transcript: str, account_id: str) -> dict:
    """Extract account data from an onboarding transcript → raw patch data."""
    print(f"  [LLM] Extracting onboarding data for {account_id}...")
    raw = _call_groq(
        SYSTEM_PROMPT,
        ONBOARDING_EXTRACTION_PROMPT.format(transcript=transcript),
    )
    extracted = extract_json_from_text(raw)
    return _wrap_memo(extracted, account_id, version="v2", source="onboarding_call")


def _wrap_memo(extracted: dict, account_id: str, version: str, source: str) -> dict:
    """Wrap raw extracted fields into the full account memo envelope."""
    return {
        "account_id": account_id,
        "version": version,
        "extracted_at": now_iso(),
        "source": source,
        **extracted,
    }
