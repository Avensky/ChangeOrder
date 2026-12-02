"""S1: the GC's approval email goes out as HTML with a plain-text version."""

import json
import unittest
from unittest.mock import MagicMock, patch

from services import email

LINK = "http://localhost:8081/approve?token=abc_DEF-123"
CHANGE = {
    "code": "CO-007",
    "title": "Move the outlet",
    "project_id": "north-park",
    "description": "Field note",
    "approved_scope": "Move one outlet 2 ft left.\nPatch and paint the wall.",
    "proposed_cost_cents": 1_234_56,
    "currency": "USD",
    "requested_timeline_days": 3,
}
SETTINGS = {"EMAIL_API_KEY": "test-key", "GC_EMAIL": "gc@example.com"}


def sent_payload(subject, body):
    """Send through the real send() and return the JSON the provider receives."""
    captured = {}

    def fake_urlopen(request, timeout=None):
        captured["payload"] = json.loads(request.data)
        response = MagicMock()
        response.status = 200
        response.__enter__ = lambda self: self
        response.__exit__ = lambda *args: None
        return response

    with patch.dict("os.environ", SETTINGS), patch("urllib.request.urlopen", fake_urlopen):
        assert email.send("gc@example.com", subject, body)
    return captured["payload"]


class ApprovalEmailTests(unittest.TestCase):
    def test_one_email_carries_both_the_text_and_the_html_version(self):
        payload = sent_payload(*email.approval_request(CHANGE, LINK))
        self.assertEqual(payload["subject"], "Approval needed: CO-007 Move the outlet")
        # The plain-text version is unchanged, for mail apps that block HTML.
        text = payload["text"]
        self.assertIn(LINK, text)
        self.assertIn("USD 1,234.56", text)
        self.assertIn("3 extra day(s)", text)
        self.assertIn("does not approve anything", text)
        self.assertNotIn("<", text)

        page = payload["html"]
        self.assertIn("CO-007", page)
        self.assertIn("Move the outlet", page)
        self.assertIn("north-park", page)
        self.assertIn("Move one outlet 2 ft left.<br>Patch and paint the wall.", page)
        self.assertIn("USD 1,234.56", page)
        self.assertIn("3 extra calendar days", page)
        self.assertIn("does not approve anything", page)

    def test_the_review_button_opens_the_same_link_and_nothing_else(self):
        page = email.approval_request(CHANGE, LINK)[1].html
        # Same link address, used for the button and the copyable fallback only.
        self.assertEqual(page.count(f'href="{LINK}"'), 2)
        self.assertEqual(page.count("href="), 2)
        self.assertIn(">Review</a>", page)
        # The email itself offers no way to decide: no approve or decline action.
        self.assertNotIn("/approval-session", page)
        self.assertNotIn("<form", page.lower())

    def test_text_typed_by_field_staff_cannot_change_the_html(self):
        change = dict(
            CHANGE,
            title='<script>alert(1)</script> & "quotes"',
            approved_scope='<a href="https://evil.example">click</a>',
        )
        page = email.approval_request(change, LINK)[1].html
        self.assertNotIn("<script>", page)
        self.assertNotIn("evil.example\">", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;quotes&quot;", page)
        self.assertIn("&lt;a href=&quot;https://evil.example&quot;&gt;", page)

    def test_the_link_is_escaped_inside_the_attribute(self):
        page = email.approval_request(CHANGE, 'http://x/approve?token=a"b&c')[1].html
        self.assertIn('href="http://x/approve?token=a&quot;b&amp;c"', page)

    def test_without_a_scope_the_field_description_is_shown(self):
        change = dict(CHANGE, approved_scope=None)
        page = email.approval_request(change, LINK)[1].html
        self.assertIn("Field note", page)

    def test_one_day_and_missing_days_read_naturally(self):
        self.assertEqual(email.days(1), "1 extra calendar day")
        self.assertEqual(email.days(0), "0 extra calendar days")
        self.assertEqual(email.days(None), "not estimated yet")

    def test_the_fast_track_notice_stays_plain_text(self):
        subject, body = email.fast_track_notice(CHANGE)
        payload = sent_payload(subject, body)
        self.assertNotIn("html", payload)
        self.assertNotIn("/approve?token=", payload["text"])
        self.assertIn("No approval is being", payload["text"])

    def test_a_plain_string_body_still_sends_text_only(self):
        payload = sent_payload("Hello", "Just text")
        self.assertEqual(payload["text"], "Just text")
        self.assertNotIn("html", payload)


if __name__ == "__main__":
    unittest.main()
