"""
llm_agent.py
Talks to Google Gemini and converts natural-language user requests into a
strict JSON "intent" describing a CREATE / READ / UPDATE / DELETE operation.

The LLM is NEVER allowed to generate or execute raw SQL. It only returns
structured JSON, which crud.py then maps onto SQLAlchemy ORM calls.
"""

import json
import re
from datetime import datetime, timedelta

import google.generativeai as genai

from config import config
from models import Todo

genai.configure(api_key=config.GEMINI_API_KEY)

ALLOWED_ACTIONS = {"CREATE", "READ", "UPDATE", "DELETE"}
ALLOWED_COLUMNS = Todo.ALLOWED_COLUMNS

SYSTEM_INSTRUCTIONS = f"""
You are the natural-language-to-JSON intent layer for a todo-list database assistant
called Talk2SQL. You NEVER write SQL. You ONLY return a single JSON object describing
the user's intent, and nothing else - no markdown fences, no commentary, no explanations.

The table is called "todos" and has these columns only:
{sorted(ALLOWED_COLUMNS)}

Classify every user message into exactly one action: CREATE, READ, UPDATE, or DELETE.
Understand synonyms (add/insert/create/save -> CREATE, remove/delete/erase/get rid of -> DELETE,
show/list/find/search/display -> READ, update/change/rename/mark -> UPDATE), plural forms,
typos, and casual conversational phrasing. Never require the user to supply a numeric id
unless they explicitly give one - identify records by meaningful fields instead (task_name,
category, status, etc.), enabling semantic / partial / fuzzy matching.

Resolve relative dates (tomorrow, next Monday, last week, next month, 3 days later,
end of this month, etc.) into absolute ISO dates (YYYY-MM-DD) using {{today}} as "today".

Respond with ONLY a JSON object in one of these exact shapes:

CREATE:
{{"action": "CREATE", "params": {{"task_name": "...", "description": "...", "category": "...",
  "priority": "...", "status": "Pending", "due_date": "YYYY-MM-DD or null"}}}}

READ:
{{"action": "READ", "params": {{"filters": {{"column": "value", ...}}}}}}
(filters may be empty {{}} to mean "show all". Supports operators via a special form:
 {{"column": {{"op": ">", "value": 50000}}}} for comparisons like greater than / less than.)

UPDATE:
{{"action": "UPDATE", "params": {{"match": {{"column": "value"}}, "updates": {{"column": "new_value"}}}}}}

DELETE:
{{"action": "DELETE", "params": {{"match": {{"column": "value"}}}}}}

If the request is ambiguous, unsupported, or not related to managing todos, respond with:
{{"action": "UNKNOWN", "params": {{"reason": "short explanation"}}}}

Only ever use column names from the allowed list above. Never invent columns.
Return raw JSON only - no ```json fences, no leading/trailing text.
"""

model = genai.GenerativeModel(
    model_name=config.GEMINI_MODEL,
    system_instruction=SYSTEM_INSTRUCTIONS,
)


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def _validate_intent(intent: dict) -> dict:
    """Defensive validation so a malformed LLM reply can never reach the DB layer."""
    if not isinstance(intent, dict) or "action" not in intent:
        return {"action": "UNKNOWN", "params": {"reason": "Malformed response from LLM."}}

    action = str(intent.get("action", "")).upper()
    if action not in ALLOWED_ACTIONS | {"UNKNOWN"}:
        return {"action": "UNKNOWN", "params": {"reason": f"Unsupported action '{action}'."}}

    params = intent.get("params", {}) or {}

    def clean_columns(d):
        return {k: v for k, v in d.items() if k in ALLOWED_COLUMNS}

    if action == "CREATE":
        params = clean_columns(params)
    elif action == "READ":
        filters = clean_columns(params.get("filters", {}) or {})
        params = {"filters": filters}
    elif action == "UPDATE":
        match = clean_columns(params.get("match", {}) or {})
        updates = clean_columns(params.get("updates", {}) or {})
        params = {"match": match, "updates": updates}
    elif action == "DELETE":
        match = clean_columns(params.get("match", {}) or {})
        params = {"match": match}

    return {"action": action, "params": params}


def interpret_query(user_message: str) -> dict:
    """
    Send the user's natural-language message to Gemini and return a
    validated structured intent dict. Never raises for a bad LLM reply -
    it returns an UNKNOWN action instead so the caller can respond gracefully.
    """
    if not user_message or not user_message.strip():
        return {"action": "UNKNOWN", "params": {"reason": "Empty input."}}

    today = datetime.utcnow().date().isoformat()
    prompt = SYSTEM_INSTRUCTIONS.replace("{today}", today) + f"\n\nUser message: \"{user_message}\""

    try:
        response = model.generate_content(prompt)
        raw_text = _strip_code_fences(response.text or "")
        intent = json.loads(raw_text)
    except json.JSONDecodeError:
        return {"action": "UNKNOWN", "params": {"reason": "LLM did not return valid JSON."}}
    except Exception as exc:  # Gemini API failure, network error, etc.
        return {"action": "UNKNOWN", "params": {"reason": f"Gemini API error: {exc}"}}

    return _validate_intent(intent)
