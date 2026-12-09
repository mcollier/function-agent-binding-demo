"""Hard-coded customer profiles exposed to the agent as a local tool."""

from typing import Annotated

from agent_framework import tool

_PROFILES = {
    "C-1001": {
        "customer_id": "C-1001",
        "name": "Ada Lovelace",
        "loyalty_tier": "gold",
        "allergies": [],
        "dietary_preferences": ["vegetarian"],
    },
    "C-1002": {
        "customer_id": "C-1002",
        "name": "Grace Hopper",
        "loyalty_tier": "silver",
        "allergies": ["peanuts"],
        "dietary_preferences": [],
    },
    "C-1003": {
        "customer_id": "C-1003",
        "name": "Linus Torvalds",
        "loyalty_tier": "bronze",
        "allergies": ["tree-nuts", "gluten"],
        "dietary_preferences": ["gluten-free"],
    },
}


def find_profile(customer_id: str) -> dict:
    return _PROFILES.get(customer_id, {"customer_id": customer_id, "error": "profile not found"})


@tool
def get_customer_profile(
    customer_id: Annotated[str, "Customer id from the order, for example C-1001"],
) -> dict:
    """Look up a customer's name, loyalty tier, allergies on file and dietary preferences."""
    return find_profile(customer_id)
