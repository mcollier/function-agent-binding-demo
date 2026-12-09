"""Hard-coded froyo inventory, shared by the MCP tools and the MCP resource."""

# Quantities of 0 mean out of stock.
FLAVORS: dict[str, dict] = {
    "mint-condition": {"name": "Mint Condition", "quantity": 40, "allergens": ["dairy"]},
    "peanut-butter-protocol": {
        "name": "Peanut Butter Protocol",
        "quantity": 25,
        "allergens": ["dairy", "peanuts"],
    },
    "vanilla-exception": {"name": "Vanilla Exception", "quantity": 60, "allergens": ["dairy"]},
    "recursive-raspberry": {"name": "Recursive Raspberry", "quantity": 0, "allergens": ["dairy"]},
    "cookie-container": {
        "name": "Cookie Container",
        "quantity": 18,
        "allergens": ["dairy", "gluten"],
    },
}

TOPPINGS: dict[str, dict] = {
    "fresh-branch-berries": {"name": "Fresh Branch Berries", "quantity": 50, "allergens": []},
    "hot-fudge-hotfix": {"name": "Hot Fudge Hotfix", "quantity": 0, "allergens": ["dairy"]},
    "cache-miss-caramel": {"name": "Cache Miss Caramel", "quantity": 30, "allergens": ["dairy"]},
    "merge-conflict-sprinkles": {"name": "Merge Conflict Sprinkles", "quantity": 100, "allergens": []},
    "null-pointer-nuts": {"name": "Null Pointer Nuts", "quantity": 12, "allergens": ["tree-nuts"]},
    "commit-crumble-cookies": {
        "name": "Commit Crumble Cookies",
        "quantity": 4,
        "allergens": ["gluten", "dairy"],
    },
}

CATALOG = {"flavor": FLAVORS, "topping": TOPPINGS}


def check_stock(item_id: str) -> dict:
    for kind, items in CATALOG.items():
        if item_id in items:
            entry = items[item_id]
            return {
                "item_id": item_id,
                "name": entry["name"],
                "kind": kind,
                "quantity": entry["quantity"],
                "in_stock": entry["quantity"] > 0,
                "allergens": entry["allergens"],
            }
    return {"item_id": item_id, "kind": None, "in_stock": False, "error": "unknown item"}


def list_in_stock(kind: str) -> list[dict]:
    items = CATALOG.get(kind)
    if items is None:
        return []
    return [check_stock(item_id) for item_id, entry in items.items() if entry["quantity"] > 0]
