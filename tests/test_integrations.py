"""Tests for webhook signing + GitHub PR comment formatting + Slack."""
from __future__ import annotations

import time

import pytest

from src.agents.base import Finding, Severity
from src.integrations.github_pr import GitHubPRReporter
from src.integrations.slack import SlackReporter
from src.integrations.webhook import encode_body, sign_payload, verify_signature


def test_sign_and_verify_roundtrip():
    secret = "shhh"
    body = encode_body({"ok": True, "n": 7})
    headers = sign_payload(secret, body)
    ok = verify_signature(
        secret,
        body,
        headers["X-AgentForge-Timestamp"],
        headers["X-AgentForge-Signature"],
    )
    assert ok


def test_signature_rejects_tampered_body():
    secret = "shhh"
    body = encode_body({"ok": True})
    headers = sign_payload(secret, body)
    bad = encode_body({"ok": False})
    assert not verify_signature(
        secret,
        bad,
        headers["X-AgentForge-Timestamp"],
        headers["X-AgentForge-Signature"],
    )


def test_signature_rejects_replay():
    secret = "shhh"
    body = encode_body({"ok": True})
    old_ts = int(time.time()) - 600  # 10 minutes ago > 5 min tolerance
    headers = sign_payload(secret, body, timestamp=old_ts)
    assert not verify_signature(
        secret,
        body,
        headers["X-AgentForge-Timestamp"],
        headers["X-AgentForge-Signature"],
    )


def test_signature_rejects_bad_timestamp():
    assert not verify_signature("s", b"x", "not-a-number", "sha256=deadbeef")


def test_github_summary_format_groups_by_severity():
    findings = [
        Finding(agent="security", category="auth", severity=Severity.CRITICAL,
                title="No HMAC", description="...", file_path="x.py", line_number=10),
        Finding(agent="performance", category="perf", severity=Severity.HIGH,
                title="N+1", description="..."),
        Finding(agent="code_review", category="quality", severity=Severity.MEDIUM,
                title="Magic number", description="..."),
    ]
    out = GitHubPRReporter._format_summary(findings, total_tokens=1_900_000)
    assert "🔴 CRITICAL (1)" in out
    assert "🟠 HIGH (1)" in out
    assert "🟡 MEDIUM (1)" in out
    assert "1,900,000 tokens" in out


def test_github_inline_format_includes_metadata():
    f = Finding(
        agent="security", category="auth", severity=Severity.CRITICAL,
        title="No HMAC", description="The webhook is unsigned.",
        recommendation="Sign with HMAC-SHA256.", confidence=0.94,
        file_path="src/watcher.py", line_number=152,
    )
    body = GitHubPRReporter._format_inline(f)
    assert "CRITICAL" in body
    assert "security" in body
    assert "0.94" in body
    assert "Sign with HMAC-SHA256." in body


def test_slack_reporter_rejects_bad_url():
    with pytest.raises(ValueError):
        SlackReporter("https://example.com/not-slack")
