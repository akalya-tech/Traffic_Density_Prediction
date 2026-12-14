
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

import streamlit as st
from db_connection import get_connection


def generate_otp():
    """Generate a secure six-digit OTP."""
    return str(secrets.randbelow(900000) + 100000)


def hash_otp(otp):
    """Hash OTP using HMAC-SHA256 and a private pepper."""
    pepper = st.secrets["otp"]["pepper"]

    return hmac.new(
        pepper.encode("utf-8"),
        otp.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def create_otp(user_id):
    """Create and store a new OTP with a five-minute expiry."""

    otp = generate_otp()
    otp_hash = hash_otp(otp)
    expires_at = datetime.now() + timedelta(minutes=5)

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Invalidate previous unverified OTPs
        cursor.execute(
            """
            DELETE FROM otp_verifications
            WHERE user_id = %s AND verified_at IS NULL
            """,
            (user_id,)
        )

        # Store the new OTP hash
        cursor.execute(
            """
            INSERT INTO otp_verifications
            (user_id, otp_hash, expires_at)
            VALUES (%s, %s, %s)
            """,
            (user_id, otp_hash, expires_at)
        )

        conn.commit()

        # Return OTP to the caller for SMS delivery
        return otp

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()


def verify_otp(user_id, entered_otp):
    """Verify OTP, expiry and maximum attempts."""

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT id, otp_hash, expires_at, attempts, verified_at
            FROM otp_verifications
            WHERE user_id = %s AND verified_at IS NULL
            ORDER BY id DESC
            LIMIT 1
            FOR UPDATE
            """,
            (user_id,)
        )

        record = cursor.fetchone()

        if record is None:
            conn.commit()
            return False, "No pending OTP found. Request a new OTP."

        if record["attempts"] >= 5:
            conn.commit()
            return False, "Too many attempts. Request a new OTP."

        if datetime.now() > record["expires_at"]:
            conn.commit()
            return False, "OTP expired. Request a new OTP."

        entered_hash = hash_otp(entered_otp)

        if not hmac.compare_digest(
            entered_hash,
            record["otp_hash"]
        ):
            cursor.execute(
                """
                UPDATE otp_verifications
                SET attempts = attempts + 1
                WHERE id = %s
                """,
                (record["id"],)
            )

            conn.commit()
            return False, "Incorrect OTP."

        cursor.execute(
            """
            UPDATE otp_verifications
            SET verified_at = NOW()
            WHERE id = %s
            """,
            (record["id"],)
        )

        conn.commit()
        return True, "OTP verified successfully!"

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()
