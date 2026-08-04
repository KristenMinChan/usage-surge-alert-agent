# ============================================================
# Automating Min - Day 3
# Usage Surge Alert Agent — with Email Delivery
# ============================================================
# NEW IN DAY 3:
# Individual pre-addressed HTML emails sent to operator inbox.
# One email per flagged resource, ready to forward to owner.
# Human reviews, edits if needed, forwards to send.
# Nothing reaches the owner without operator action.
# Markdown bold converted to HTML for proper email rendering.
#
# DAY 2: PII tokenization — real values never transmitted to AI
# DAY 1: Surge detection + AI email drafting
#
# Current AI: Google Gemini (free tier)
# To switch to Claude (Anthropic) later:
#   1. pip install anthropic
#   2. Replace generate_alert_email() AI section with:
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
import re
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv
from google import genai

load_dotenv()

# --- CONFIGURATION ---
GEMINI_API_KEY      = os.getenv("GEMINI_API_KEY")
GMAIL_SENDER        = os.getenv("GMAIL_SENDER")
GMAIL_PASSWORD      = os.getenv("GMAIL_APP_PASSWORD")
OPERATOR_EMAIL      = os.getenv("GMAIL_SENDER")
SURGE_THRESHOLD     = 2.0
DATA_FILE           = "data/capacity_data.csv"
OUTPUT_FILE         = "outputs/surge_alerts.txt"
RESOURCE_UNIT_LABEL = "Usage Units"

# --- SETUP GEMINI ---
client = genai.Client(api_key=GEMINI_API_KEY)


# ============================================================
# PII TOKENIZATION FUNCTIONS (Day 2)
# ============================================================

def extract_first_name(email):
    local_part = email.split("@")[0]
    first = local_part.split(".")[0]
    return first.capitalize()


def anonymize_row(row):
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


# Placeholders the prompt instructs the model to use in the email body.
# __OWNER_EMAIL__ is deliberately absent: it goes in the subject and header,
# never the body, so requiring it here would fail on every run.
REQUIRED_TOKENS = ("__OWNER_FIRST_NAME__", "__WORKSPACE__", "__ITEM_NAME__")


def restore_pii(text, pii_map):
    # Check before replacing — afterwards the tokens are gone by design, so
    # "was replaced" and "was never there" become indistinguishable.
    missing = [token for token in REQUIRED_TOKENS if token not in text]
    if missing:
        raise ValueError(f"AI did not use these placeholders: {missing}")

    for token, real_value in pii_map.items():
        text = text.replace(token, real_value)

    leftover = re.findall(r"__[A-Za-z0-9_]+__", text)
    if leftover:
        raise ValueError(f"Placeholders left in the email: {leftover}")

    return text


# ============================================================
# UTILITY FUNCTIONS (Day 3)
# ============================================================

def convert_markdown_bold(text):
    return re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text)


def convert_markdown_bullets(text):
    lines = text.split('\n')
    result = []
    in_list = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith('* ') or stripped.startswith('- '):
            if not in_list:
                result.append('<ul style="margin: 8px 0; padding-left: 20px;">')
                in_list = True
            item = stripped[2:]
            item = convert_markdown_bold(item)
            result.append(f'<li style="margin: 4px 0;">{item}</li>')
        else:
            if in_list:
                result.append('</ul>')
                in_list = False
            if stripped:
                converted = convert_markdown_bold(stripped)
                result.append(f'<p style="margin: 8px 0;">{converted}</p>')

    if in_list:
        result.append('</ul>')

    return '\n'.join(result)


# ============================================================
# CORE PIPELINE FUNCTIONS
# ============================================================

def detect_surges(filepath):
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
    anonymized_row, pii_map = anonymize_row(row)
    prompt = f"""
You are an AI assistant helping an operations team notify resource owners
about sudden increases in usage unit consumption.

Write a professional, friendly alert email to the resource owner.

IMPORTANT: Use these placeholders exactly as written:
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
7. Use **bold** for key numbers and item names

Sign off as: The Operations Team
"""
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return restore_pii(response.text, pii_map)
# ============================================================
# EMAIL DELIVERY FUNCTIONS (Day 3)
# ============================================================

def build_alert_html(row, email_body):
    formatted_body = convert_markdown_bullets(email_body)

    html = f"""
    <html>
    <body style="font-family: Arial, sans-serif; max-width: 700px;
                 margin: 0 auto; padding: 20px;">

      <!-- Operator review banner -->
      <div style="background: #FFF3CD; border: 1px solid #FFC107;
                  border-radius: 6px; padding: 12px 16px;
                  margin-bottom: 24px;">
        <strong>⚠️ REVIEW REQUIRED</strong><br>
        <span style="font-size: 13px;">
          This alert is ready to forward to
          <strong>{row['owner_email']}</strong>.<br>
          Review the email below. Edit if needed.
          Forward to send. Delete to cancel.
        </span>
      </div>

      <!-- Alert metadata -->
      <div style="background: #F8F9FA; border-radius: 6px;
                  padding: 12px 16px; margin-bottom: 24px;
                  font-size: 13px; color: #555;">
        <strong>Workspace:</strong> {row['workspace']}<br>
        <strong>Item:</strong> {row['item_name']}
                               ({row['item_kind']})<br>
        <strong>Surge:</strong>
                 <span style="color: #D9534F; font-weight: bold;">
                 {row['surge_ratio']}x normal</span><br>
        <strong>Usage this week:</strong>
                 {row['usage_this_week']} {RESOURCE_UNIT_LABEL}<br>
        <strong>2-week average:</strong>
                 {row['two_week_avg']} {RESOURCE_UNIT_LABEL}<br>
        <strong>Failed operations:</strong>
                 {row['failed_count']}<br>
        <strong>Overloaded minutes:</strong>
                 {row['overloaded_minutes']}
      </div>

      <!-- Divider -->
      <hr style="border: none; border-top: 1px solid #DDD;
                 margin: 24px 0;">

      <!-- Email body for forwarding -->
      <div style="font-size: 15px; line-height: 1.6; color: #333;">
        {formatted_body}
      </div>

      <!-- Footer -->
      <hr style="border: none; border-top: 1px solid #DDD;
                 margin: 24px 0;">
      <div style="font-size: 11px; color: #999;">
        Generated by Usage Surge Alert Agent — Automating Min<br>
        {datetime.now().strftime('%Y-%m-%d %H:%M')} |
        PII tokenized before AI transmission
      </div>

    </body>
    </html>
    """
    return html


def send_alert_email(row, email_body, smtp_server):
    msg = MIMEMultipart("alternative")
    msg["From"]    = GMAIL_SENDER
    msg["To"]      = OPERATOR_EMAIL
    msg["Subject"] = (
        f"[REVIEW] {row['workspace']} — "
        f"{row['surge_ratio']}x surge | "
        f"Forward to: {row['owner_email']}"
    )
    html_content = build_alert_html(row, email_body)
    msg.attach(MIMEText(html_content, "html"))
    smtp_server.sendmail(GMAIL_SENDER, OPERATOR_EMAIL, msg.as_string())
    print(f"   Sent to inbox: {row['workspace']}")


def send_all_alerts(surges, email_bodies):
    print("\nConnecting to Gmail SMTP...")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp_server:
        smtp_server.login(GMAIL_SENDER, GMAIL_PASSWORD)
        print("Connected. Sending alert emails to your inbox...\n")
        for row, email_body in zip(surges, email_bodies):
            send_alert_email(row, email_body, smtp_server)
    print(f"\nDone! {len(surges)} alert emails sent to {OPERATOR_EMAIL}")
    print("Review each email, edit if needed, forward to send.")


def save_alerts(surges, email_bodies, output_path):
    os.makedirs("outputs", exist_ok=True)
    with open(output_path, "w") as f:
        f.write("USAGE SURGE ALERT EMAILS\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"Flagged resources: {len(surges)}\n")
        f.write(f"Surge threshold: {SURGE_THRESHOLD}x above 2-week average\n")
        f.write("PII protection: tokenized before AI transmission\n")
        f.write("=" * 60 + "\n\n")
        for row, email_body in zip(surges, email_bodies):
            f.write(f"EMAIL: {row['workspace']}\n")
            f.write(f"To: {row['owner_email']}\n")
            f.write(f"Surge: {row['surge_ratio']}x normal | ")
            f.write(f"Usage: {row['usage_this_week']} {RESOURCE_UNIT_LABEL} | ")
            f.write(f"Avg: {row['two_week_avg']} {RESOURCE_UNIT_LABEL}\n")
            f.write("-" * 60 + "\n")
            f.write(email_body)
            f.write("\n" + "=" * 60 + "\n\n")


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

        print("\nAnonymizing PII and generating alert emails with AI...")
        email_bodies = []
        for i, row in enumerate(surges, 1):
            print(f"   Generating email {i}/{len(surges)}: "
                  f"{row['workspace']}...")
            email_bodies.append(generate_alert_email(row))

        save_alerts(surges, email_bodies, OUTPUT_FILE)
        print(f"\nBackup saved to {OUTPUT_FILE}")

        send_all_alerts(surges, email_bodies)

        print("\nPII restored locally. Gemini never saw real names or emails.")
