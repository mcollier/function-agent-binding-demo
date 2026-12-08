import azure.functions as func
import datetime
import json
import logging
import os

import azure.functions as func
from agent_framework import Agent
from azurefunctions.agents.extensions.agent_framework import AgentFunctionApp

def create_chat_client():
    from agent_framework.foundry import FoundryChatClient
    from azure.identity.aio import DefaultAzureCredential
    return FoundryChatClient(
        project_endpoint=os.environ['FOUNDRY_PROJECT_ENDPOINT'],
        model=os.environ['FOUNDRY_MODEL'],
        credential=DefaultAzureCredential()
    )

def prepare_order(payload: dict, order_id: str) -> dict:
    return {
        "order_id": order_id,
        "customer_id": payload["customer"]["id"],
        "currency": str(payload.get("currency", "USD")).upper(),
        "shipping_country_or_region": payload["shipping"]["country_or_region"],
        "shipping_method": payload["shipping"]["method"],
        "items": payload["items"]
    }

# app = func.FunctionApp()
app = AgentFunctionApp(client_factory=create_chat_client)

@app.route(route="orders/{order_id}", methods=["POST"])
@app.markdown_agent(
    arg_name="order_agent",
    agent_name="order-fulfillment"
)
async def process_order(
    req: func.HttpRequest,
    order_agent: Agent,
) -> func.HttpResponse:
    try:
        prepared_order = prepare_order(
            req.get_json(),
            req.route_params["order_id"]
        )
    except (KeyError, TypeError, ValueError) as e:
        logging.error(f"Error preparing order: {e}")
        return func.HttpResponse(
            json.dumps({"error": "Invalid order payload"}),
            status_code=400,
            mimetype="application/json"
        )

    response = await order_agent.run(
        json.dumps(
            {
                "order": prepared_order,
                "task": "assess fulfillment readiness"
            }
        )
    )

    return func.HttpResponse(
        body=json.dumps(
            {
                "orderId": prepared_order["order_id"],
                "assessment": response.text,
            }
        ),
        mimetype="application/json",
        status_code=200
    )