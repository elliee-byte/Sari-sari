import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def send_verification_email(recipient_email, recipient_name, verification_url):
    """Send a verification message through Brevo's transactional email API."""
    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("BREVO_SENDER_EMAIL")
    sender_name = os.getenv("BREVO_SENDER_NAME", "Sari-Sari Tech")

    if not api_key or not sender_email:
        raise RuntimeError("Brevo is not configured. Set BREVO_API_KEY and BREVO_SENDER_EMAIL.")

    safe_name = (recipient_name or "there").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    html_content = (
        "<html><body style='font-family:Arial,sans-serif;color:#252525'>"
        "<h2>Verify your Sari-Sari Tech email</h2>"
        f"<p>Hello {safe_name},</p>"
        "<p>Thank you for creating an account. Click the button below to verify your email address.</p>"
        f"<p><a href='{verification_url}' style='display:inline-block;padding:12px 20px;"
        "background:#6d4aff;color:#fff;text-decoration:none;border-radius:6px'>Verify my email</a></p>"
        "<p>This link expires in 30 minutes and can only be used once.</p>"
        "<p>If you did not create this account, you can ignore this email.</p>"
        "</body></html>"
    )
    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": recipient_email, "name": recipient_name or ""}],
        "subject": "Verify your Sari-Sari Tech email address",
        "htmlContent": html_content,
        "textContent": (
            "Thank you for creating a Sari-Sari Tech account. "
            f"Verify your email using this link: {verification_url} "
            "The link expires in 30 minutes."
        ),
    }
    request = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            if response.status not in (200, 201, 202):
                raise RuntimeError(f"Brevo returned HTTP {response.status}.")
    except HTTPError as exc:
        # Do not expose Brevo's response or credentials to the website visitor.
        raise RuntimeError(f"Brevo rejected the email request (HTTP {exc.code}).") from exc
    except URLError as exc:
        raise RuntimeError("Could not connect to Brevo.") from exc
