#!/usr/bin/env bash
# Staff Spectrum HRMS — host-level health monitor (mission Phases 10/11, "Minimal tier").
#
# Read-only. It never restarts a container, flushes or deletes a queue, or changes data. It
# collects signals the stack already produces, decides pass/fail against provisional thresholds,
# prints ONE JSON report on stdout, and exits:
#   0 = all checks passed, 1 = at least one check failed, 2 = the monitor itself could not run.
#
# Signals:
#   * API readiness (`/health/ready`, inside the api container — no public URL needed)
#   * background jobs (`python -m hrms.ops.job_health` in the worker: scheduler heartbeat age,
#     queue depth, oldest queued message age — read-only LLEN/LINDEX)
#   * unhealthy containers, container restart counts, disk usage
#   * structured-log events in the last $HRMS_MONITOR_WINDOW (default 7m) from api, worker and beat:
#     every error-level record (`error_events`), plus named checks for what is logged below error
#     level or needs its own threshold: 5xx responses, Face++ failures, slow requests, app crashes,
#     database/limiter outages, integrity errors, security events, task failures, partial runs
#   * API processes killed by gunicorn, and 502/504 answers nginx gave without the API
#   * the biometric receiver (its own compose project), when one is installed
#   * backup logs written by infra/backup/*.sh (last SUCCESS age, FAILED after last SUCCESS)
#
# Delivery: if any check fails and HRMS_ALERT_COMMAND is set, the JSON report is piped to it on
# stdin (hrms_notify_email.py, or any script the operator provides), bounded by HRMS_ALERT_TIMEOUT
# seconds (default 30) so a hung webhook cannot wedge the timer. No destination is configured by
# default — choosing one is an open operational decision (see the execution report). The outcome
# is always stated on stderr as one JSON line: {"alert_delivery":"sent|failed|deferred|
# not_configured"}, so "nobody was told" is visible instead of silent. The first run in which
# everything passes again delivers its report too (`"ok":true`), so the command can say
# "recovered". A command that exits 75 has kept something back (a mail limit) and is called again
# on the next run. The monitor remembers only that much, in HRMS_MONITOR_STATE.
#
# HRMS_MONITOR_PING_URL (optional) is a "should hear from me every 5 minutes" address of an outside
# service. It is pinged after every completed run, and `<url>/fail` when nobody could be told about
# a failure, or part of it was held back. It is how a dead monitor, or a dead server, gets noticed.
#
# Typical cron entry (every 5 minutes, from the deployment directory):
#   */5 * * * * cd /opt/hrms && BACKUP_ROOT=/opt/hrms/backups \
#     HRMS_ALERT_COMMAND=/opt/hrms/bin/notify.sh infra/monitoring/hrms_monitor.sh >> /var/log/hrms-monitor.log 2>&1
#
# Thresholds are PROVISIONAL starting points, not calibrated values; tune them after two to four
# weeks of real baseline (docs/operations/ALERTS_AND_RUNBOOKS.md).
set -uo pipefail

# Longer than the 5 minutes between runs, so nothing falls between two of them. An event seen twice is
# mailed once (hrms_notify_email.py remembers it).
WINDOW="${HRMS_MONITOR_WINDOW:-7m}"
read -r -a COMPOSE <<< "${HRMS_COMPOSE_CMD:-docker compose -f docker-compose.prod.yml}"
DOCKER="${HRMS_DOCKER_CMD:-docker}"
PROJECT="${HRMS_COMPOSE_PROJECT:-hrms-prod}"
MAX_5XX="${HRMS_MAX_5XX:-5}"
MAX_DISK_PCT="${HRMS_MAX_DISK_PCT:-85}"
MAX_RESTARTS="${HRMS_MAX_RESTARTS:-3}"
MAX_FACE_REJECTIONS="${HRMS_MAX_FACE_REJECTIONS:-10}"
MAX_FACE_SPOOF_SIGNALS="${HRMS_MAX_FACE_SPOOF_SIGNALS:-3}"
MAX_FACE_PROVIDER_FAILURES="${HRMS_MAX_FACE_PROVIDER_FAILURES:-2}"
MAX_CLIENT_CRASHES="${HRMS_MAX_CLIENT_CRASHES:-2}"
MAX_GATEWAY_ERRORS="${HRMS_MAX_GATEWAY_ERRORS:-2}"
MAX_BIOMETRIC_REFUSED="${HRMS_MAX_BIOMETRIC_REFUSED:-5}"
# The web app stops waiting after 30 s: past that the user saw an error, whatever the API answered.
SLOW_REQUEST_MS="${HRMS_SLOW_REQUEST_MS:-30000}"
BIOMETRIC_PROJECT="${HRMS_BIOMETRIC_PROJECT:-hrms-biometric}"
STATE_FILE="${HRMS_MONITOR_STATE:-/var/lib/hrms-alerts/monitor-failing}"
PING_URL="${HRMS_MONITOR_PING_URL:-}"
MAX_BACKUP_AGE_HOURS="${HRMS_MAX_BACKUP_AGE_HOURS:-26}"
ALERT_TIMEOUT="${HRMS_ALERT_TIMEOUT:-30}"
# Compose services that are expected to be stopped after doing their job.
ONESHOT_SERVICES="${HRMS_ONESHOT_SERVICES:-minio-init migrate}"
DISK_PATHS="${HRMS_DISK_PATHS:-/}"

if ! command -v jq >/dev/null 2>&1; then
  echo '{"ok":false,"error":"jq_not_installed"}'
  exit 2
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
: > "$TMP/checks.jsonl"
: > "$TMP/examples.jsonl"

# check NAME OK(true|false) VALUE THRESHOLD SEVERITY [KIND]
# KIND is `state` (a condition that is true now and can recover) or `event` (something happened).
check() {
  jq -nc --arg name "$1" --argjson ok "$2" --arg value "$3" --arg threshold "$4" --arg severity "$5" --arg kind "${6:-state}" \
    '{name:$name, ok:$ok, value:($value|tonumber? // $value), threshold:($threshold|tonumber? // $threshold), severity:$severity, kind:$kind}' \
    >> "$TMP/checks.jsonl"
}

bool() { if "$@"; then echo true; else echo false; fi; }

# --- API readiness -------------------------------------------------------------------------
ready_code=$("${COMPOSE[@]}" exec -T api python -c \
  "import urllib.request,sys
try:
    sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=5).status == 200 else 1)
except Exception:
    sys.exit(1)" >/dev/null 2>&1; echo $?)
check api_ready "$(bool test "$ready_code" -eq 0)" "$ready_code" 0 critical

# --- Background jobs -----------------------------------------------------------------------
jobs_json=$("${COMPOSE[@]}" exec -T worker python -m hrms.ops.job_health 2>/dev/null)
jobs_code=$?
if ! printf '%s' "$jobs_json" | jq -e . >/dev/null 2>&1; then
  jobs_json='{"ok":false,"error":"job_health_unavailable"}'
fi
check job_health "$(bool test "$jobs_code" -eq 0)" "$jobs_code" 0 high

# --- Containers ----------------------------------------------------------------------------
unhealthy=$("$DOCKER" ps --filter "label=com.docker.compose.project=$PROJECT" --filter health=unhealthy -q 2>/dev/null | wc -l)
check containers_unhealthy "$(bool test "$unhealthy" -eq 0)" "$unhealthy" 0 critical

# A stopped, dead or crash-looping service is not "unhealthy" in Docker's sense (that needs a
# running healthcheck), so a stopped MinIO, worker or Redis would otherwise pass this section.
not_running=0
while read -r service state; do
  [ -z "${service:-}" ] && continue
  case " $ONESHOT_SERVICES " in *" $service "*) continue ;; esac
  [ "$state" = "running" ] || not_running=$((not_running + 1))
done < <("$DOCKER" ps -a --filter "label=com.docker.compose.project=$PROJECT" \
  --format '{{.Label "com.docker.compose.service"}} {{.State}}' 2>/dev/null)
check containers_not_running "$(bool test "$not_running" -eq 0)" "$not_running" 0 critical

restarts=0
for id in $("$DOCKER" ps -aq --filter "label=com.docker.compose.project=$PROJECT" 2>/dev/null); do
  n=$("$DOCKER" inspect -f '{{.RestartCount}}' "$id" 2>/dev/null || echo 0)
  restarts=$((restarts + ${n:-0}))
done
check container_restarts "$(bool test "$restarts" -le "$MAX_RESTARTS")" "$restarts" "$MAX_RESTARTS" high

# --- Disk ----------------------------------------------------------------------------------
disk_max=0
for path in $DISK_PATHS; do
  pct=$(df -P "$path" 2>/dev/null | awk 'NR==2 {gsub("%","",$5); print $5}')
  [ -n "${pct:-}" ] && [ "$pct" -gt "$disk_max" ] && disk_max=$pct
done
check disk_usage_pct "$(bool test "$disk_max" -le "$MAX_DISK_PCT")" "$disk_max" "$MAX_DISK_PCT" high

# --- Log events ------------------------------------------------------------------------------
# Only JSON lines are considered here; plain-text lines are handled below.
# Both streams: gunicorn's messages are on stderr. Compose's own warnings are not JSON and are skipped.
raw_logs() { "${COMPOSE[@]}" logs --no-color --no-log-prefix --since "$WINDOW" "$1" 2>&1; }
json_logs() { jq -Rc --arg service "$1" 'fromjson? | select(type == "object") | .service //= $service'; }

raw_logs api > "$TMP/api.log"
json_logs api < "$TMP/api.log" > "$TMP/api.jsonl"
raw_logs worker | json_logs worker > "$TMP/worker.jsonl"
raw_logs beat | json_logs beat > "$TMP/beat.jsonl"
raw_logs nginx | json_logs nginx > "$TMP/nginx.jsonl"
cat "$TMP/api.jsonl" "$TMP/worker.jsonl" > "$TMP/api_worker.jsonl"

# What an alert says about the matching events: fixed fields only. Never a message, a traceback or an
# identifier of a person or company; an id inside a path becomes `:id`.
EXAMPLES='
  def short: tostring | .[0:120];
  def tidy: if startswith("/") then split("?")[0] | split("/")
      | map(if startswith("{") or test("^v[0-9]+$") then . elif test("[0-9]") or length >= 24 then ":id" else . end)
      | join("/") else . end;
  map({
    check: $check,
    service: (.service | short),
    event: (if ((.event // .status // "") | tostring | test("^[A-Za-z0-9_.:-]{1,80}$"))
      then ((.event // .status) | tostring) else "message from \(.logger // "a library")" end),
    error: ((.exception_type // .error_class // .error_code // .error_type // .failure_class
      // .reason // .error_category // .status_code // .status // null) | if . then short else . end),
    where: ((.http_method // .request_method) as $method
      | (.http_path // .page_path // .request_uri // .task // .task_name // .template // null)
      | if . then tostring | tidy | short | if $method then "\($method) \(.)" else . end else . end),
    reference: (.reference // null)
  })
  | group_by([.service, .event, .error, .where])
  | map(.[-1] + {reference: (map(.reference) | map(select(.)) | last), count: length})
  | sort_by(-.count) | .[0:20][]'

# event_check NAME MAX SEVERITY FILE FILTER - fails when more than MAX events match, and then records
# what they were.
event_check() {
  local n
  jq -c "select($5)" "$TMP/$4" > "$TMP/match.jsonl"
  n=$(wc -l < "$TMP/match.jsonl")
  check "$1" "$(bool test "$n" -le "$2")" "$((n))" "$2" "$3" event
  [ "$n" -le "$2" ] || jq -sc --arg check "$1" "$EXAMPLES" "$TMP/match.jsonl" >> "$TMP/examples.jsonl"
}

event_check api_5xx "$MAX_5XX" high api.jsonl '.event == "http_request" and (.status_code // 0) >= 500'
event_check api_unhandled_exceptions 0 high api.jsonl '.event == "unhandled_exception"'
event_check db_connectivity_errors 0 critical api.jsonl '(.error_category // "") | test("^db_(connection|pool_exhausted)$")'
event_check rate_limiter_unavailable 0 critical api.jsonl '.event == "http_request" and .error_code == "RATE_LIMITER_UNAVAILABLE"'
event_check pii_integrity_errors 0 critical api.jsonl '.event == "app_error" and ((.error_code // "") | test("^(DECRYPTION_FAILED|MALFORMED_CIPHERTEXT|UNKNOWN_KEY_VERSION)$"))'
event_check refresh_token_reuse 0 medium api.jsonl '.event == "security.refresh_token_reuse_detected"'
event_check account_lockouts 10 medium api.jsonl '.event == "security.account.locked"'
# Face attendance rejections (`security.face_punch.rejected`, `security.face_enrollment.rejected`).
# The first is volume of any rejected punch or enrollment; the second is the narrower set that
# looks like an attack (spoof, replayed capture, different person in some frame, ambiguous face).
event_check face_rejections "$MAX_FACE_REJECTIONS" medium api.jsonl '.event == "security.face_punch.rejected" or .event == "security.face_enrollment.rejected"'
event_check face_spoof_signals "$MAX_FACE_SPOOF_SIGNALS" high api.jsonl '(.event == "security.face_punch.rejected" or .event == "security.face_enrollment.rejected") and ((.reason // "") | test("^(SPOOF_SUSPECTED|CAPTURE_REPLAYED|IDENTITY_INCONSISTENT|AMBIGUOUS_FACE|MULTIPLE_FACES)$"))'
# Face++ itself failing. These answers are 502/503, which the API logs as warnings.
event_check face_provider_failures "$MAX_FACE_PROVIDER_FAILURES" high api.jsonl '.event == "http_request" and ((.error_code // "") | test("^FACE_PROVIDER_(FAILED|OUTAGE)$"))'
event_check slow_requests 0 medium api.jsonl ".event == \"http_request\" and (.duration_ms // 0) > $SLOW_REQUEST_MS"
# Crashes in the web or mobile app. A failed API call is left out: the server logged it itself.
event_check client_crashes "$MAX_CLIENT_CRASHES" high api.jsonl '.event == "client_error" and .kind != "api" and ((.error_class // "") | startswith("ApiError") | not)'
event_check email_delivery_failures 5 high api_worker.jsonl '.event == "email.delivery.failed"'
event_check log_writes_dropped 0 high api_worker.jsonl '.event == "log_writes_dropped"'
event_check task_failures 0 high worker.jsonl '.event == "celery_task_failed" or .event == "celery_task_unknown" or .event == "celery_fanout_incomplete"'
# Automation Centre (company-safe fields only: company_id, rule_id, template, status). A failed or
# dead daily check, and a rule that could not run (invalid settings, unsupported template version,
# unusable company time zone). The stage-by-stage heartbeat is inside `job_health` above.
event_check automation_sweep_failures 0 high worker.jsonl '.event == "automation.sweep_unhealthy" and (.status == "FAILED" or .status == "DEAD")'
event_check automation_rules_skipped 0 medium worker.jsonl '.event == "automation.rule_skipped"'
# A rule that raised inside its own run (the company's other rules carry on, so the tick and the
# heartbeat stay green: this is the only place it shows), and a daily check that ran out of day
# before everyone was told. Company-safe fields only: company_id, rule_id, template.
event_check automation_rule_failures 0 high worker.jsonl '.event == "automation.rule_failed"'
event_check automation_sweeps_expired 0 high worker.jsonl '.event == "automation.sweep_unhealthy" and .failure == "expired_unfinished"'
event_check partial_runs 0 high worker.jsonl '(.event // "") | test("_incomplete$")'
event_check storage_and_orphan_failures 0 high api_worker.jsonl '(.event // "") | test("^(employee_import\\.batch\\.storage_failed|face_review_photo_delete_failed|face_enrollment_orphaned_provider_person)$")'
# A queued Face++/photo deletion that keeps failing (the worker logs ERROR only once a row has
# passed FACE_DELETION_ALERT_AFTER_ATTEMPTS attempts; earlier attempts are WARNING and retried).
event_check face_deletion_stuck 0 high worker.jsonl '.event == "face_deletion_failed" and .level == "error"'

# Every other error-level record, so a new kind of error is covered the day it is written. Left out:
# events a check above already fails on, for the same process, at the first occurrence; app crash
# reports (anyone can send one, so they have a threshold); Celery's own copy of a task failure; and
# the inner record of a request whose failure is already recorded with its `ERR-` reference.
OWN_CHECK='{
  "api": ["unhandled_exception", "log_writes_dropped", "client_error"],
  "worker": ["celery_task_failed", "celery_task_unknown", "celery_fanout_incomplete", "log_writes_dropped",
    "automation.rule_failed", "face_deletion_failed", "attendance_calculation_incomplete"],
  "both": ["employee_import.batch.storage_failed", "face_review_photo_delete_failed",
    "face_enrollment_orphaned_provider_person"]
}'
# Only error-level ones: a refusal logged as a warning must not hide an error in the same request.
jq -c 'select(.level == "error" or .level == "critical")
  | select(.event | IN("unhandled_exception", "app_error", "db_error", "http_exception")) | .request_id // empty' \
  "$TMP/api.jsonl" | jq -s 'map({key: tostring, value: true}) | from_entries' > "$TMP/recorded.json"
for service in api worker beat; do
  jq -c --arg service "$service" --argjson own "$OWN_CHECK" --slurpfile recorded "$TMP/recorded.json" '
    select(.level == "error" or .level == "critical")
    | (.event // "") as $event
    | select(($own[$service] // []) + $own.both | index($event) | not)
    | select(.logger != "celery.app.trace")
    | select(($service == "api" and ($event | IN("app_error", "db_error", "http_exception") | not)
        and ($recorded[0][.request_id // "" | tostring] // false)) | not)' "$TMP/$service.jsonl"
done > "$TMP/errors.jsonl"
event_check error_events 0 high errors.jsonl true

# gunicorn's own messages are plain text. A process that hung or ran out of memory logs nothing else.
grep -E 'WORKER TIMEOUT|was sent SIG(KILL|ABRT|SEGV)' "$TMP/api.log" 2>/dev/null \
  | jq -Rc '{service: "api", event: "api_process_killed", error_code: (if test("TIMEOUT") then "TIMEOUT" else "KILLED" end)}' \
  > "$TMP/killed.jsonl"
event_check api_process_killed 0 high killed.jsonl true

# 502/504 that nginx answered by itself: the web or API container did not. An error the API sent is in
# its own log under the same request id, and is counted there.
jq -r 'select(.event == "http_request" and (.status_code // 0) >= 500) | .request_id // empty' "$TMP/api.jsonl" \
  | jq -Rs 'split("\n") | map(select(. != "") | {key: ., value: true}) | from_entries' > "$TMP/answered.json"
jq -c --slurpfile answered "$TMP/answered.json" 'select((.status == 502 or .status == 504)
  and ($answered[0][.request_id // "" | tostring] // false | not))' "$TMP/nginx.jsonl" > "$TMP/gateway.jsonl"
event_check gateway_errors "$MAX_GATEWAY_ERRORS" high gateway.jsonl true

# --- Biometric receiver --------------------------------------------------------------------
# A separate compose project with plain-text logs. Nothing to check where it is not installed.
receivers=$("$DOCKER" ps -a --filter "label=com.docker.compose.project=$BIOMETRIC_PROJECT" \
  --format '{{.ID}} {{.State}} {{.Status}}' 2>/dev/null)
if [ -n "$receivers" ]; then
  problems=0
  : > "$TMP/receiver.log"
  while read -r id state status; do
    [ -z "${id:-}" ] && continue
    case "$state $status" in running*"(unhealthy)"*) problems=$((problems + 1)) ;; running*) ;; *) problems=$((problems + 1)) ;; esac
    "$DOCKER" logs --since "$WINDOW" "$id" >> "$TMP/receiver.log" 2>&1
  done <<< "$receivers"
  check biometric_receiver "$(bool test "$problems" -eq 0)" "$problems" 0 high
  # "not ready" (storage full) and "not stored": a punch sent now is lost or waits on the device.
  n=$(grep -c ' ERROR ' "$TMP/receiver.log")
  check biometric_receiver_errors "$(bool test "$n" -eq 0)" "$n" 0 high event
  n=$(grep -cE 'biometric_receiver (rejected:|stored kind=unrecognised)' "$TMP/receiver.log")
  check biometric_messages_refused "$(bool test "$n" -le "$MAX_BIOMETRIC_REFUSED")" "$n" "$MAX_BIOMETRIC_REFUSED" medium event
fi

# --- Backups -------------------------------------------------------------------------------
if [ -n "${BACKUP_ROOT:-}" ]; then
  now=$(date -u +%s)
  for kind in postgres minio; do
    log_file="$BACKUP_ROOT/$kind/backup.log"
    last_success=$(grep ' SUCCESS: ' "$log_file" 2>/dev/null | tail -1 | cut -d' ' -f1)
    if [ -z "$last_success" ]; then
      check "backup_$kind" false missing "${MAX_BACKUP_AGE_HOURS}h" high
      continue
    fi
    age_h=$(( (now - $(date -u -d "$last_success" +%s)) / 3600 ))
    failed_after=$(awk -v ts="$last_success" '$1 > ts && / FAILED: /' "$log_file" | wc -l)
    check "backup_$kind" "$(bool test "$age_h" -le "$MAX_BACKUP_AGE_HOURS" -a "$failed_after" -eq 0)" \
      "$age_h" "$MAX_BACKUP_AGE_HOURS" high
  done
fi

# --- Report --------------------------------------------------------------------------------
report=$(jq -sc --arg window "$WINDOW" --arg at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --argjson jobs "$jobs_json" --slurpfile examples "$TMP/examples.jsonl" \
  '{ok: (all(.[]; .ok)), checked_at: $at, window: $window,
    failing: [.[] | select(.ok | not) | .name], examples: $examples, checks: ., job_health: $jobs}' \
  "$TMP/checks.jsonl")
echo "$report"

# Pipes the report to the alert command and states the outcome, in `delivery` and on stderr.
delivery=none
deliver() {
  if [ -z "${HRMS_ALERT_COMMAND:-}" ]; then
    delivery=not_configured
  else
    local run_alert=(sh -c "$HRMS_ALERT_COMMAND")
    command -v timeout >/dev/null 2>&1 && run_alert=(timeout "$ALERT_TIMEOUT" "${run_alert[@]}")
    printf '%s\n' "$report" | "${run_alert[@]}" >/dev/null
    case $? in 0) delivery=sent ;; 75) delivery=deferred ;; *) delivery=failed ;; esac
  fi
  echo "{\"alert_delivery\":\"$delivery\"}" >&2
}

status=0
if [ "$(printf '%s' "$report" | jq -r .ok)" != "true" ]; then
  status=1
  { mkdir -p "$(dirname "$STATE_FILE")" && : > "$STATE_FILE"; } 2>/dev/null \
    || echo '{"monitor_state":"not_writable"}' >&2
  deliver
elif [ -e "$STATE_FILE" ]; then
  deliver
  case $delivery in sent | not_configured) rm -f "$STATE_FILE" ;; esac
fi

if [ -n "$PING_URL" ]; then
  case $delivery in failed | deferred | not_configured) PING_URL="${PING_URL%/}/fail" ;; esac
  curl -fsS -m 10 --retry 2 -o /dev/null "$PING_URL" >/dev/null 2>&1 || echo '{"monitor_ping":"failed"}' >&2
fi
exit "$status"
