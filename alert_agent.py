# ============================================================
# Automating Min - Day 2
# Usage Surge Alert Agent — with PII Tokenization
# ============================================================
# NEW IN DAY 2:
# PII tokenization added before any data is sent to AI.
# Real names, emails, and workspace identifiers are replaced
# with placeholders before transmission to Gemini.
# Values are restored locally after AI responds.
# Gemini never sees real PII at any point.
#
# Token format: __TOKEN__ (double underscore)
# Chosen because AI models reliably preserve this format
# without reformatting or interpreting it.
#
# Current AI: Google Gemini (free tier)
# To switch to Claude (Anthropic) later:
#   1. pip install anthropic
#   2. Replace generate_alert_email() with:
#      import anthropic
#      client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
#      message = client.messages.create(
#          model="claude-sonnet-4-6",
#          max_tokens=1024,
#          messages=[{"role": "user", "content": prompt}]
#      )
#      return message.content[0].text
# ============================================================

import csv
import os
from datetime import datetime
from dotenv import load_dotenv
from google import genai

load_dotenv()

# --- CONFIGURATION ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
SURGE_THRESHOLD = 2.0
DATA_FILE = "data/capacity_data.csv"
OUTPUT_FILE = "outputs/surge_alerts.txt"
RESOURCE_UNIT_LABEL = "Usage Units"

# --- SETUP GEMINI ---
client = genai.Client(api_key=GEMINI_API_KEY)


# ============================================================
# DAY 2: PII TOKENIZATION FUNCTIONS
# ============================================================

def extract_first_name(email):
    """
    Extract first name from email address locally.
    Example: sarah.chen@company.com → Sarah
    This extraction happens on your machine — never sent to AI.
    """
    local_part = email.split("@")[0]
    first = local_part.split(".")[0]
    return first.capitalize()


def anonymize_row(row):
    """
    Replace all PII fields with __TOKEN__ placeholders.
    Returns anonymized row safe to send to AI,
    and pii_map to restore real values after.

    Token format: __TOKEN__ (double underscore each side)
    AI models preserve this format reliably without reformatting.

    PII protected:
      - Owner email address
      - Owner first name (extracted from email locally)
      - Workspace name
      - Item name

    NOT tokenized (analytical context Gemini needs):
      - Usage numbers, surge ratio, failed count,
        item size, overloaded minutes, item type
    """
    first_name = extract_first_name(row["owner_email"])

    pii_map = {
        "__OWNER_EMAIL__":      row["owner_email"],
        "__OWNER_FIRST_NAME__": first_name,
        "__WORKSPACE__":        row["workspace"],
        "__ITEM_NAME__":        row["item_name"],
    }

    anonymized = row.copy()
    anonymized["owner_email"] = "__OWNER_EMAIL__"
    anonymized["workspace"]   = "__WORKSPACE__"
    anonymized["item_name"]   = "__ITEM_NAME__"

    return anonymized, pii_map


def restore_pii(text, pii_map):
    """
    Swap all __TOKEN__ placeholders back to real values.
    Runs entirely on your machine after AI responds.
    Real values never left your system.
    """
    for token, real_value in pii_map.items():
        text = text.replace(token, real_value)
    return text


# ============================================================
# CORE PIPELINE FUNCTIONS
# ============================================================

def detect_surges(filepath):
    """
    Read CSV and return rows where usage this week
    is a sudden surge compared to the prior 2-week average.
    """
    surges = []

    with open(filepath, newline="") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            usage_this_week     = float(row["usage_this_week"])
            usage_last_week     = float(row["usage_last_week"])
            usage_two_weeks_ago = float(row["usage_two_weeks_ago"])

            two_week_avg = (usage_last_week + usage_two_weeks_ago) / 2

            if two_week_avg > 0:
                surge_ratio = usage_this_week / two_week_avg
                if surge_ratio >= SURGE_THRESHOLD:
                    row["surge_ratio"]  = round(surge_ratio, 1)
                    row["two_week_avg"] = round(two_week_avg, 0)
                    surges.append(row)

    return surges


def generate_alert_email(row):
    """
    DAY 2 UPDATE:
    Anonymize PII before sending to Gemini.
    Restore real values after Gemini responds.
    Gemini only ever sees __TOKEN__ placeholders.
    """

    # Step 1: Anonymize — real values stay on your machine
    anonymized_row, pii_map = anonymize_row(row)

    # Step 2: Build prompt with anonymized data only
    prompt = f"""
You are an AI assistant helping an operations team notify resource owners
about sudden increases in usage unit consumption.

Write a professional, friendly alert email to the resource owner.

IMPORTANT: The following placeholders represent sensitive information.
Use them exactly as written — do not modify, remove, or reformat them:
- __OWNER_FIRST_NAME__ = the owner's first name (use in greeting)
- __WORKSPACE__ = the workspace name
- __ITEM_NAME__ = the item name

Resource details:
- Workspace: __WORKSPACE__
- Item Name: __ITEM_NAME__
- Item Type: {anonymized_row['item_kind']}
- Usage This Week: {anonymized_row['usage_this_week']} {RESOURCE_UNIT_LABEL}
- Average Usage (prior 2 weeks): {anonymized_row['two_week_avg']} {RESOURCE_UNIT_LABEL}
- Surge: {anonymized_row['surge_ratio']}x higher than normal
- Failed Operations: {anonymized_row['failed_count']}
- Item Size: {anonymized_row['item_size_gb']} GB
- Overloaded Minutes: {anonymized_row['overloaded_minutes']}

The email should:
1. Open with "Hi __OWNER_FIRST_NAME__," — use the placeholder exactly
2. Reference __WORKSPACE__ and __ITEM_NAME__ naturally in the body
3. Show their specific numbers clearly
4. Suggest 2-3 things to investigate based on item type and data
5. Ask them to reply if they need help
6. Be concise — under 150 words

Sign off as: The Operations Team
"""

    # Step 3: Send anonymized prompt to Gemini
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )

    # Step 4: Restore real PII values locally before saving
    email_with_pii = restore_pii(response.text, pii_map)
    return email_with_pii


def save_alerts(surges, output_path):
    """
    Generate and save alert emails for all flagged resources.
    Each email separated clearly for human review before sending.
    """
    os.makedirs("outputs", exist_ok=True)

    with open(output_path, "w") as f:
        f.write("USAGE SURGE ALERT EMAILS\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"Flagged resources: {len(surges)}\n")
        f.write(f"Surge threshold: {SURGE_THRESHOLD}x above 2-week average\n")
        f.write("PII protection: tokenized before AI transmission\n")
        f.write("=" * 60 + "\n\n")

        for i, row in enumerate(surges, 1):
            print(f"Generating email {i}/{len(surges)}: {row['workspace']}...")

            email = generate_alert_email(row)

            f.write(f"EMAIL {i}: {row['workspace']}\n")
            f.write(f"To: {row['owner_email']}\n")
            f.write(f"Surge: {row['surge_ratio']}x normal | ")
            f.write(f"Usage This Week: {row['usage_this_week']} {RESOURCE_UNIT_LABEL} | ")
            f.write(f"Avg Prior 2 Weeks: {row['two_week_avg']} {RESOURCE_UNIT_LABEL}\n")
            f.write("-" * 60 + "\n")
            f.write(email)
            f.write("\n" + "=" * 60 + "\n\n")

    print(f"\nDone! {len(surges)} alert emails saved to {output_path}")


# --- MAIN ---
if __name__ == "__main__":
    print("Scanning resource usage data for surges...")
    print("PII tokenization active — real values protected\n")

    surges = detect_surges(DATA_FILE)

    if not surges:
        print("No surges detected. All resources within normal range.")
    else:
        print(f"Found {len(surges)} resource(s) with sudden usage surges:")
        for s in surges:
            print(f"   - {s['workspace']}: {s['surge_ratio']}x normal usage")

        print("\nAnonymizing PII before AI transmission...")
        print("Generating alert emails with AI...\n")
        save_alerts(surges, OUTPUT_FILE)

        print("\nPII restored locally. Gemini never saw real names or emails.")