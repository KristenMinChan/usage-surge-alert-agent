"""
Tests for the PII restoration guardrail in alert_agent.py

WHY THIS EXISTS
---------------
restore_pii() swaps placeholders like __OWNER_FIRST_NAME__ back into real
values after Gemini writes the email. If Gemini ignores the placeholders and
paraphrases instead, the swap silently does nothing and a wrong email gets
sent. These tests prove the guardrail catches that.

HOW TO RUN
----------
    python test_restore_pii.py

You should see three PASS lines and "3 passed, 0 failed".

Re-run this any time you change the prompt in generate_alert_email().
A prompt edit is a code change, and this is how you find out if it broke
something.
"""

from alert_agent import restore_pii

# A realistic lookup table, matching what anonymize_row() builds.
PII_MAP = {
    "__OWNER_EMAIL__":      "sarah.chen@company.com",
    "__OWNER_FIRST_NAME__": "Sarah",
    "__WORKSPACE__":        "Finance Analytics",
    "__ITEM_NAME__":        "Q3 Revenue Model",
}

passed = 0
failed = 0


def expect_ok(description, gemini_reply):
    """This reply is fine. restore_pii should return the finished text."""
    global passed, failed
    try:
        result = restore_pii(gemini_reply, PII_MAP)
    except ValueError as error:
        failed += 1
        print(f"FAIL  {description}")
        print(f"      should have worked, but stopped with: {error}\n")
    else:
        passed += 1
        print(f"PASS  {description}")
        print(f"      result: {result}\n")


def expect_stopped(description, gemini_reply):
    """This reply is bad. restore_pii should refuse to return it."""
    global passed, failed
    try:
        result = restore_pii(gemini_reply, PII_MAP)
    except ValueError as error:
        passed += 1
        print(f"PASS  {description}")
        print(f"      correctly stopped: {error}\n")
    else:
        failed += 1
        print(f"FAIL  {description}")
        print(f"      no error raised. This would have been sent:")
        print(f"      {result}\n")


print("Testing the PII restoration guardrail\n")

# 1. The everyday case. Gemini followed instructions.
#    This must keep working, or the guardrail would block good emails.
expect_ok(
    "Gemini used all three placeholders",
    "Hi __OWNER_FIRST_NAME__, your __ITEM_NAME__ in __WORKSPACE__ "
    "used 3.2x its normal capacity this week.",
)

# 2. The original bug. Gemini paraphrased the greeting instead of using
#    the placeholder, so the real name never gets substituted in.
expect_stopped(
    "Gemini paraphrased the greeting (the original bug)",
    "Hi there, your __ITEM_NAME__ in __WORKSPACE__ "
    "used 3.2x its normal capacity this week.",
)

# 3. Gemini used all three correctly but invented a fourth placeholder.
#    Check 1 sees nothing wrong. Only the leftover scan catches this.
expect_stopped(
    "Gemini invented a placeholder we never defined",
    "Hi __OWNER_FIRST_NAME__, your __ITEM_NAME__ in __WORKSPACE__ "
    "is owned by __DEPARTMENT__.",
)

print(f"{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
