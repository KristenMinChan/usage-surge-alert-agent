# ============================================================
# Automating Min - Day 1
# Usage Surge Alert Agent
# ============================================================
# Detects sudden spikes in resource usage and generates
# contextual alert emails using AI.
#
# Applicable to any shared resource system:
# - Cloud compute units (AWS, Azure, GCP)
# - Snowflake credits
# - Power BI Premium Capacity
# - API rate usage
# - Any metered resource pool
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
SURGE_THRESHOLD = 2.0        # flag if this week is 2x the 2-week average
DATA_FILE = "data/capacity_data.csv"
OUTPUT_FILE = "outputs/surge_alerts.txt"
RESOURCE_UNIT_LABEL = "Usage Units"   # change this to match your resource type

# --- SETUP GEMINI ---
client = genai.Client(api_key=GEMINI_API_KEY)


# --- STEP 1: READ AND DETECT SURGES ---
def detect_surges(filepath):
    """
    Read CSV and return rows where usage this week
    is a sudden surge compared to the prior 2-week average.
    """
    surges = []

    with open(filepath, newline="") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            usage_this_week = float(row["usage_this_week"])
            usage_last_week = float(row["usage_last_week"])
            usage_two_weeks_ago = float(row["usage_two_weeks_ago"])

            two_week_avg = (usage_last_week + usage_two_weeks_ago) / 2

            if two_week_avg > 0:
                surge_ratio = usage_this_week / two_week_avg
                if surge_ratio >= SURGE_THRESHOLD:
                    row["surge_ratio"] = round(surge_ratio, 1)
                    row["two_week_avg"] = round(two_week_avg, 0)
                    surges.append(row)

    return surges


# --- STEP 2: GENERATE ALERT EMAIL WITH AI ---
def generate_alert_email(row):
    """
    Send surge data to Gemini and get a contextual,
    specific alert email draft for the resource owner.
    """

    prompt = f"""
You are an AI assistant helping an operations team notify resource owners
about sudden increases in usage unit consumption.

Write a professional, friendly alert email to the resource owner with these details:

- Workspace / Resource: {row['workspace']}
- Item Name: {row['item_name']}
- Item Type: {row['item_kind']}
- Owner Email: {row['owner_email']}
- Usage This Week: {row['usage_this_week']} {RESOURCE_UNIT_LABEL}
- Average Usage (prior 2 weeks): {row['two_week_avg']} {RESOURCE_UNIT_LABEL}
- Surge: {row['surge_ratio']}x higher than normal
- Failed Operations: {row['failed_count']}
- Item Size: {row['item_size_gb']} GB
- Overloaded Minutes: {row['overloaded_minutes']}

The email should:
1. Open warmly - a helpful heads up, not an alarm
2. Show their specific numbers clearly
3. Suggest 2-3 things they could investigate based on the item type and data
4. Ask them to reply if they need help
5. Be concise - under 150 words
6. NOT use generic language - make it specific to their resource and item type

Sign off as: The Operations Team
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text


# --- STEP 3: SAVE ALL ALERTS TO FILE ---
def save_alerts(surges, output_path):
    """
    Generate and save alert emails for all flagged resources.
    Each email is separated clearly for easy review before sending.
    """
    os.makedirs("outputs", exist_ok=True)

    with open(output_path, "w") as f:
        f.write("USAGE SURGE ALERT EMAILS\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"Flagged resources: {len(surges)}\n")
        f.write(f"Surge threshold: {SURGE_THRESHOLD}x above 2-week average\n")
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
    surges = detect_surges(DATA_FILE)

    if not surges:
        print("No surges detected this week. All resources within normal range.")
    else:
        print(f"Found {len(surges)} resource(s) with sudden usage surges:")
        for s in surges:
            print(f"   - {s['workspace']}: {s['surge_ratio']}x normal usage")

        print("\nGenerating alert emails with AI...\n")
        save_alerts(surges, OUTPUT_FILE)