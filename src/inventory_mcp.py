"""Inventory MCP server (same Function app; consumed by the agent via mcp.json)."""

import json

import azure.functions as func

import inventory

bp = func.Blueprint()


@bp.mcp_tool()
@bp.mcp_tool_property(
    arg_name="item_id", description="Flavor or topping id, e.g. vanilla-exception"
)
def check_stock(item_id: str) -> str:
    """Check stock level and allergens for a single flavor or topping."""
    return json.dumps(inventory.check_stock(item_id))


@bp.mcp_tool()
@bp.mcp_tool_property(arg_name="kind", description="Either 'flavor' or 'topping'")
def list_in_stock(kind: str) -> str:
    """List all in-stock flavors or toppings with allergens, for picking substitutes."""
    return json.dumps(inventory.list_in_stock(kind))


@bp.mcp_resource_trigger(
    arg_name="context",
    uri="inventory://froyo",
    resource_name="froyo-inventory",
    description="Full froyo inventory with stock levels",
    mime_type="application/json",
)
def inventory_resource(context) -> str:
    return json.dumps(inventory.CATALOG)
