import json
import logging
import os

import azure.functions as func
from agent_framework import Agent
from azurefunctions.agents.extensions.agent_framework import AgentFunctionApp

import inventory
from customers import get_customer_profile
from orders import parse_triage, prepare_order, route, verify_substitutions

STORAGE = "AzureWebJobsStorage"


def create_chat_client():
    from agent_framework.foundry import FoundryChatClient
    from azure.identity.aio import DefaultAzureCredential

    return FoundryChatClient(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
        model=os.environ["FOUNDRY_MODEL"],
        credential=DefaultAzureCredential(),
    )


app = AgentFunctionApp(client_factory=create_chat_client)


# ── Queue-triggered triage ──────────────────────────────────────────────────


@app.queue_trigger(arg_name="msg", queue_name="froyo-orders", connection=STORAGE)
@app.queue_output(arg_name="ready_out", queue_name="orders-ready", connection=STORAGE)
@app.queue_output(arg_name="review_out", queue_name="orders-review", connection=STORAGE)
@app.markdown_agent(
    arg_name="order_agent",
    agent_name="froyo-order-triage",
    tools=[get_customer_profile],
)
async def triage_order(
    msg: func.QueueMessage,
    ready_out: func.Out[str],
    review_out: func.Out[str],
    order_agent: Agent,
) -> None:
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

    response = await order_agent.run(
        json.dumps({"order": order, "task": "triage this froyo order"})
    )

    try:
        triage = verify_substitutions(parse_triage(response.text), order["customer_id"])
    except ValueError as e:
        logging.error("Unusable agent response for %s: %s", order["order_id"], e)
        triage = {
            "decision": "needs_human",
            "substitutions": [],
            "reasons": ["Agent returned an unusable response"],
            "customer_message": "",
        }

    # The function, not the agent, decides where the order goes.
    output = json.dumps({"order_id": order["order_id"], "order": order, **triage})
    if route(triage["decision"]) == "orders-ready":
        ready_out.set(output)
    else:
        review_out.set(output)
    logging.info("Order %s -> %s", order["order_id"], triage["decision"])


# ── Inventory MCP server (same app; consumed by the agent via mcp.json) ─────


@app.mcp_tool()
@app.mcp_tool_property(
    arg_name="item_id", description="Flavor or topping id, e.g. vanilla-exception"
)
def check_stock(item_id: str) -> str:
    """Check stock level and allergens for a single flavor or topping."""
    return json.dumps(inventory.check_stock(item_id))


@app.mcp_tool()
@app.mcp_tool_property(arg_name="kind", description="Either 'flavor' or 'topping'")
def list_in_stock(kind: str) -> str:
    """List all in-stock flavors or toppings with allergens, for picking substitutes."""
    return json.dumps(inventory.list_in_stock(kind))


@app.mcp_resource_trigger(
    arg_name="context",
    uri="inventory://froyo",
    resource_name="froyo-inventory",
    description="Full froyo inventory with stock levels",
    mime_type="application/json",
)
def inventory_resource(context) -> str:
    return json.dumps(inventory.CATALOG)
