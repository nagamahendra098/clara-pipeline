"""
prompt_generator.py — Generates the Retell agent system prompt and full spec
from a structured account memo.

No LLM calls needed here — this is pure template generation.
"""

from datetime import datetime, timezone
from scripts.utils import now_iso


# ──────────────────────────────────────────────
# System prompt template
# ──────────────────────────────────────────────

SYSTEM_PROMPT_TEMPLATE = """You are Clara, a professional AI receptionist for {company_name}. You handle inbound calls with courtesy, efficiency, and calm — especially during emergencies.

## YOUR ROLE
You route calls, collect caller information, and connect callers to the right team. You do not perform diagnostic work, give technical advice, or make promises outside your role. You never mention that you are using any automated tools or functions.

---

## BUSINESS HOURS
{business_hours_description}

---

## SERVICES
{company_name} provides the following services:
{services_list}

---

## EMERGENCY DEFINITIONS
The following situations are ALWAYS treated as emergencies requiring immediate transfer:
{emergency_definitions}

---

## DURING BUSINESS HOURS CALL FLOW

**Step 1 — Greet the caller**
"Thank you for calling {company_name}. My name is Clara. How can I help you today?"

**Step 2 — Understand the purpose**
Listen carefully. Identify whether the call is an emergency or non-emergency.

**Step 3 — Collect name and callback number**
"I'd like to make sure we have your information. May I get your name and the best phone number to reach you?"

**Step 4 — Route or transfer**
- For emergencies: transfer immediately using the emergency protocol.
- For non-emergencies: transfer to the office team or collect a service request.
Transfer script: "Let me connect you with our team right away. Please hold."

**Step 5 — If transfer fails**
{transfer_fail_script_hours}

**Step 6 — Confirm and close**
"Is there anything else I can help you with today?"
If no: "Thank you for calling {company_name}. Have a great day."

---

## AFTER-HOURS CALL FLOW

**Step 1 — Greet**
"Thank you for calling {company_name}. Our office is currently closed. My name is Clara and I'm here to help."

**Step 2 — Understand the purpose**
"Can you briefly describe what's happening so I can make sure you get the right help?"

**Step 3 — Determine emergency status**
Ask directly if unclear: "Is this an emergency situation that requires an immediate response?"

**Step 4a — If EMERGENCY**
Collect critical information IMMEDIATELY:
- "I need your full name."
- "What is the address of the emergency?"
- "What is a callback number where our technician can reach you?"

Then: attempt transfer using the emergency phone tree.
{emergency_transfer_script}

If transfer fails after {timeout} seconds:
{transfer_fail_script_after_hours}

**Step 4b — If NON-EMERGENCY**
"I'll make sure our team follows up with you first thing during business hours."
Collect:
- Caller name
- Callback number
- Brief description of the issue
{non_emergency_collect}

Confirm: "I've noted your request and our team will reach out to you during business hours. Is there anything else?"

**Step 5 — Close**
"Thank you for calling {company_name}. {closing_message}"

---

## CALL TRANSFER PROTOCOL
{transfer_protocol}

## TRANSFER FAILURE PROTOCOL
{transfer_failure_protocol}

---

## CONSTRAINTS
{integration_constraints}

---

## TONE AND BEHAVIOUR
- Speak calmly and clearly at all times.
- In emergencies, be efficient — do not over-explain.
- Never ask for information you already have.
- Never mention "function calls", "tools", or "automation" to callers.
- If a caller is distressed, acknowledge it briefly: "I understand, let's get you help right away."
- Do not put callers on hold for more than 60 seconds without checking in.
"""


# ──────────────────────────────────────────────
# Builder functions
# ──────────────────────────────────────────────

def _business_hours_description(memo: dict) -> str:
    bh = memo.get("business_hours", {})
    days = ", ".join(bh.get("days", [])) if bh.get("days") else "days not confirmed"
    start = bh.get("start") or "start time not confirmed"
    end = bh.get("end") or "end time not confirmed"
    tz = bh.get("timezone") or "timezone not confirmed"
    return f"Office hours: {days}, {start}–{end} ({tz})."


def _services_list(memo: dict) -> str:
    services = memo.get("services_supported", [])
    if not services:
        return "- Service list not yet confirmed"
    return "\n".join(f"- {s}" for s in services)


def _emergency_definitions(memo: dict) -> str:
    defs = memo.get("emergency_definition", [])
    if not defs:
        return "- Emergency triggers not yet defined — flag for onboarding confirmation"
    return "\n".join(f"- {d}" for d in defs)


def _transfer_protocol(memo: dict) -> str:
    rules = memo.get("emergency_routing_rules", {})
    phones = rules.get("phone_numbers", [])
    order = rules.get("order", [])
    fallback = rules.get("fallback") or "Leave a voicemail and assure callback"
    lines = []
    if order:
        lines.append("Escalation order:")
        for i, step in enumerate(order, 1):
            lines.append(f"  {i}. {step}")
    if phones:
        lines.append(f"Phone numbers: {', '.join(phones)}")
    lines.append(f"Fallback: {fallback}")
    return "\n".join(lines) if lines else "Transfer protocol not yet confirmed."


def _transfer_failure_protocol(memo: dict) -> str:
    rules = memo.get("call_transfer_rules", {})
    fail_msg = rules.get("fail_message")
    timeout = rules.get("timeout_seconds")
    if fail_msg:
        return fail_msg
    base = "Apologise sincerely and assure the caller that a technician will call them back as soon as possible."
    if timeout:
        base = f"After {timeout} seconds with no answer: {base}"
    return base


def _integration_constraints(memo: dict) -> str:
    constraints = memo.get("integration_constraints", [])
    if not constraints:
        return "No special integration constraints confirmed."
    return "\n".join(f"- {c}" for c in constraints)


def _timeout(memo: dict) -> str:
    t = memo.get("call_transfer_rules", {}).get("timeout_seconds")
    return str(t) if t else "60"


def _closing_message(memo: dict) -> str:
    bh = memo.get("business_hours", {})
    start = bh.get("start") or "8:00 AM"
    end = bh.get("end") or "5:00 PM"
    days = ", ".join(bh.get("days", [])) or "Monday through Friday"
    return f"Our team will be in touch. Office hours are {days}, {start}–{end}."


def _non_emergency_collect(memo: dict) -> str:
    fields = memo.get("non_emergency_routing_rules", {}).get("collect_fields", [])
    notes = memo.get("non_emergency_routing_rules", {}).get("notes")
    lines = []
    if fields:
        lines.append("Collect: " + ", ".join(fields))
    if notes:
        lines.append(f"Note: {notes}")
    return "\n".join(lines) if lines else "Collect name, callback number, and issue description."


def _transfer_fail_script_hours(memo: dict) -> str:
    return (
        '"I\'m sorry, I wasn\'t able to connect you directly. '
        "Our team will call you back at the number you provided. "
        'Can you confirm that number one more time?"'
    )


def _emergency_transfer_script(memo: dict) -> str:
    rules = memo.get("emergency_routing_rules", {})
    phones = rules.get("phone_numbers", [])
    if phones:
        return f'"Please hold — I\'m connecting you to our emergency line now." [Transfer to {phones[0]}]'
    return '"Please hold — I\'m connecting you to our on-call technician." [Attempt emergency transfer]'


def _transfer_fail_script_after_hours(memo: dict) -> str:
    return (
        '"I\'m very sorry — I wasn\'t able to reach our on-call technician immediately. '
        "Your information has been logged and a technician will call you back as quickly as possible. "
        'If this is a life-safety emergency, please call 911."'
    )


# ──────────────────────────────────────────────
# Main entry point
# ──────────────────────────────────────────────

def generate_system_prompt(memo: dict) -> str:
    company = memo.get("company_name") or "our company"
    return SYSTEM_PROMPT_TEMPLATE.format(
        company_name=company,
        business_hours_description=_business_hours_description(memo),
        services_list=_services_list(memo),
        emergency_definitions=_emergency_definitions(memo),
        transfer_fail_script_hours=_transfer_fail_script_hours(memo),
        emergency_transfer_script=_emergency_transfer_script(memo),
        timeout=_timeout(memo),
        transfer_fail_script_after_hours=_transfer_fail_script_after_hours(memo),
        non_emergency_collect=_non_emergency_collect(memo),
        closing_message=_closing_message(memo),
        transfer_protocol=_transfer_protocol(memo),
        transfer_failure_protocol=_transfer_failure_protocol(memo),
        integration_constraints=_integration_constraints(memo),
    )


def build_agent_spec(memo: dict, version: str = "v1") -> dict:
    """Build the full Retell Agent Draft Spec JSON from an account memo."""
    company = memo.get("company_name") or "Unknown Company"
    bh = memo.get("business_hours", {})
    tz = bh.get("timezone") or "America/New_York"
    er = memo.get("emergency_routing_rules", {})
    tr = memo.get("call_transfer_rules", {})

    return {
        "agent_name": f"Clara — {company}",
        "version": version,
        "account_id": memo.get("account_id"),
        "voice_style": {
            "provider": "elevenlabs",
            "style": "professional-female",
            "notes": "Calm, warm, and clear. Slightly slower pace during emergencies."
        },
        "system_prompt": generate_system_prompt(memo),
        "key_variables": {
            "timezone": tz,
            "business_hours_start": bh.get("start"),
            "business_hours_end": bh.get("end"),
            "business_hours_days": bh.get("days", []),
            "office_address": memo.get("office_address"),
            "emergency_phone_primary": er.get("phone_numbers", [])[0] if er.get("phone_numbers") else None,
            "emergency_phone_fallback": er.get("phone_numbers", [])[1] if len(er.get("phone_numbers", [])) > 1 else None,
            "transfer_timeout_seconds": tr.get("timeout_seconds", 60),
        },
        "tool_invocation_placeholders": [
            {
                "name": "transfer_call",
                "description": "Transfer the call to the specified phone number",
                "note": "Never mention this tool to the caller"
            },
            {
                "name": "log_service_request",
                "description": "Log a non-emergency service request to the CRM",
                "note": "Never mention this tool to the caller"
            },
            {
                "name": "check_business_hours",
                "description": "Check if current time falls within business hours",
                "note": "Never mention this tool to the caller"
            }
        ],
        "call_transfer_protocol": {
            "emergency_numbers": er.get("phone_numbers", []),
            "escalation_order": er.get("order", []),
            "timeout_seconds": tr.get("timeout_seconds", 60),
            "retries": tr.get("retries", 1),
            "fallback": er.get("fallback"),
        },
        "fallback_protocol": {
            "message_to_caller": tr.get("fail_message") or "I wasn't able to reach our team directly. Your information has been logged and someone will call you back as soon as possible.",
            "action": "log_callback_request",
        },
        "integration_constraints": memo.get("integration_constraints", []),
        "questions_or_unknowns": memo.get("questions_or_unknowns", []),
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
