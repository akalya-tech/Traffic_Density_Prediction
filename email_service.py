import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

import streamlit as st

logger = logging.getLogger("traffix.email")


def _send_email(receiver_email, subject, body):
    """
    Send one email through SMTP.
    Returns (True, message) or (False, message).
    Passwords and OTP codes are never written to logs.
    """
    try:
        cfg = st.secrets["email"]
        sender_email = str(cfg["sender_email"]).strip()
        # Google shows App Passwords in groups with spaces; remove them.
        app_password = "".join(str(cfg["app_password"]).split())
        smtp_server = str(cfg["smtp_server"]).strip()
        smtp_port = int(cfg["smtp_port"])

        message = EmailMessage()
        message["From"] = formataddr(("TRAFFIX", sender_email))
        message["To"] = receiver_email
        message["Subject"] = subject
        message.set_content(body)

        context = ssl.create_default_context()

        if smtp_port == 465:
            server = smtplib.SMTP_SSL(
                smtp_server, smtp_port, timeout=20, context=context
            )
        else:
            server = smtplib.SMTP(smtp_server, smtp_port, timeout=20)

        with server:
            server.ehlo()
            if smtp_port != 465:
                server.starttls(context=context)
                server.ehlo()
            server.login(sender_email, app_password)
            server.send_message(message)

        return True, "Email sent successfully."

    except smtplib.SMTPAuthenticationError as exc:
        # Gmail answered 535: wrong sender / wrong or revoked App Password.
        logger.error("SMTP login rejected (code %s). Check sender_email and "
                     "app_password in secrets.toml.", exc.smtp_code)
        return False, f"SMTPAuthenticationError: login rejected (code {exc.smtp_code})"

    except Exception as exc:
        logger.error("Email sending failed: %s", type(exc).__name__)
        return False, f"{type(exc).__name__}: {exc}"


def send_email_otp(receiver_email, otp):
    body = f"""
Welcome to TRAFFIX!

Your email verification code is:

{otp}

This code expires in 5 minutes.

If you did not create a TRAFFIX account, please ignore this email.

TRAFFIX - Smart Traffic Intelligence System
"""
    return _send_email(
        receiver_email,
        "TRAFFIX - Email Verification Code",
        body,
    )


def send_password_reset_email(receiver_email, reset_token):
    try:
        app_url = str(st.secrets["email"]["app_url"]).strip().rstrip("/")
    except Exception:
        return False, "app_url is missing in secrets.toml"

    reset_link = f"{app_url}/?reset={reset_token}"

    body = f"""
Hello,

We received a request to reset your TRAFFIX password.

Use the secure link below to create a new password:

{reset_link}

This link expires in 20 minutes and can only be used once.

If you did not request a password reset, ignore this email.

TRAFFIX - Smart Traffic Intelligence System
"""
    return _send_email(
        receiver_email,
        "TRAFFIX - Password Reset",
        body,
    )