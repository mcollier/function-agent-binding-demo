"""Deterministic order validation and canonicalisation. No model involved."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

import inventory
from customers import find_profile

SIZES = {"bit", "byte", "kilobyte", "megabyte"}
_SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_MAX_NOTES = 500


def _slug(value: object, field: str) -> str:
    text = str(value).strip().lower().replace(" ", "-")
    if not _SLUG.fullmatch(text):
        raise ValueError(f"{field} is not a valid menu id")
    return text


def prepare_order(payload: dict) -> dict:
    """Validate a raw queue message and return the canonical form given to the agent.

    Raises ValueError, KeyError or TypeError when malformed. Payment details beyond
    the total are dropped so they never reach the model.
    """
    if not isinstance(payload, dict):
        raise ValueError("order must be a JSON object")

    order_id = str(payload["order_id"]).strip()
    if not order_id:
        raise ValueError("order_id is empty")

    customer_id = str(payload["customer"]["id"]).strip()
    if not customer_id:
        raise ValueError("customer.id is empty")

    item = payload["item"]
    size = str(item["size"]).strip().lower()
    if size not in SIZES:
        raise ValueError(f"unknown size {size!r}")

    toppings = item.get("toppings", [])
    if not isinstance(toppings, list):
        raise ValueError("toppings must be a list")

    total = float(payload["payment"]["total"])
    if total < 0:
        raise ValueError("payment.total is negative")

    notes = str(payload.get("notes") or "").strip()[:_MAX_NOTES]

    return {
        "order_id": order_id,
        "customer_id": customer_id,
        "size": size,
        "flavor": _slug(item["flavor"], "flavor"),
        "toppings": [_slug(t, "topping") for t in toppings],
        "total": round(total, 2),
        "notes": notes,
    }


class Substitution(BaseModel):
    model_config = ConfigDict(strict=True, populate_by_name=True)

    from_: str = Field(alias="from")
    to: str


class TriageDecision(BaseModel):
    """Structured result the agent must return (used as its response_format)."""

    model_config = ConfigDict(strict=True)

    decision: Literal["ready", "substitute", "needs_human"]
    substitutions: list[Substitution] = []
    reasons: list[str] = []
    customer_message: str = ""


_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def parse_triage(text: str) -> dict:
    """Validate the agent's JSON reply; raises ValueError if unusable."""
    body = text.strip()
    if fenced := _FENCE.match(body):
        body = fenced.group(1)
    return TriageDecision.model_validate_json(body).model_dump(by_alias=True)


def verify_substitutions(triage: dict, customer_id: str) -> dict:
    """Downgrade a 'substitute' result to needs_human if any swap is unsafe.

    The agent proposes swaps; code confirms each replacement exists, is in stock
    and carries none of the customer's allergens.
    """
    if triage["decision"] != "substitute":
        return triage

    allergies = set(find_profile(customer_id).get("allergies", []))
    problems = []
    if not triage["substitutions"]:
        problems.append("Substitute decision listed no substitutions")
    for sub in triage["substitutions"]:
        stock = inventory.check_stock(sub["to"])
        if not stock["in_stock"]:
            problems.append(f"Substitute {sub['to']} is not in stock")
        elif allergies & set(stock["allergens"]):
            problems.append(f"Substitute {sub['to']} conflicts with allergies on file")

    if not problems:
        return triage
    return {**triage, "decision": "needs_human", "reasons": [*triage["reasons"], *problems]}


def route(decision: str) -> str:
    """Map a decision to the destination queue; anything unexpected goes to review."""
    return "orders-ready" if decision in {"ready", "substitute"} else "orders-review"
