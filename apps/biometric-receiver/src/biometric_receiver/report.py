"""`python -m biometric_receiver.report`: what has arrived. Prints no user IDs or punch times."""

import os
import sqlite3

path = os.environ.get("BIOMETRIC_DATABASE_PATH", "/data/receiver.db")
db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

print("Distinct events:", *db.execute("SELECT count(*) FROM event").fetchone())
print("  of which signed:", *db.execute("SELECT count(authenticated_at) FROM event").fetchone())
print("\nRequests by result (kind, reason, device, status, count, last seen):")
for row in db.execute(
    "SELECT kind, coalesce(reason, '-'), coalesce(device_id, '-'), response_status, count(*), "
    "max(received_at) FROM request GROUP BY 1, 2, 3, 4 ORDER BY 6 DESC LIMIT 50"
):
    print("  ", *row)
print(
    "\nLatest 20 (time, kind, reason, headers, other headers, size, field names, unknown fields):"
)
for row in db.execute(
    "SELECT received_at, kind, coalesce(reason, '-'), headers_json, other_headers, body_size, "
    "named_fields_json, unknown_fields FROM request ORDER BY id DESC LIMIT 20"
):
    print("  ", *row)
