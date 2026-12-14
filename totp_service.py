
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
