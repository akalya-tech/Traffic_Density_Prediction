import pyotp
import qrcode
from io import BytesIO

from db_connection import get_connection


def generate_totp_secret():
    """Generate a unique secret for each user."""
    return pyotp.random_base32()


def get_or_create_totp_secret(user_id):
    """Get an existing secret or create a new one."""

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT totp_secret FROM users WHERE id = %s",
            (user_id,)
        )

        result = cursor.fetchone()

        if result is None:
            return None

        secret = result[0]

        if not secret:
            secret = generate_totp_secret()

            cursor.execute(
                """
                UPDATE users
                SET totp_secret = %s
                WHERE id = %s
                """,
                (secret, user_id)
            )

            conn.commit()

        return secret

    finally:
        cursor.close()
        conn.close()


def generate_qr_code(username, secret):
    """Generate a QR code for Google Authenticator."""

    totp = pyotp.TOTP(secret)

    provisioning_uri = totp.provisioning_uri(
        name=username,
        issuer_name="TRAFFIX"
    )

    qr = qrcode.make(provisioning_uri)

    image_buffer = BytesIO()
    qr.save(image_buffer, format="PNG")
    image_buffer.seek(0)

    return image_buffer


def verify_totp_code(secret, entered_code):
    """Verify the six-digit authenticator code."""

    if not entered_code.isdigit() or len(entered_code) != 6:
        return False

    totp = pyotp.TOTP(secret)

    return totp.verify(
        entered_code,
        valid_window=1
    )


# --------------------------------------------------
# OPTIONAL AUTHENTICATOR: ENABLE / DISABLE FROM SETTINGS
# --------------------------------------------------
# A user counts as "enabled" only when users.totp_secret is filled in.
# The secret is saved ONLY after the user proves it works by typing a valid
# code, so a half-finished setup never turns the feature on.
# (Do not call get_or_create_totp_secret for setup: it saves immediately.)

def get_totp_secret(user_id):
    """Return the saved secret, or None when the authenticator is off."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT totp_secret FROM users WHERE id = %s",
            (user_id,)
        )
        row = cursor.fetchone()
        return row[0] if row and row[0] else None

    finally:
        cursor.close()
        conn.close()


def is_totp_enabled(user_id):
    return get_totp_secret(user_id) is not None


def enable_totp(user_id, secret):
    """Save a secret that the user has already confirmed with a valid code."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "UPDATE users SET totp_secret = %s WHERE id = %s",
            (secret, user_id)
        )
        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()


def disable_totp(user_id):
    """Turn the authenticator off by removing the saved secret."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "UPDATE users SET totp_secret = NULL WHERE id = %s",
            (user_id,)
        )
        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()