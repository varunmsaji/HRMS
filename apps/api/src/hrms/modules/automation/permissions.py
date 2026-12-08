"""Permission codes owned by the Automation Centre.

`AUTOMATION.MANAGE` creates, edits, enables, disables and retries company automation rules; it is
held by the company administrator. `AUTOMATION.VIEW` reads the template library, rules, run history
and dry-run results; the company administrator and the system HR administrator hold it. Both are
company-scope only: a caller limited to assigned branches is refused (`router.py`), because a rule
acts across the whole company and its history names people from every branch.
"""

AUTOMATION_VIEW = "AUTOMATION.VIEW"
AUTOMATION_MANAGE = "AUTOMATION.MANAGE"

AUTOMATION_PERMISSIONS = [
    (AUTOMATION_VIEW, "AUTOMATION", "View automation rules, run history and dry-run results"),
    (
        AUTOMATION_MANAGE,
        "AUTOMATION",
        "Create, edit, enable, disable and retry company automation rules",
    ),
]
