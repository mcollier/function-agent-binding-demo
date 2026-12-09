---
name: froyo-menu-policy
description: Froyo menu rules - topping limits, allergen pairings, and substitution rules. Load this before validating or triaging any froyo order.
---

# Froyo menu policy

## Sizes
`bit`, `byte`, `kilobyte`, `megabyte`.

## Topping limit
- At most **3 toppings** per order. More than 3 is a **stack overflow** and the order needs a human.

## Allergens
Each menu item carries allergens (also returned by the inventory tools):

| Item                                                   | Allergens      |
| ------------------------------------------------------ | -------------- |
| mint-condition, vanilla-exception, recursive-raspberry | dairy          |
| peanut-butter-protocol                                 | dairy, peanuts |
| cookie-container                                       | dairy, gluten  |
| fresh-branch-berries, merge-conflict-sprinkles         | none           |
| hot-fudge-hotfix, cache-miss-caramel                   | dairy          |
| null-pointer-nuts                                      | tree-nuts      |
| commit-crumble-cookies                                 | gluten, dairy  |

An order has an **allergen conflict** if any item's allergen appears in the customer's allergies on file. A conflict is never substituted around; it always needs a human.

Cross-contact pairing: `peanut-butter-protocol` must not be combined with `null-pointer-nuts` (nut cross-contact); such an order needs a human.

## Substitution rules
- Substitute only an item that is **in stock** (verify with the inventory tools).
- Flavors may only be replaced by another flavor; toppings only by another topping.
- A substitute must not introduce an allergen from the customer's allergies on file, and must respect their dietary preferences.
- Preferred swaps:
  - `hot-fudge-hotfix` -> `cache-miss-caramel`
  - `recursive-raspberry` -> `mint-condition`
  - `peanut-butter-protocol` -> `cookie-container`
  - `commit-crumble-cookies` -> `merge-conflict-sprinkles`
- If no in-stock substitute satisfies these rules, the order needs a human.
- Never substitute to get around the topping limit.
