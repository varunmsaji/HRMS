"""Gate 2: the alert pipeline is configured safely and consistently.

Static checks that run everywhere (no docker): the Alertmanager configuration is coherent with the
alert rules, points at no real destination, keeps secrets out of tracked files, and Prometheus and
the compose file are wired to it. Two gated checks run the real tools when they are present:
`promtool` over the rule tests, and the loopback end-to-end harness (real Prometheus and real
Alertmanager, a stub receiver, nothing leaves the machine).
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[5]
MON = REPO / "infra/monitoring"
AM = MON / "alertmanager"
PROM = MON / "prometheus"
SEVERITIES = {"critical", "high", "warning"}


def _alerts() -> dict[str, dict[str, Any]]:
    doc = yaml.safe_load((PROM / "alerts.yml").read_text())
    return {r["alert"]: r for g in doc["groups"] for r in g["rules"]}


def _config() -> dict[str, Any]:
    return yaml.safe_load((AM / "alertmanager.yml").read_text())  # type: ignore[no-any-return]


def _routes(route: dict[str, Any]) -> list[dict[str, Any]]:
    out = [route]
    for child in route.get("routes", []):
        out.extend(_routes(child))
    return out


def _matcher_names(matchers: list[str]) -> list[str]:
    """The alert names a matcher list selects: `alertname="X"` or `alertname=~"A|B"`."""
    names: list[str] = []
    for m in matchers:
        hit = re.fullmatch(r'alertname(=~|=)"(.*)"', m)
        if hit:
            names.extend(hit.group(2).split("|"))
    return names


def test_every_route_sends_to_a_defined_receiver() -> None:
    cfg = _config()
    defined = {r["name"] for r in cfg["receivers"]}
    used = {r["receiver"] for r in _routes(cfg["route"]) if "receiver" in r}
    assert used and used <= defined, used - defined


def test_every_severity_the_rules_use_is_routed_and_the_default_catches_the_rest() -> None:
    severities = {str(r["labels"]["severity"]) for r in _alerts().values()}
    assert severities <= SEVERITIES, severities
    cfg = _config()
    explicit = {
        re.fullmatch(r'severity="(.*)"', m).group(1)  # type: ignore[union-attr]
        for r in cfg["route"].get("routes", [])
        for m in r.get("matchers", [])
        if m.startswith("severity=")
    }
    assert {"critical", "high"} <= explicit  # the two that interrupt people
    assert cfg["route"]["receiver"]  # warning and anything unlabelled fall through to this


def test_grouping_never_uses_an_identifying_label() -> None:
    cfg = _config()
    for route in _routes(cfg["route"]):
        for label in route.get("group_by", []):
            assert label in {"alertname", "template", "severity", "service", "integration"}, label


def test_inhibition_rules_name_alerts_that_exist_and_labels_they_carry() -> None:
    alerts = _alerts()
    for rule in _config()["inhibit_rules"]:
        for key in ("source_matchers", "target_matchers"):
            names = _matcher_names(rule[key])
            assert names, rule
            for name in names:
                matched = [a for a in alerts if re.fullmatch(name, a)]
                assert matched, f"inhibit rule names an alert that does not exist: {name}"
        for label in rule.get("equal", []):
            for name in _matcher_names(rule["source_matchers"]):
                for source in (a for a in alerts if re.fullmatch(name, a)):
                    carried = {"severity", "service"} | (
                        {"template"} if "template" in str(alerts[source]["expr"]) else set()
                    )
                    assert label in carried, (source, label)


def test_nothing_points_at_a_real_destination_and_no_secret_is_tracked() -> None:
    text = (AM / "alertmanager.yml").read_text()
    cfg = _config()
    for receiver in cfg["receivers"]:
        for hook in receiver.get("webhook_configs", []):
            url = hook.get("url", "")
            assert url.startswith(("http://127.0.0.1:", "http://localhost:")) or hook.get(
                "url_file"
            )
        for kind in (
            "slack_configs",
            "pagerduty_configs",
            "opsgenie_configs",
            "msteams_configs",
            "telegram_configs",
            "discord_configs",
            "pushover_configs",
            "victorops_configs",
            "email_configs",
            "sns_configs",
            "wechat_configs",
            "webex_configs",
        ):
            assert kind not in receiver, f"{kind} would be a real destination"
    for banned in (
        "hooks.slack.com",
        "office.com",
        "discord.com",
        "pagerduty",
        "opsgenie",
        "api.telegram",
        "smarthost",
        "auth_password:",
        "auth_secret",
        "bearer_token:",
        "api_url:",
        "routing_key:",
        "service_key:",
    ):
        assert banned not in text, banned


def test_the_operator_example_holds_placeholders_and_reads_secrets_from_files() -> None:
    text = (AM / "alertmanager.operator.example.yml").read_text()
    assert "url_file:" in text and "auth_password_file:" in text
    assert not re.search(r"https?://(?!127\.0\.0\.1)", text.replace("# ", ""))  # no literal URL
    assert not re.search(r"^\s*(url|auth_password|to|from):\s*\S", text, re.M)  # only commented
    assert "PLACEHOLDER" in text


def test_secrets_are_git_ignored_and_prometheus_and_compose_are_wired_to_alertmanager() -> None:
    ignore = (AM / "secrets/.gitignore").read_text().split()
    assert "*" in ignore and "!.gitignore" in ignore
    prom = yaml.safe_load((PROM / "prometheus.yml").read_text())
    targets = [
        t
        for a in prom["alerting"]["alertmanagers"]
        for s in a["static_configs"]
        for t in s["targets"]
    ]
    assert targets == ["alertmanager:9093"]
    assert any(
        j["job_name"] == "alertmanager" for j in prom["scrape_configs"]
    )  # delivery is observable
    compose = yaml.safe_load((REPO / "docker-compose.monitoring.yml").read_text())
    svc = compose["services"]["alertmanager"]
    assert (
        svc["image"].startswith("quay.io/prometheus/alertmanager:v")
        and "latest" not in svc["image"]
    )
    assert not svc.get("ports")  # not published to the host
    assert any("alertmanager.yml" in str(v) for v in svc["volumes"])


def test_every_automation_alert_distinguishes_its_failure_mode() -> None:
    """Failed execution, expired, stalled and healthy continuation are different alerts; a
    healthy continuation has none of its own."""
    alerts = _alerts()
    for name in (
        "AutomationRuleErrors",
        "AutomationSweepsFailing",
        "AutomationSweepDead",
        "AutomationSweepExpiredUnfinished",
        "AutomationContinuationStalled",
        "AutomationContinuationLong",
        "AutomationWorkersNotCompleting",
        "AutomationCompletionMissing",
        "AutomationTickStale",
        "AutomationExcessiveRetries",
        "AutomationLeaseLost",
    ):
        assert name in alerts, name
    assert not [a for a in alerts if "Continuing" in a or "Healthy" in a]
    # the retry alert must not count a healthy continuation or an administrator's manual retry
    assert 'kind="sweep_reclaim"' in str(alerts["AutomationExcessiveRetries"]["expr"])
    assert "manual" not in str(alerts["AutomationExcessiveRetries"]["expr"])
    # an expired check is its own series, not the generic PARTIAL
    assert 'reason="expired_unfinished"' in str(alerts["AutomationSweepExpiredUnfinished"]["expr"])
    # F-1: Missing is the absent() companion, gated by a healthy probe and a fresh tick
    missing = str(alerts["AutomationCompletionMissing"]["expr"])
    assert "absent(hrms_automation_completion_age_seconds)" in missing
    assert "hrms_jobs_probe_up == 1" in missing
    assert "hrms_automation_tick_age_seconds < 1800" in missing


def test_f2_dead_sweep_does_not_inhibit_rule_errors_or_failing_sweeps() -> None:
    """F-2: metrics are per template across companies; DEAD in company A must not silence
    RuleErrors or SweepsFailing that may belong to company B for the same template."""
    for rule in _config()["inhibit_rules"]:
        sources = _matcher_names(rule["source_matchers"])
        targets = _matcher_names(rule["target_matchers"])
        if "AutomationSweepDead" in sources:
            assert "AutomationRuleErrors" not in targets
            assert "AutomationSweepsFailing" not in targets
    # and there must be no SweepDead source rule left at all (conservative recommendation)
    assert not any(
        "AutomationSweepDead" in _matcher_names(r["source_matchers"])
        for r in _config()["inhibit_rules"]
    )


def _docker_image(name: str) -> bool:
    if shutil.which("docker") is None:
        return False
    out = subprocess.run(["docker", "image", "inspect", name], capture_output=True)
    return out.returncode == 0


@pytest.mark.skipif(
    not _docker_image("quay.io/prometheus/prometheus:latest"),
    reason="needs docker and the Prometheus image (promtool) locally",
)
def test_promtool_accepts_the_rules_and_every_rule_test_passes() -> None:
    base = [
        "docker",
        "run",
        "--rm",
        "--entrypoint",
        "promtool",
        "-v",
        f"{PROM}:/p",
        "quay.io/prometheus/prometheus:latest",
    ]
    check = subprocess.run(
        base + ["check", "rules", "/p/alerts.yml"], capture_output=True, text=True
    )
    assert check.returncode == 0, check.stdout + check.stderr
    tests = subprocess.run(
        base + ["test", "rules", "/p/alerts.test.yml"], capture_output=True, text=True
    )
    assert tests.returncode == 0, tests.stdout + tests.stderr


@pytest.mark.skipif(
    os.environ.get("HRMS_MONITORING_E2E") != "1"
    or not (
        _docker_image("quay.io/prometheus/prometheus:latest")
        and _docker_image("quay.io/prometheus/alertmanager:v0.27.0")
    ),
    reason="set HRMS_MONITORING_E2E=1 with both images present (starts loopback containers)",
)
def test_the_loopback_end_to_end_harness_passes() -> None:
    run = subprocess.run(
        [sys.executable, str(AM / "test/local_e2e.py")], capture_output=True, text=True, timeout=600
    )
    report = json.loads(run.stdout)
    failed = {k: v for k, v in report["scenarios"].items() if not v["passed"]}
    assert run.returncode == 0 and report["passed"] and not failed, failed
