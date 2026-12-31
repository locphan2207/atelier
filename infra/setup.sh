#!/usr/bin/env bash
# Configure Atelier's monthly Google Cloud Billing budget alert. Safe to run more than once.
#
# Optional environment variables:
#   PROJECT_ID           Google Cloud project ID (default: atelier-living-art)
#   BILLING_ACCOUNT      Cloud Billing account ID or billingAccounts/<id>
#                        (default: 01B503-1B754E-1E8426)
#   BUDGET_AMOUNT_USD    Monthly budget alert amount in whole USD (default: 25)
#   BUDGET_DISPLAY_NAME  Display name for the budget (default: "Atelier $<amount> monthly alert")

set -euo pipefail

PROJECT_ID="${PROJECT_ID:-atelier-living-art}"
BILLING_ACCOUNT="${BILLING_ACCOUNT:-01B503-1B754E-1E8426}"
BILLING_ACCOUNT="${BILLING_ACCOUNT#billingAccounts/}"
BUDGET_AMOUNT_USD="${BUDGET_AMOUNT_USD:-25}"
BUDGET_DISPLAY_NAME="${BUDGET_DISPLAY_NAME:-Atelier \$${BUDGET_AMOUNT_USD} monthly alert}"

if ! [[ "${BUDGET_AMOUNT_USD}" =~ ^[0-9]+$ ]] || [[ "${BUDGET_AMOUNT_USD}" -le 0 ]]; then
  echo "Error: BUDGET_AMOUNT_USD must be a positive integer (got '${BUDGET_AMOUNT_USD}')." >&2
  exit 1
fi

echo "==> Resolving project number for ${PROJECT_ID}..."
PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" \
  --format="value(projectNumber)" \
  --quiet)"

if [[ -z "${PROJECT_NUMBER}" ]]; then
  echo "Error: could not resolve projectNumber for ${PROJECT_ID}." >&2
  exit 1
fi

echo "==> Ensuring Cloud Billing Budget API is enabled on ${PROJECT_ID}..."
if gcloud services list \
  --enabled \
  --project="${PROJECT_ID}" \
  --limit=500 \
  --format="value(config.name)" \
  --quiet | grep -qx "billingbudgets.googleapis.com"; then
  echo "    billingbudgets.googleapis.com already enabled."
else
  CLOUDSDK_CORE_INTERACTIVE_UX_STYLE=OFF gcloud services enable billingbudgets.googleapis.com \
    --project="${PROJECT_ID}" \
    --quiet
  echo "    Enabled billingbudgets.googleapis.com."
fi

echo "==> Ensuring \$${BUDGET_AMOUNT_USD}/month billing alert on ${PROJECT_ID} (billingAccounts/${BILLING_ACCOUNT})..."
PROJECT_ID="${PROJECT_ID}" \
PROJECT_NUMBER="${PROJECT_NUMBER}" \
BILLING_ACCOUNT="${BILLING_ACCOUNT}" \
BUDGET_AMOUNT_USD="${BUDGET_AMOUNT_USD}" \
BUDGET_DISPLAY_NAME="${BUDGET_DISPLAY_NAME}" \
python3 - <<'PY'
import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

project_id = os.environ["PROJECT_ID"]
project_number = os.environ["PROJECT_NUMBER"]
billing_account = os.environ["BILLING_ACCOUNT"]
budget_amount_usd = os.environ["BUDGET_AMOUNT_USD"]
budget_display_name = os.environ["BUDGET_DISPLAY_NAME"]

def resolve_token() -> str:
    direct = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN", "").strip()
    if direct:
        return direct
    token_file = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN_FILE", "").strip()
    if token_file and Path(token_file).exists():
        content = Path(token_file).read_text(encoding="utf-8").strip()
        if content:
            return content
    return subprocess.check_output(
        ["gcloud", "auth", "print-access-token", "--quiet"], text=True
    ).strip()

token = resolve_token()
base_url = (
    f"https://billingbudgets.googleapis.com/v1/billingAccounts/"
    f"{urllib.parse.quote(billing_account, safe='')}/budgets"
)
base_headers = {
    "Authorization": f"Bearer {token}",
    "X-Goog-User-Project": project_id,
    "Content-Type": "application/json; charset=utf-8",
}

def api_call(method: str, url: str, body: dict | None = None) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=base_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        err.close()
        raise SystemExit(
            f"Billing Budget API {method} failed (HTTP {err.code}): {detail}"
        )

budgets: list[dict] = []
page_token = None
while True:
    url = base_url
    if page_token:
        url = f"{base_url}?{urllib.parse.urlencode({'pageToken': page_token})}"
    resp = api_call("GET", url)
    budgets.extend(resp.get("budgets", []))
    page_token = resp.get("nextPageToken")
    if not page_token:
        break

project_refs = {f"projects/{project_id}", f"projects/{project_number}"}

def matches_project(budget: dict) -> bool:
    projects = budget.get("budgetFilter", {}).get("projects", [])
    return len(projects) == 1 and projects[0] in project_refs

existing = next(
    (
        b
        for b in budgets
        if matches_project(b)
        and not b.get("budgetFilter", {}).get("services")
        and (
            b.get("displayName") == budget_display_name
            or str(b.get("amount", {}).get("specifiedAmount", {}).get("units", "")) == budget_amount_usd
        )
    ),
    None,
)

if existing is not None:
    print(f"    Budget alert already exists: {existing.get('displayName')} ({existing.get('name')})")
else:
    created = api_call(
        "POST",
        base_url,
        {
            "displayName": budget_display_name,
            "budgetFilter": {
                "projects": [f"projects/{project_id}"],
                "calendarPeriod": "MONTH",
            },
            "amount": {"specifiedAmount": {"units": budget_amount_usd, "nanos": 0}},
            "thresholdRules": [
                {"thresholdPercent": 0.5, "spendBasis": "CURRENT_SPEND"},
                {"thresholdPercent": 0.8, "spendBasis": "CURRENT_SPEND"},
                {"thresholdPercent": 1.0, "spendBasis": "CURRENT_SPEND"},
            ],
            "notificationsRule": {"enableProjectLevelRecipients": True},
        },
    )
    print(f"    Created budget alert: {created.get('displayName')} ({created.get('name')})")
PY

echo "==> Billing budget setup complete."
