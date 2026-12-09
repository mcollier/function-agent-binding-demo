import pytest

from orders import parse_triage, prepare_order, route, verify_substitutions

ORDER = {
    "order_id": "ORD-1",
    "customer": {"id": "C-1001", "email": "ada@example.com"},
    "item": {"size": "Kilobyte", "flavor": "Vanilla Exception", "toppings": ["fresh-branch-berries"]},
    "payment": {"method": "card", "last4": "4242", "total": 7.489},
    "notes": "napkins",
}


def test_prepare_order_canonicalises_and_drops_pii():
    order = prepare_order(ORDER)
    assert order["size"] == "kilobyte"
    assert order["flavor"] == "vanilla-exception"
    assert order["total"] == 7.49
    assert "email" not in str(order) and "4242" not in str(order)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda o: o.pop("order_id"),
        lambda o: o["item"].update(size="gigabyte"),
        lambda o: o["item"].update(toppings="berries"),
        lambda o: o["payment"].update(total=-1),
        lambda o: o["item"].update(flavor="Drop Table!"),
    ],
)
def test_prepare_order_rejects_malformed(mutate):
    bad = {**ORDER, "customer": dict(ORDER["customer"]), "item": dict(ORDER["item"]), "payment": dict(ORDER["payment"])}
    mutate(bad)
    with pytest.raises((ValueError, KeyError, TypeError)):
        prepare_order(bad)


def test_parse_triage_accepts_fenced_json_and_fills_defaults():
    result = parse_triage('```json\n{"decision": "ready"}\n```')
    assert result == {"decision": "ready", "substitutions": [], "reasons": [], "customer_message": ""}


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        '{"decision": "approved"}',
        '{"decision": "ready", "reasons": "oops"}',
        '{"decision": "substitute", "substitutions": ["x"]}',
    ],
)
def test_parse_triage_rejects_bad_replies(text):
    with pytest.raises(ValueError):
        parse_triage(text)


def _substitute(to):
    return {
        "decision": "substitute",
        "substitutions": [{"from": "hot-fudge-hotfix", "to": to}],
        "reasons": [],
        "customer_message": "",
    }


def test_verify_keeps_valid_substitution():
    assert verify_substitutions(_substitute("cache-miss-caramel"), "C-1001")["decision"] == "substitute"


@pytest.mark.parametrize(
    "to, customer",
    [
        ("hot-fudge-hotfix", "C-1001"),  # out of stock
        ("no-such-topping", "C-1001"),  # unknown
        ("null-pointer-nuts", "C-1003"),  # tree-nut allergy
    ],
)
def test_verify_downgrades_unsafe_substitution(to, customer):
    result = verify_substitutions(_substitute(to), customer)
    assert result["decision"] == "needs_human"
    assert result["reasons"]


def test_verify_downgrades_empty_substitution_list():
    triage = {**_substitute("cache-miss-caramel"), "substitutions": []}
    assert verify_substitutions(triage, "C-1001")["decision"] == "needs_human"


def test_route():
    assert route("ready") == route("substitute") == "orders-ready"
    assert route("needs_human") == route("garbage") == "orders-review"
