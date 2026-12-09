import json
import logging
import os

import azure.functions as func
from agent_framework import Agent, FunctionInvocationContext, function_middleware
from azurefunctions.agents.extensions.agent_framework import AgentFunctionApp
from pydantic import BaseModel

import inventory_mcp
from customers import get_customer_profile
from orders import TriageDecision, prepare_order, route, verify_substitutions

STORAGE = "AzureWebJobsStorage"

log = logging.getLogger(__name__)


def create_chat_client():
    from agent_framework.foundry import FoundryChatClient
    from azure.identity.aio import DefaultAzureCredential

    return FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.environ["FOUNDRY_MODEL"],
        credential=DefaultAzureCredential(),
    )

def _preview(result: object, limit: int = 200) -> str:
    # Tool results are often a list of Content objects, whose repr is unreadable.
    items = result if isinstance(result, (list, tuple)) else [result]
    text = " ".join(str(item) for item in items)
    return text if len(text) <= limit else text[:limit] + "…"


@function_middleware
async def log_tool_calls(context: FunctionInvocationContext, call_next) -> None:
    """Prints every tool the agent calls, so the audience can watch it work."""
    args = context.arguments
    if isinstance(args, BaseModel):
        args = args.model_dump()
    log.info("🔧 agent called %s(%s)", context.function.name, json.dumps(args, default=str))
    await call_next()
    log.info("   ↳ %s returned: %s", context.function.name, _preview(context.result))


app = AgentFunctionApp(client_factory=create_chat_client)


# ── Queue-triggered triage ──────────────────────────────────────────────────


@app.queue_trigger(arg_name="msg", queue_name="froyo-orders", connection=STORAGE)
@app.queue_output(arg_name="ready_out", queue_name="orders-ready", connection=STORAGE)
@app.queue_output(arg_name="review_out", queue_name="orders-review", connection=STORAGE)
@app.markdown_agent(
    arg_name="order_agent",
    agent_name="froyo-order-triage",  # resolves to froyo-order-triage.agent.md
    tools=[get_customer_profile],
)
async def triage_order(
    msg: func.QueueMessage,
    ready_out: func.Out[str],
    review_out: func.Out[str],
    order_agent: Agent,
) -> None:

    # 1. Deterministic: Validate and prepare the order before sending it to the agent.
    try:
        order = prepare_order(json.loads(msg.get_body().decode("utf-8")))
    except (ValueError, KeyError, TypeError) as e:
        # Malformed orders never reach the model; a human takes a look.
        logging.warning("Malformed froyo order: %s", e)
        review_out.set(
            json.dumps(
                {
                    "decision": "needs_human",
                    "reasons": [f"Order failed validation: {e}"],
                    "raw_message": msg.get_body().decode("utf-8", errors="replace")[:2000],
                }
            )
        )
        return

    #2. Agentic: the binding provided a ready-to-use Agent. We decide when it runs.
    response = await order_agent.run(
        json.dumps({"order": order, "task": "triage this froyo order"}),
        middleware=[log_tool_calls],
        options={"response_format": TriageDecision},
    )

    try:
        # response.value is the parsed TriageDecision; fall back to the raw text if it is None.
        decision = response.value or TriageDecision.model_validate_json(response.text)
        triage = verify_substitutions(decision.model_dump(by_alias=True), order["customer_id"])
    except ValueError as e:
        logging.error("Unusable agent response for %s: %s", order["order_id"], e)
        triage = {
            "decision": "needs_human",
            "substitutions": [],
            "reasons": ["Agent returned an unusable response"],
            "customer_message": "",
        }

    #3. Deterministic again: Route the order based on the agent's decision.
    output = json.dumps({"order_id": order["order_id"], "order": order, **triage})
    if route(triage["decision"]) == "orders-ready":
        ready_out.set(output)
    else:
        review_out.set(output)
    logging.info("Order %s -> %s", order["order_id"], triage["decision"])


# The inventory MCP server lives in its own blueprint.
app.register_functions(inventory_mcp.bp)
