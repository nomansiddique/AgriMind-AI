"""AgriMind daily harvest-alert worker.

Runs on GitHub Actions every morning. Reads registered alerts from
Supabase (secret key, server-side only), checks each city's forecast,
and emails the farmer when bad weather threatens a near harvest.

Required environment / GitHub secrets:
  SUPABASE_SECRET_KEY  - Supabase secret key (never in code)
  RESEND_API_KEY       - Resend API key for sending email
Optional:
  ALERT_FROM_EMAIL     - sender (default onboarding@resend.dev for tests)
  DRY_RUN=1            - print decisions without sending email
"""
import os
from datetime import date

import requests

from agrimind_core import harvest_risk

SUPABASE_URL = os.environ.get(
    "SUPABASE_URL", "https://ngynvdkfppdactbeojox.supabase.co").rstrip("/")


def fetch_alerts():
    key = os.environ["SUPABASE_SECRET_KEY"]
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    r = requests.get(f"{SUPABASE_URL}/rest/v1/alerts",
                     params={"select": "email,city,crop,harvest_date"},
                     headers=headers, timeout=20)
    if r.status_code != 200:
        kind = "secret" if key.startswith("sb_secret_") else \
            "publishable" if key.startswith("sb_publishable_") else "other"
        raise RuntimeError(
            f"Supabase alerts fetch failed: HTTP {r.status_code} "
            f"(key type: {kind}) body: {r.text[:300]}")
    return r.json()


def send_email(to_email, subject, body):
    if os.environ.get("DRY_RUN") == "1":
        print(f"[DRY RUN] To {to_email}: {subject}\n{body}")
        return
    r = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}",
                 "Content-Type": "application/json"},
        json={"from": os.environ.get("ALERT_FROM_EMAIL",
                                     "AgriMind AI <onboarding@resend.dev>"),
              "to": [to_email], "subject": subject, "text": body},
        timeout=20)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Resend send failed: HTTP {r.status_code} "
                           f"body: {r.text[:300]}")
    print(f"Email sent to {to_email}")


def main():
    alerts = fetch_alerts()
    print(f"{len(alerts)} registered alert(s)")
    real = [a for a in alerts if not a["email"].endswith(".local")]
    if os.environ.get("TEST_EMAIL") == "1" and real:
        send_email(real[-1]["email"], "✅ AgriMind AI alert test",
                   "Assalam-o-Alaikum,\n\nThis is a test from AgriMind AI. "
                   "Your harvest email alerts are working. We will email you "
                   "when bad weather threatens your harvest.\n\n"
                   "— AgriMind AI · Grow Smarter. Farm Better.")
    for a in alerts:
        harvest = date.fromisoformat(a["harvest_date"])
        if harvest < date.today():
            print(f"Skip past harvest: {a['email']} {a['harvest_date']}")
            continue
        risk = harvest_risk(a["city"], harvest)
        print(a["email"], a["city"], risk["level"], risk["message"])
        if risk["level"] == "high":
            body = (
                f"Assalam-o-Alaikum,\n\n"
                f"AgriMind AI harvest alert for {a['city']} ({a['crop']}):\n"
                f"{risk['message']}\n\n"
                f"Expected harvest date: {a['harvest_date']}\n"
                f"If your crop is ripe, harvesting early can save it from "
                f"rain/wind damage. Please confirm with local conditions "
                f"before deciding.\n\n"
                f"— AgriMind AI · Grow Smarter. Farm Better.\n"
                f"https://agrimind-ai-pk.streamlit.app")
            send_email(a["email"],
                       "⚠️ AgriMind Alert: Bad weather may threaten your harvest",
                       body)


if __name__ == "__main__":
    main()
