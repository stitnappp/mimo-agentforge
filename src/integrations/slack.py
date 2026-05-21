"""Post AgentForge analysis summaries to Slack via Incoming Webhook.

Uses Slack Block Kit for richer formatting. The webhook URL itself is
the auth token, so we don't sign separately — but for outbound webhooks
to user-controlled receivers, see `webhook.sign_payload`.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Iterable

import httpx

from ..agents.base import Finding, Severity


SEVERITY_COLOR = {
    Severity.CRITICAL: "#ef4444",
    Severity.HIGH: "#f97316",
    Severity.MEDIUM: "#eab308",
    Severity.LOW: "#3b82f6",
    Severity.INFO: "#94a3b8",
}


class SlackReporter:
    def __init__(self, webhook_url: str):
        if not webhook_url.startswith("https://hooks.slack.com/"):
            raise ValueError("SlackReporter requires a Slack incoming webhook URL")
        self.webhook_url = webhook_url

    async def post(
        self,
        repo: str,
        findings: Iterable[Finding],
        total_tokens: int,
        duration_seconds: float,
        report_url: str | None = None,
    ) -> bool:
        findings = list(findings)
        counts = Counter(f.severity for f in findings)
        attachments = [
            {
                "color": SEVERITY_COLOR[Severity.CRITICAL],
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": (
                                f"*🧠 AgentForge analysis · `{repo}`*\n"
                                f"{len(findings)} findings · {total_tokens:,} tokens · "
                                f"{duration_seconds:.0f}s wall clock"
                            ),
                        },
                    },
                    {
                        "type": "section",
                        "fields": [
                            {"type": "mrkdwn", "text": f"*🔴 Critical:* {counts[Severity.CRITICAL]}"},
                            {"type": "mrkdwn", "text": f"*🟠 High:* {counts[Severity.HIGH]}"},
                            {"type": "mrkdwn", "text": f"*🟡 Medium:* {counts[Severity.MEDIUM]}"},
                            {"type": "mrkdwn", "text": f"*🔵 Low:* {counts[Severity.LOW]}"},
                        ],
                    },
                ],
            }
        ]
        top = sorted(findings, key=lambda f: list(Severity).index(f.severity), reverse=True)[:5]
        if top:
            attachments.append(
                {
                    "color": SEVERITY_COLOR[Severity.HIGH],
                    "blocks": [
                        {
                            "type": "section",
                            "text": {
                                "type": "mrkdwn",
                                "text": "*Top findings:*\n"
                                + "\n".join(
                                    f"• *{f.title}* — `{f.agent}` "
                                    f"({f.severity.value}, conf {f.confidence:.2f})"
                                    for f in top
                                ),
                            },
                        }
                    ],
                }
            )
        if report_url:
            attachments.append(
                {
                    "color": "#10b981",
                    "blocks": [
                        {
                            "type": "actions",
                            "elements": [
                                {
                                    "type": "button",
                                    "text": {"type": "plain_text", "text": "View full report"},
                                    "url": report_url,
                                    "style": "primary",
                                }
                            ],
                        }
                    ],
                }
            )
        body = {"text": f"AgentForge analysis: {len(findings)} findings on {repo}", "attachments": attachments}
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(self.webhook_url, content=json.dumps(body))
            return r.status_code == 200
