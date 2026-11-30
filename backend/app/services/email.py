"""Email delivery service with branded HTML templates and safe async transport."""
import asyncio
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import smtplib
import socket
from typing import Optional
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    """Raised when email delivery fails via SMTP."""
    pass


class EmailService:
    """Manages transactional email generation and delivery via SMTP."""

    def __init__(self):
        self._mock_mode = False
        self._sent_emails: list[dict] = []

    def set_mock_mode(self, enabled: bool) -> None:
        """Enables in-memory mock mode for automated tests (no actual network calls)."""
        self._mock_mode = enabled
        if not enabled:
            self._sent_emails.clear()

    @property
    def sent_emails(self) -> list[dict]:
        """Inspection property for automated tests."""
        return self._sent_emails

    def clear_sent_emails(self) -> None:
        """Clear captured mock emails."""
        self._sent_emails.clear()

    def _render_base_template(self, title: str, headline: str, body_html: str, action_url: Optional[str] = None, action_label: Optional[str] = None) -> str:
        """Generates a cohesive, dark-themed HTML email matching Stitch design tokens."""
        action_button_html = ""
        if action_url and action_label:
            action_button_html = f"""
            <div style="margin: 32px 0; text-align: center;">
              <a href="{action_url}" style="background-color: #7969EF; color: #FFFFFF; text-decoration: none; padding: 14px 28px; border-radius: 8px; font-weight: 600; font-size: 14px; display: inline-block; letter-spacing: 0.2px;">
                {action_label}
              </a>
            </div>
            <p style="color: #71717A; font-size: 12px; margin-top: 16px; word-break: break-all; text-align: center;">
              Or copy and paste this link into your browser:<br/>
              <a href="{action_url}" style="color: #6B9FE8; text-decoration: underline;">{action_url}</a>
            </p>
            """

        return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>{title}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #101116; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #F4F4F5;">
  <table width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #101116; padding: 40px 20px;">
    <tr>
      <td align="center">
        <table width="100%" max-width="520" border="0" cellspacing="0" cellpadding="0" style="max-width: 520px; background-color: #191B23; border: 1px solid #30323D; border-radius: 16px; overflow: hidden; box-shadow: 0 8px 32px rgba(0,0,0,0.4);">
          <!-- Top Accent Line -->
          <tr>
            <td height="3" style="background: linear-gradient(90deg, #7969EF 0%, #27B47E 100%);"></td>
          </tr>
          <!-- Header Branding -->
          <tr>
            <td style="padding: 32px 32px 16px 32px; text-align: center;">
              <div style="display: inline-block; width: 44px; height: 44px; background-color: #252834; border-radius: 10px; line-height: 44px; font-size: 20px; margin-bottom: 12px;">
                ⚡
              </div>
              <div style="color: #71717A; font-size: 11px; text-transform: uppercase; letter-spacing: 1.5px; font-weight: 600;">Multi-Agent System</div>
              <h1 style="color: #F4F4F5; font-size: 22px; margin: 4px 0 0 0; font-weight: 700;">Multi-Agent Orchestra</h1>
            </td>
          </tr>
          <!-- Body Content -->
          <tr>
            <td style="padding: 16px 32px 32px 32px;">
              <h2 style="color: #F4F4F5; font-size: 18px; margin: 0 0 16px 0; text-align: center;">{headline}</h2>
              <div style="color: #A1A1AA; font-size: 14px; line-height: 1.6;">
                {body_html}
              </div>
              {action_button_html}
            </td>
          </tr>
          <!-- Footer -->
          <tr>
            <td style="padding: 20px 32px; background-color: #101116; border-top: 1px solid #30323D; text-align: center; color: #71717A; font-size: 11px;">
              This is an automated security message from Multi-Agent Orchestra.<br/>
              If you did not request this email, no action is needed and your account remains safe.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    async def _send_smtp(self, recipient: str, subject: str, html_body: str, plain_body: str) -> None:
        """Dispatches an email over SMTP in an asynchronous thread worker."""
        if self._mock_mode:
            self._sent_emails.append({
                "recipient": recipient,
                "subject": subject,
                "html_body": html_body,
                "plain_body": plain_body,
            })
            logger.info("Mock EmailService: Simulated email to %s: '%s'", recipient, subject)
            return

        # Optional HTTP Provider (Resend) when RESEND_API_KEY is configured
        if getattr(settings, "RESEND_API_KEY", "").strip():
            timeout = getattr(settings, "SMTP_TIMEOUT_SECONDS", 5)
            try:
                async with httpx.AsyncClient(timeout=float(timeout)) as client:
                    resp = await client.post(
                        "https://api.resend.com/emails",
                        headers={
                            "Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "from": f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>",
                            "to": [recipient],
                            "subject": subject,
                            "html": html_body,
                            "text": plain_body,
                        },
                    )
                if resp.status_code not in (200, 201):
                    logger.error("Email API provider rejected request [HTTP %s]", resp.status_code)
                    raise EmailDeliveryError("Email provider rejected the delivery request.")
                return
            except EmailDeliveryError:
                raise
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                logger.error("Email API provider network error: %s", type(exc).__name__)
                raise EmailDeliveryError("Email provider is unreachable or timed out.") from exc
            except Exception as exc:
                logger.error("Unexpected Email API error: %s", type(exc).__name__)
                raise EmailDeliveryError("Email delivery failed via API provider.") from exc

        def _sync_send():
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
            msg["To"] = recipient

            part1 = MIMEText(plain_body, "plain", "utf-8")
            part2 = MIMEText(html_body, "html", "utf-8")
            msg.attach(part1)
            msg.attach(part2)

            try:
                timeout = getattr(settings, "SMTP_TIMEOUT_SECONDS", 3)
                if settings.SMTP_USE_SSL:
                    server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=timeout)
                else:
                    server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=timeout)

                with server:
                    if settings.SMTP_USE_TLS and not settings.SMTP_USE_SSL:
                        server.starttls()
                    if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.send_message(msg)
            except smtplib.SMTPAuthenticationError as exc:
                logger.error("SMTP authentication failed for host %s", settings.SMTP_HOST)
                raise EmailDeliveryError("Email server authentication failed. Check SMTP credentials.") from exc
            except (smtplib.SMTPSenderRefused, smtplib.SMTPRecipientsRefused) as exc:
                logger.error("SMTP rejected sender or recipient: %s", type(exc).__name__)
                raise EmailDeliveryError("Email provider rejected the sender or recipient address.") from exc
            except (socket.timeout, TimeoutError) as exc:
                logger.error("SMTP connection timed out to %s:%s", settings.SMTP_HOST, settings.SMTP_PORT)
                raise EmailDeliveryError("Email server connection timed out.") from exc
            except (ConnectionRefusedError, OSError) as exc:
                logger.error("SMTP server unreachable at %s:%s (%s)", settings.SMTP_HOST, settings.SMTP_PORT, type(exc).__name__)
                raise EmailDeliveryError("Email server is unavailable or not configured.") from exc
            except Exception as exc:
                logger.error("SMTP delivery failed to %s: %s", recipient, type(exc).__name__)
                raise EmailDeliveryError("SMTP email delivery failed.") from exc

        try:
            await asyncio.to_thread(_sync_send)
        except EmailDeliveryError:
            raise
        except Exception as exc:
            logger.error("Unexpected error during email transmission: %s", exc)
            raise EmailDeliveryError("An unexpected error occurred while sending email.") from exc

    async def send_verification_email(self, recipient: str, raw_token: str) -> None:
        """Sends the single-use account email verification link."""
        verification_url = f"{settings.FRONTEND_BASE_URL}/verify-email?token={raw_token}"
        expires_min = settings.VERIFICATION_TOKEN_EXPIRE_MINUTES
        subject = "Verify your email address — Multi-Agent Orchestra"
        headline = "Verify your account email"
        body_html = f"""
        <p>Welcome to <strong>Multi-Agent Orchestra</strong>!</p>
        <p>Please verify your email address to activate your account and start orchestrating AI agents.</p>
        <p style="background-color: #252834; padding: 12px 16px; border-radius: 8px; border-left: 3px solid #E5A84B; font-size: 13px; color: #F4F4F5;">
          ⏱ <strong>Expiration Notice:</strong> This verification link expires in <strong>{expires_min} minutes</strong> and can only be used once.
        </p>
        """
        plain_body = f"""Welcome to Multi-Agent Orchestra!

Please verify your email address to activate your account:
{verification_url}

This verification link expires in {expires_min} minutes and can only be used once.

If you did not create an account, you can safely ignore this email.
"""
        html_body = self._render_base_template(
            title="Email Verification",
            headline=headline,
            body_html=body_html,
            action_url=verification_url,
            action_label="Verify Email Address",
        )
        if settings.APP_ENV == "development":
            logger.info("Dispatching email verification message to %s", recipient)
        await self._send_smtp(recipient, subject, html_body, plain_body)

    async def send_password_reset_email(self, recipient: str, raw_token: str) -> None:
        """Sends the single-use password reset link."""
        reset_url = f"{settings.FRONTEND_BASE_URL}/reset-password?token={raw_token}"
        expires_min = settings.RESET_TOKEN_EXPIRE_MINUTES
        subject = "Reset your password — Multi-Agent Orchestra"
        headline = "Reset your account password"
        body_html = f"""
        <p>We received a request to reset the password for your Multi-Agent Orchestra account.</p>
        <p>Click the button below to choose a new password (minimum 9 characters).</p>
        <p style="background-color: #252834; padding: 12px 16px; border-radius: 8px; border-left: 3px solid #E5A84B; font-size: 13px; color: #F4F4F5;">
          ⏱ <strong>Expiration Notice:</strong> This password reset link expires in <strong>{expires_min} minutes</strong> and can only be used once.
        </p>
        <p style="color: #71717A; font-size: 13px;">
          For security, resetting your password will automatically terminate all other active login sessions.
        </p>
        """
        plain_body = f"""Reset your Multi-Agent Orchestra password

We received a request to reset your password. Use the link below to choose a new password:
{reset_url}

This link expires in {expires_min} minutes and can only be used once.

Resetting your password will automatically log out all active sessions.

If you did not request this, your account remains secure and no action is required.
"""
        html_body = self._render_base_template(
            title="Password Reset",
            headline=headline,
            body_html=body_html,
            action_url=reset_url,
            action_label="Reset Password",
        )
        if settings.APP_ENV == "development":
            logger.info("Dispatching password reset message to %s", recipient)
        await self._send_smtp(recipient, subject, html_body, plain_body)


# Singleton email service
email_service = EmailService()
