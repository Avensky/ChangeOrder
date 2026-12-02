"""Send the GC's approval link by email, with the console link as the fallback.

Email is best effort. A provider outage must never block a change from being
reviewed or decided, so nothing here raises into a request: send() reports
whether the message was accepted and the caller prints the link either way.

No dependency is added. The provider is called over HTTPS with the standard
library, so this works before Bona picks the final service.
"""

import html
import json
import urllib.error
import urllib.request

from core.config import email_settings

TIMEOUT_SECONDS = 10


class Message(str):
    """The plain-text body, optionally carrying an HTML version of it.

    It is still a str, so a caller that only knows (subject, body) passes it to
    send() unchanged and the HTML goes along with it. The routes need no change.
    """

    html: str | None

    def __new__(cls, text: str, html_body: str | None = None):
        message = super().__new__(cls, text)
        message.html = html_body
        return message


def send(to: str, subject: str, body: str) -> bool:
    """Hand one message to the provider. True only if it accepted the message.

    Returns False, without raising, when email is not configured. That is the
    normal local state: the console link is then the only delivery. A Message
    body is sent as both plain text and HTML in the same email, so a mail app
    that blocks HTML still shows the text version.
    """
    settings = email_settings()
    if not settings["api_key"] or not settings["api_url"] or not to:
        return False

    # Everything from building the request onward is inside the try: a blank or
    # malformed EMAIL_API_URL raises ValueError before any network call, and no
    # email problem may ever stop or roll back a review or an authorization.
    try:
        payload = {
            "from": settings["sender"],
            "to": [to],
            "subject": subject,
            "text": str(body),
        }
        if getattr(body, "html", None):
            payload["html"] = body.html
        request = urllib.request.Request(
            settings["api_url"],
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {settings['api_key']}",
                "Content-Type": "application/json",
                # Resend sits behind Cloudflare, which rejects urllib's default
                # "Python-urllib" agent with 403 (error 1010) before the request
                # reaches the account, so a send fails and leaves no log there.
                "User-Agent": "ChangeOrder/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return 200 <= response.status < 300
    except Exception as error:
        # Report the failure without echoing the request, which carries the key.
        print(f"EMAIL FAILED: {type(error).__name__}. The console link still works.")
        return False


def money(cents: int | None, currency: str = "USD") -> str:
    """Format integer cents for a person to read. Never does math on floats."""
    if cents is None:
        return "not estimated yet"
    return f"{currency} {cents // 100:,}.{cents % 100:02d}"


def days(count: int | None) -> str:
    if count is None:
        return "not estimated yet"
    return f"{count} extra calendar day" + ("" if count == 1 else "s")


def approval_request(change: dict, link: str) -> tuple[str, Message]:
    """The templated email that carries the GC's review link, as text and HTML."""
    subject = f"Approval needed: {change['code']} {change['title']}"
    scope = change.get("approved_scope") or change["description"]
    cost = money(change.get("proposed_cost_cents"), change.get("currency", "USD"))
    text = f"""A change order needs your approval.

Change:   {change['code']} - {change['title']}
Project:  {change['project_id']}
Scope:    {scope}
Cost:     {cost}
Timeline: {change.get('requested_timeline_days')} extra day(s)

Review and decide here:
{link}

Opening this link does not approve anything. Nothing is decided until you
press Approve or Decline on that page.
"""
    html_body = _approval_html(
        code=change["code"],
        title=change["title"],
        project=change["project_id"],
        scope=scope,
        cost=cost,
        timeline=days(change.get("requested_timeline_days")),
        link=link,
    )
    return subject, Message(text, html_body)


def _approval_html(*, code, title, project, scope, cost, timeline, link) -> str:
    """A change order request laid out for mail apps.

    Every value is escaped: the title and scope are typed by field staff and
    must never change how the email renders. Styles are inline and the layout
    is a table, because Gmail drops <style> blocks.
    """

    def e(value) -> str:
        return html.escape(str(value), quote=True)

    font = "font-family:Arial,Helvetica,sans-serif;"

    def row(label, value_html):
        return (
            f'<tr><td style="{font}padding:8px 0;color:#6b7280;font-size:13px;'
            f'width:110px;vertical-align:top;">{label}</td>'
            f'<td style="{font}padding:8px 0;color:#111827;font-size:15px;">'
            f"{value_html}</td></tr>"
        )

    href = e(link)
    return f"""<!doctype html>
<html><body style="margin:0;padding:0;background:#f3f4f6;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f4f6;">
<tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:8px;border:1px solid #e5e7eb;">
<tr><td style="{font}padding:20px 24px;border-bottom:1px solid #e5e7eb;">
<div style="font-size:12px;letter-spacing:1px;text-transform:uppercase;color:#6b7280;">Change order request</div>
<div style="font-size:20px;font-weight:bold;color:#111827;padding-top:4px;">{e(code)} &middot; {e(title)}</div>
</td></tr>
<tr><td style="padding:12px 24px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">
{row("Project", e(project))}
{row("Scope", e(scope).replace(chr(10), "<br>"))}
{row("Cost", "<strong>" + e(cost) + "</strong>")}
{row("Extra time", e(timeline))}
</table>
</td></tr>
<tr><td align="center" style="padding:8px 24px 24px;">
<table role="presentation" cellpadding="0" cellspacing="0"><tr>
<td align="center" bgcolor="#1d4ed8" style="border-radius:6px;">
<a href="{href}" style="{font}display:inline-block;padding:14px 32px;font-size:16px;font-weight:bold;color:#ffffff;text-decoration:none;">Review</a>
</td></tr></table>
</td></tr>
<tr><td style="{font}padding:0 24px 20px;font-size:13px;color:#6b7280;line-height:1.5;">
Opening this link does not approve anything. Nothing is decided until you press
Approve or Decline on the review page.<br><br>
If the button does not work, copy this link into your browser:<br>
<a href="{href}" style="color:#1d4ed8;word-break:break-all;">{href}</a>
</td></tr>
</table>
</td></tr></table>
</body></html>
"""


def fast_track_notice(change: dict) -> tuple[str, str]:
    """Heads-up that work was authorized before the cost is known.

    Deliberately carries no approval link. The spec binds a link to one
    proposal revision, and no revision exists yet; issuing one here would be
    superseded by the estimator's and leave two live tokens. The GC gets the
    real link once the cost is added. Wording is marked "to be agreed" in the
    spec, so treat this copy as a draft.
    """
    subject = f"Work started on urgent change {change['code']}"
    body = f"""An urgent change was authorized to start before it was priced.

Change:  {change['code']} - {change['title']}
Project: {change['project_id']}
Scope:   {change['description']}

The cost is not known yet. You will receive a separate email with a link to
approve or decline once the estimator has added it. No approval is being
requested now, and nothing has been approved on your behalf.
"""
    return subject, body
