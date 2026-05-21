"""Integration adapters: GitHub PR comments, Slack webhooks, generic webhook signing."""
from .github_pr import GitHubPRReporter
from .slack import SlackReporter
from .webhook import sign_payload, verify_signature

__all__ = ["GitHubPRReporter", "SlackReporter", "sign_payload", "verify_signature"]
