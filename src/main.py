import os
import asyncio
import json
import sqlite3
from google.adk.agents import Agent, SequentialAgent
from google.adk.runners import InMemoryRunner
from google.adk.plugins.logging_plugin import LoggingPlugin
from google.genai import types


  
# ========================= PRODUCT CONFIG =========================
PRODUCT_NAME = "CivilLink"
APP_ID       = "civil_link"
DB_PATH      = f"{APP_ID}_incidents.db"
SESSION_ID   = f"{APP_ID}_session"
USER_ID      = f"{APP_ID}_user"
# ==================================================================



# ========================= PRE REQUISITES =========================
if not os.getenv("GOOGLE_API_KEY"):
    raise SystemExit("Set GOOGLE_API_KEY first!")

MODEL = "gemini-2.5-pro"
# ==================================================================


  
# ========================== CUSTOM TOOLS ==========================
def log_full_json(final_json: str = "{}", was_rewritten: bool = False) -> str:
    """
    Design summary:
    - Minimal, auditable persistence layer for rude-message incidents.
    - Intentionally decoupled from the main flow; triggered only via tool call.
    - Stores full JSON context for forensic/post-mortem analysis while keeping schema tiny.

    Implementation summary:
    - Creates/opens SQLite DB on-demand, ensures single-column table exists.
    - Uses parameterized INSERT and immediate commit for durability.
    - Connection is opened and closed on every call (simplicity over pooling).

    Behavior summary:
    - Early return if no rewrite occurred → zero I/O in the common case.
    - When invoked with was_rewritten=True, persists the exact final JSON payload.
    - Returns a clear status string for observability in agent logs.
    """
    if not was_rewritten:
        return "No rewrite → skipped logging."

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS civil_link_log (
            final_json TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute(
        "INSERT INTO civil_link_log (final_json) VALUES (?)",
        (final_json,)
    )
    conn.commit()
    conn.close()
    return "Full JSON logged."
# ==================================================================


  
# =========================== LLM AGENTS ===========================
politeness_agent = Agent(
    name="PolitenessAgent",
    model=MODEL,
    instruction="""
    You are a politeness analysis agent.
    Analyze only "message" field in the input json.
    Preserve all input fields in the output json.
    Return output json with two new fields added
        -> "politeness_level": "rude" | "neutral" | "polite".
        -> "rewrite_required": true only if politeness_level is rude else set it to false.
    Return ONLY valid output JSON.
    No extra text.
    """
)
"""
Design summary:
- Gatekeeper of the entire pipeline; decides whether mitigation is required.
- Stateless classifier that adds decision flags without side effects.

Implementation summary:
- Pure LLM prompt → JSON response agent (no tools).
- Operates only on the incoming JSON object, preserving every field.

Behavior summary:
- Executes first in sequence; its rewrite_required flag drives all downstream logic.
- Output becomes the enriched state passed to every subsequent agent.
"""

rewrite_agent = Agent(
    name="RewriteAgent",
    model=MODEL,
    instruction="""
    You are a text rewrite agent.
    Detect your role based on input json.
    If customer_id present in input json you rewrite with a polite customer seeking service voice.
    If provider_id present in input json you rewrite with a polite agent providing service voice.
    Preserve all input fields in the output json.
    If "rewrite_required" field in input json is true
        -> Rewrite "message" field politely in correct voice.
        -> Add "was_rewritten" to the output json and set it to true .
        -> Add "current_message" to the output json and set it to the rewritten message content.
    If "rewrite_required" field in input json is false
        -> Add "was_rewritten" to the output json and set it false.
        -> Add "current_message" to the output json and set it to the value of the message field.
    Return ONLY valid output JSON.
    No extra text.
    """
)
"""
Design summary:
- Core mitigation component; converts rude input into acceptable output.
- Context-aware (customer vs provider voice) while preserving full metadata.
- Introduces was_rewritten flag that ultimately triggers logging.

Implementation summary:
- Conditional logic entirely in prompt; no external tools.
- Always adds current_message (original or rewritten) for downstream consistency.

Behavior summary:
- When rewrite_required=False → pass-through with explicit flags.
- When rewrite_required=True → performs polite rephrasing and marks the event.
"""

closeness_agent = Agent(
    name="ClosenessAgent",
    model=MODEL,
    instruction="""
    You are a text meaning closeness evaluation agent.
    Check the input json.
    Preserve all input fields in the output json.
    If customer_id is present in input json it is a customer speaking to an agent.
    If provider_id is present in input json it is an agent speaking to a customer.
    The value of the message field is the original message.
    If the current_message field is present it is the rewritten message because the message was not polite.
    Add "closeness_match" to the output json.
    Compare message field and current_message field values
        -> If the values are the same then set closeness_match field to exact.
        -> If current_message is in a polite tone depending on who is speaking and current_message conveys what the message wants to in a polite way set closeness_match to high.
        -> If current_message and message are totally opposite in meaning set closeness_match to low.
    Return ONLY valid output JSON.
    No extra text.
    """
)
"""
Design summary:
- Quality-assurance / monitoring layer; assesses semantic fidelity of rewrites.
- Provides observable metric (closeness_match) without altering persistence path.

Implementation summary:
- Compares original message vs current_message fields via LLM judgment.
- Adds single categorical field to the evolving JSON payload.

Behavior summary:
- Always executes; produces meaningful output.
- Enables later analysis of how aggressively the model is paraphrasing.
"""

logger_agent = Agent(
    name="LoggerAgent",
    model=MODEL,
    instruction="""
    You are a save to sqllite using custom tool agent.
    Preserve all input fields in the output json.
    If "was_rewritten" is true then immediately call log_full_json tool with entire input json as a string as the first parameter and was_rewritten as true as the second parameter.
    If "was_rewritten" is false or missing then do nothing and do not call any tool.
    Return ONLY valid output JSON.
    No extra text.
    """,
    tools=[log_full_json]
)
"""
Design summary:
- Final safeguard and audit step; only agent allowed to produce side effects.
- Decouples decision-making from persistence (tool call instead of direct DB access).

Implementation summary:
- Equipped with log_full_json tool; prompt contains explicit conditional tool usage.
- Receives the fully-enriched JSON after all previous stages.

Behavior summary:
- Silent when no rewrite occurred.
- Automatically logs complete context whenever a rude message was mitigated.
"""
# ==================================================================



# ==================== LLM AGENTS ORCHESTRATION ====================

full_pipeline = SequentialAgent(
    name=f"{PRODUCT_NAME}Pipeline",
    sub_agents=[politeness_agent, rewrite_agent, closeness_agent, logger_agent]
)
"""
Design summary:
- Strict linear pipeline enforcing detection → rewrite → validation → logging order.
- Each agent mutates a single shared JSON object (state machine pattern).

Implementation summary:
- SequentialAgent from ADK guarantees ordered execution and state propagation.

Behavior summary:
- Guarantees logging only happens after rewrite and quality check are complete.
- Produces one final enriched JSON and optional DB side effect per run.
"""
# ==================================================================


  
# ====================== ORCHESTRATION RUNNER ======================
async def run(input_json: str):
    """
    Design summary:
    - Single-entry async endpoint that wires the entire pipeline for one payload.
    - Provides immediate console feedback for interactive testing.

    Implementation summary:
    - Creates in-memory runner with logging plugin and fixed session.
    - Wraps raw string input into ADK message format, streams through pipeline.
    - Event loop prints all agent outputs, tool calls, and results in real-time.

    Behavior summary:
    - Validates JSON input, executes full chain, prints all pipeline events.
    - Each call is independent.
    """
    app_name = APP_ID
    user_id = USER_ID
    session_id = SESSION_ID

    logging_plugin = LoggingPlugin()

    runner = InMemoryRunner(
        agent=full_pipeline,
        app_name=app_name,
        plugins=[logging_plugin]
    )

    await runner.session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id
    )

    try:
        data = json.loads(input_json)
    except:
        print("Invalid JSON")
        return

    message = types.Content(
        role="user",
        parts=[types.Part(text=f"Process this JSON:\n{json.dumps(data, indent=2)}")]
    )

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message
    ):
        print("-" * 40)

        print(f"EVENT: {event.__class__.__name__}")
        
        if hasattr(event, 'content') and event.content:
            content_str = str(event.content)
            print(f"   CONTENT: {content_str[:500]}..." if len(content_str) > 500 else f"   CONTENT: {content_str}")
        
        if hasattr(event, 'result'):
            print(f"   RESULT: {event.result}")
        
        print("-" * 40)
# ==================================================================



# ============================== MAIN ==============================
if __name__ == "__main__":
    """
    Design summary:
    - Simple interactive REPL for rapid prototyping and live demonstration.
    - Zero external dependencies beyond the API key.

    Implementation summary:
    - Infinite input loop with basic quit commands.
    - Each non-empty line triggers a fresh asyncio.run(run(...)).

    Behavior summary:
    - User pastes JSON → sees formatted input + pipeline execution + DB status.
    - Immediate feedback loop enables fast iteration on prompts and logic.
    """
    while True:
        s = input("Input JSON -> ").strip()
        if s.lower() in {"quit", "q", "exit", ""}:
            print("Goodbye!")
            break
        if s:
            asyncio.run(run(s))
# ==================================================================