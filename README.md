# Azure Functions - Agent Binding Demo

Azure Functions (Python) demo of an agent binding. `azd provision` creates the Azure resources (Foundry, Application Insights, storage queues) from Bicep; the Function app itself currently runs locally.

## How it works

A message on the `froyo-orders` storage queue triggers `triage_order` (`src/function_app.py`):

1. `prepare_order` (`src/orders.py`) validates and canonicalises the order. Malformed orders go straight to `orders-review`.
2. `order_agent.run()` runs the `froyo-order-triage` agent (`src/froyo-order-triage.agent.md`), which uses:
   - the `froyo-menu-policy` agent skill (`src/skills/`) for topping limits, allergens and substitutions
   - a local tool, `get_customer_profile` (`src/customers.py`, hard-coded data)
   - an inventory MCP server (`check_stock`, `list_in_stock`) hosted by this same Function app and referenced from `src/mcp.json`. The full inventory is also exposed as the MCP resource `inventory://froyo`.
3. The function, not the agent, routes the result: `ready` and `substitute` go to `orders-ready`; `needs_human` (or an unusable agent reply) goes to `orders-review`.

## Getting Started

### Prerequisites

- Python 3.13+, Azure Functions Core Tools, Node.js (for Azurite) and Azure CLI
- A Microsoft Foundry project with a model deployment. Run `az login` with an identity that can access the project.

### Configure

Create `src/local.settings.json` (it is gitignored, so it isn't in a fresh clone):

```json
{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "FOUNDRY_PROJECT_ENDPOINT": "https://<resource>.services.ai.azure.com/api/projects/<project>",
    "FOUNDRY_MODEL": "gpt-4.1-mini",
    "INVENTORY_MCP_URL": "http://localhost:7071/runtime/webhooks/mcp"
  }
}
```

`INVENTORY_MCP_URL` is where `src/mcp.json` finds the inventory MCP server, which is hosted by this same app.

### Run locally

In one terminal, start Azurite:

```sh
npx azurite --silent --location /tmp/azurite
```

In another, start the Function app:

```sh
cd src
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
func start
```

Send an order (Azure Storage queue messages must be base64 encoded):

```sh
az storage queue create -n froyo-orders --connection-string UseDevelopmentStorage=true
az storage message put -q froyo-orders --connection-string UseDevelopmentStorage=true \
  --content "$(base64 -w0 order.json)"
```

Messages that aren't base64 encoded fail to decode and end up in the `froyo-orders-poison` queue.

Read the results (the output queues are created on first write):

```sh
az storage message peek -q orders-ready --connection-string UseDevelopmentStorage=true
az storage message peek -q orders-review --connection-string UseDevelopmentStorage=true
```

The message `content` is base64 encoded. Decode it with `base64 -d`.

### Sample order

Save this as `order.json` and send it with the command above:

```json
{
  "order_id": "ORD-1001",
  "customer": { "id": "C-1001", "name": "Ada Lovelace", "email": "ada@example.com" },
  "item": {
    "size": "kilobyte",
    "flavor": "vanilla-exception",
    "toppings": ["fresh-branch-berries", "hot-fudge-hotfix"]
  },
  "payment": { "method": "card", "last4": "4242", "total": 7.49 },
  "notes": "Extra napkins please, I'm debugging in the car."
}
```

| Field | Meaning |
| --- | --- |
| `order_id` | Required, non-empty. |
| `customer.id` | Required. Used to look up allergies and dietary preferences (`C-1001`, `C-1002` and `C-1003` exist). |
| `customer.name`, `customer.email` | Ignored. They are dropped before the model sees the order. |
| `item.size` | Required: `bit`, `byte`, `kilobyte` or `megabyte`. |
| `item.flavor` | Required menu id: `mint-condition`, `peanut-butter-protocol`, `vanilla-exception`, `recursive-raspberry` or `cookie-container`. |
| `item.toppings` | List of menu ids. More than 3 needs a human. |
| `payment.total` | Required, not negative. `method` and `last4` are dropped. |
| `notes` | Optional, capped at 500 characters. The agent treats it as data. Instructions in it send the order to review. |

What happens: `hot-fudge-hotfix` is out of stock, so the agent swaps it for an in-stock topping such as `cache-miss-caramel`. The result is `substitute`, and the output goes to `orders-ready`. It includes the `substitutions`, `reasons` and a short `customer_message`. The napkins note is a harmless request, so it doesn't trigger review.

Other outcomes: customer `C-1002` has a peanut allergy, so ordering `peanut-butter-protocol` gives `needs_human` on `orders-review`. A message that fails validation also goes to `orders-review` without calling the agent. See [samples.md](samples.md) for ten more orders with expected results.

### Tests

```sh
pip install pytest && python -m pytest src/test_orders.py   # from the venv with requirements installed
```

### Infrastructure

`azd provision` runs `infra/main.bicep`, which creates Foundry, Application Insights and a storage account with the three queues. It doesn't create a Function App yet, so there is nothing to `azd deploy`.