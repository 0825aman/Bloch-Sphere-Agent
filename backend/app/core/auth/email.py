"""SMTP email verification delivery with safe development console fallback."""

from __future__ import annotations

from email.message import EmailMessage
from html import escape
import smtplib
import structlog

from app.config import Settings
from app.core.agent.providers import redact_secrets

logger = structlog.get_logger(__name__)


class EmailDeliveryError(Exception):
    """Raised when an email verification message cannot be dispatched."""


def send_verification_email(
    *,
    to_email: str,
    full_name: str,
    otp_code: str,
    verify_url: str,
    ttl_minutes: int,
    app_settings: Settings,
) -> str:
    """
    Dispatch an account verification email containing both a 6-digit OTP code
    and a clickable verification link. Returns `"smtp"` or `"dev_console"`.
    """
    if not app_settings.smtp_configured:
        if app_settings.is_production:
            raise EmailDeliveryError(
                "SMTP email delivery is not configured on the server. "
                "Set SMTP_HOST and SMTP_FROM_EMAIL/SMTP_USERNAME to send verification emails."
            )
        logger.warning(
            "auth.verification_email_dev_preview",
            email=to_email,
            otp_code=otp_code,
            verify_url=verify_url,
            ttl_minutes=ttl_minutes,
        )
        return "dev_console"

    sender_email = (app_settings.smtp_from_email or app_settings.smtp_username).strip()
    sender_name = (app_settings.smtp_from_name or "QubitLab").strip()

    msg = EmailMessage()
    msg["Subject"] = f"QubitLab verification code: {otp_code}"
    msg["From"] = f"{sender_name} <{sender_email}>" if sender_name else sender_email
    msg["To"] = to_email

    text_body = (
        f"Hello {full_name},\n\n"
        f"Your QubitLab email verification code is: {otp_code}\n\n"
        f"You can also verify directly by opening this link:\n{verify_url}\n\n"
        f"This verification code expires in {ttl_minutes} minutes.\n"
    )
    html_body = (
        "<html><body style=\"font-family: Arial, sans-serif; color: #161616; line-height: 1.5;\">"
        f"<h2>Verify your QubitLab email</h2>"
        f"<p>Hello {escape(full_name)},</p>"
        "<p>Enter this 6-digit verification code in the QubitLab Login Portal:</p>"
        f"<div style=\"font-size: 28px; font-weight: bold; letter-spacing: 6px; padding: 12px 16px; "
        f"background: #f4f4f4; border-radius: 6px; display: inline-block; font-family: monospace;\">{escape(otp_code)}</div>"
        f"<p style=\"margin-top: 16px;\">Or click to verify immediately:</p>"
        f"<p><a href=\"{escape(verify_url)}\" style=\"color: #0f62fe;\">{escape(verify_url)}</a></p>"
        f"<p style=\"color: #525252; font-size: 12px;\">This code expires in {ttl_minutes} minutes.</p>"
        "</body></html>"
    )
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        if app_settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(app_settings.smtp_host, app_settings.smtp_port, timeout=15) as server:
                if app_settings.smtp_username and app_settings.smtp_password:
                    server.login(app_settings.smtp_username, app_settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(app_settings.smtp_host, app_settings.smtp_port, timeout=15) as server:
                server.ehlo()
                if app_settings.smtp_use_tls:
                    server.starttls()
                    server.ehlo()
                if app_settings.smtp_username and app_settings.smtp_password:
                    server.login(app_settings.smtp_username, app_settings.smtp_password)
                server.send_message(msg)
        logger.info("auth.verification_email_sent", email=to_email)
        return "smtp"
    except Exception as exc:
        logger.error("auth.verification_email_failed", email=to_email, error=redact_secrets(str(exc)))
        raise EmailDeliveryError(
            "Unable to deliver verification email via SMTP. Check server SMTP settings."
        ) from exc
