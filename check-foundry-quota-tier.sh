#!/usr/bin/env bash
set -euo pipefail

# Show usage for help requests or when more than one argument is supplied.
if [[ $# -gt 1 || ${1:-} == "-h" || ${1:-} == "--help" ]]; then
  echo "Usage: $0 [subscription-id]"
  echo "Uses the current Azure CLI subscription when no ID is supplied."
  [[ $# -le 1 ]] && exit 0 || exit 1
fi

subscription_id="${1:-$(az account show --query id -o tsv)}"
if [[ ! "$subscription_id" =~ ^[[:xdigit:]]{8}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{4}-[[:xdigit:]]{12}$ ]]; then
  echo "Error: expected a valid Azure subscription ID." >&2
  exit 1
fi

token="$(az account get-access-token --subscription "$subscription_id" \
  --resource https://management.azure.com --query accessToken -o tsv)"

curl --silent --show-error --fail-with-body -X GET \
  "https://management.azure.com/subscriptions/$subscription_id/providers/Microsoft.CognitiveServices/quotaTiers?api-version=2025-10-01-preview" \
  -H "Authorization: Bearer $token" \
  -H "Content-Type: application/json"
echo
