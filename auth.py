import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta

import streamlit as st
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from db_connection import get_connection
from mysql.connector import Error as MySQLError

_log = logging.getLogger("traffix.auth")

# MySQL error numbers that mean "cannot reach / not allowed into the database"
_CONNECTION_ERRNOS = {1044, 1045, 1049, 2002, 2003, 2005, 2006, 2013, 2026, 2055}
DB_UNAVAILABLE_MSG = "Cannot connect to the account database. Please try again later."


def _log_failure(where, exc):
    """Write the cause to the server log: error type and MySQL error number
    only. Never passwords, codes, tokens or secrets."""
    _log.error("%s failed: %s (mysql errno=%s)", where, type(exc).__name__, getattr(exc, "errno", None))


def _db_unavailable(exc):
    name = type(exc).__name__
    if name in ("StreamlitSecretNotFoundError", "KeyError"):
        return True
    return isinstance(exc, MySQLError) and getattr(exc, "errno", None) in _CONNECTION_ERRNOS


# PasswordHasher uses Argon2id by default.
ph = PasswordHasher()

MAX_OTP_ATTEMPTS = 5
OTP_EXPIRY_MINUTES = 5
OTP_RESEND_SECONDS = 60
RESET_EXPIRY_MINUTES = 20


def _hash_token(value):
    """Hash long, random reset tokens with SHA-256."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _hash_otp(otp):
    """
    HMAC protects short six-digit OTPs against offline brute-force attacks.
    Keep [otp].pepper in Streamlit secrets private and stable.
    """
    pepper = st.secrets["otp"]["pepper"]
    if not isinstance(pepper, str) or len(pepper) < 32:
        raise ValueError("OTP pepper must be a strong secret of at least 32 characters.")

    return hmac.new(
        pepper.encode("utf-8"),
        otp.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _valid_password(password):
    return isinstance(password, str) and len(password) >= 8


# --------------------------------------------------
# REGISTRATION
# --------------------------------------------------

def register_user(full_name, username, email, password):
    full_name = (full_name or "").strip()
    username = (username or "").strip()
    email = (email or "").strip().lower()

    if not full_name or not username or not email:
        return False, None, "Please complete all required fields."

    if not _valid_password(password):
        return False, None, "Password must contain at least 8 characters."

    conn = None
    cursor = None

    try:
        password_hash = ph.hash(password)
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO users
                (full_name, username, email, password_hash, email_verified)
            VALUES (%s, %s, %s, %s, 0)
            """,
            (full_name, username, email, password_hash),
        )

        conn.commit()
        return True, cursor.lastrowid, "Account created. Verify your email."

    except Exception as exc:
        if conn:
            conn.rollback()

        if getattr(exc, "errno", None) == 1062:
            return False, None, "Username, email, or mobile number already exists."

        _log_failure("register_user", exc)
        if _db_unavailable(exc):
            return False, None, DB_UNAVAILABLE_MSG

        return False, None, "Registration failed. Please try again."

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# --------------------------------------------------
# EMAIL OTP GENERATION AND RESENDING
# --------------------------------------------------

def create_email_otp(user_id, is_resend=False):
    """
    Create one active OTP for an unverified user.
    The is_resend argument is retained for compatibility with login.py.
    """
    conn = None
    cursor = None

    try:
        conn = get_connection()
        conn.start_transaction()
        cursor = conn.cursor()

        # Lock the user row so concurrent OTP requests for this account
        # cannot both create active codes.
        cursor.execute(
            """
            SELECT email_verified
            FROM users
            WHERE id = %s
            FOR UPDATE
            """,
            (user_id,),
        )
        user = cursor.fetchone()

        if not user:
            conn.rollback()
            return False, None, "Account not found."

        if user[0]:
            conn.rollback()
            return False, None, "Email is already verified."

        cursor.execute(
            """
            SELECT created_at
            FROM email_otp_verifications
            WHERE user_id = %s
            ORDER BY id DESC
            LIMIT 1
            FOR UPDATE
            """,
            (user_id,),
        )
        previous = cursor.fetchone()

        if previous and previous[0]:
            cursor.execute(
                "SELECT TIMESTAMPDIFF(SECOND, %s, NOW())",
                (previous[0],),
            )
            elapsed = cursor.fetchone()[0]

            if elapsed is not None and elapsed < OTP_RESEND_SECONDS:
                remaining = OTP_RESEND_SECONDS - elapsed
                conn.rollback()
                return (
                    False,
                    None,
                    f"Please wait {remaining} seconds before requesting another code.",
                )

        otp = f"{secrets.randbelow(1_000_000):06d}"
        otp_hash = _hash_otp(otp)

        cursor.execute(
            "DELETE FROM email_otp_verifications WHERE user_id = %s",
            (user_id,),
        )
        cursor.execute(
            """
            INSERT INTO email_otp_verifications
                (user_id, otp_hash, expires_at, attempts)
            VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL %s MINUTE), 0)
            """,
            (user_id, otp_hash, OTP_EXPIRY_MINUTES),
        )

        conn.commit()
        return True, otp, "OTP generated successfully."

    except Exception as exc:
        if conn:
            conn.rollback()
        _log_failure("create_email_otp", exc)
        if _db_unavailable(exc):
            return False, None, DB_UNAVAILABLE_MSG
        return False, None, "Could not generate verification code. Check the database and OTP secret."

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def delete_pending_email_otp(user_id):
    """
    Remove the current OTP if its email could not be delivered.
    Call this from login.py when send_email_otp(...) returns False.
    """
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM email_otp_verifications WHERE user_id = %s",
            (user_id,),
        )
        conn.commit()
        return True
    except Exception as exc:
        if conn:
            conn.rollback()
        _log_failure("delete_pending_email_otp", exc)
        return False
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# --------------------------------------------------
# VERIFY EMAIL OTP
# --------------------------------------------------

def verify_email_otp(user_id, entered_otp):
    entered_otp = str(entered_otp or "").strip()

    if len(entered_otp) != 6 or not entered_otp.isdigit():
        return False, "Enter a valid six-digit code."

    conn = None
    cursor = None

    try:
        conn = get_connection()
        conn.start_transaction()
        cursor = conn.cursor()

        # Lock the OTP row while checking attempts and updating its state.
        cursor.execute(
            """
            SELECT id, otp_hash, expires_at, attempts,
                   (NOW() > expires_at) AS is_expired
            FROM email_otp_verifications
            WHERE user_id = %s
            ORDER BY id DESC
            LIMIT 1
            FOR UPDATE
            """,
            (user_id,),
        )
        record = cursor.fetchone()

        if not record:
            conn.rollback()
            return False, "No active verification code. Request a new one."

        otp_id, stored_hash, expires_at, attempts, is_expired = record

        if attempts is None:
            attempts = 0

        if attempts >= MAX_OTP_ATTEMPTS:
            conn.rollback()
            return False, "Too many incorrect attempts. Request a new code."

        # Expiry is decided by the DATABASE clock (the same clock that wrote
        # expires_at). Never compare it with this PC's clock: TiDB Cloud runs
        # on UTC, a PC in India is 5.5 hours ahead, so every code looked expired.
        if is_expired:
            cursor.execute(
                "DELETE FROM email_otp_verifications WHERE id = %s",
                (otp_id,),
            )
            conn.commit()
            return False, "Verification code expired. Request a new one."

        entered_hash = _hash_otp(entered_otp)
        if not hmac.compare_digest(stored_hash, entered_hash):
            cursor.execute(
                """
                UPDATE email_otp_verifications
                SET attempts = attempts + 1
                WHERE id = %s
                """,
                (otp_id,),
            )
            conn.commit()
            return False, "Incorrect verification code."

        cursor.execute(
            """
            UPDATE users
            SET email_verified = 1,
                email_verification_token_hash = NULL,
                email_verification_expires_at = NULL
            WHERE id = %s
            """,
            (user_id,),
        )

        if cursor.rowcount != 1:
            conn.rollback()
            return False, "Account not found. Please try again."

        cursor.execute(
            "DELETE FROM email_otp_verifications WHERE user_id = %s",
            (user_id,),
        )

        conn.commit()
        return True, "Email verified successfully."

    except Exception as exc:
        if conn:
            conn.rollback()
        _log_failure("verify_email_otp", exc)
        if _db_unavailable(exc):
            return False, DB_UNAVAILABLE_MSG
        return False, "Email verification failed. Please try again."

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# --------------------------------------------------
# LOGIN - USERNAME OR EMAIL + PASSWORD ONLY
# --------------------------------------------------

def login_user(username_or_email, password):
    identifier = (username_or_email or "").strip()

    if not identifier or not isinstance(password, str) or not password:
        return False, None, None, "Enter your username/email and password."

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, password_hash, full_name, email_verified
            FROM users
            WHERE username = %s OR email = %s
            LIMIT 1
            """,
            (identifier, identifier.lower()),
        )
        user = cursor.fetchone()

        if not user:
            return False, None, None, "Invalid username/email or password."

        user_id, stored_hash, full_name, email_verified = user

        try:
            password_matches = ph.verify(stored_hash, password)
        except (VerifyMismatchError, InvalidHashError, VerificationError):
            return False, None, None, "Invalid username/email or password."

        if not password_matches:
            return False, None, None, "Invalid username/email or password."

        # Upgrade older Argon2 parameters automatically after successful login.
        if ph.check_needs_rehash(stored_hash):
            new_hash = ph.hash(password)
            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (new_hash, user_id),
            )
            conn.commit()

        if not email_verified:
            return (
                False,
                user_id,
                full_name,
                "Please verify your email before logging in.",
            )

        # TOTP is intentionally not checked here. It is optional in Settings.
        return True, user_id, full_name, "Login successful."

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# --------------------------------------------------
# PASSWORD RESET TOKEN
# --------------------------------------------------

def create_password_reset_token(email):
    """
    Requires password_reset_tokens table.
    Returns the raw token only after the database transaction succeeds.
    """
    email = (email or "").strip().lower()
    if not email:
        return None

    conn = None
    cursor = None

    try:
        conn = get_connection()
        conn.start_transaction()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE email = %s FOR UPDATE",
            (email,),
        )
        user = cursor.fetchone()

        if not user:
            conn.rollback()
            return None

        user_id = user[0]
        token = secrets.token_urlsafe(32)
        token_hash = _hash_token(token)

        cursor.execute(
            """
            UPDATE password_reset_tokens
            SET used_at = NOW()
            WHERE user_id = %s AND used_at IS NULL
            """,
            (user_id,),
        )
        cursor.execute(
            """
            INSERT INTO password_reset_tokens
                (user_id, token_hash, expires_at)
            VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL %s MINUTE))
            """,
            (user_id, token_hash, RESET_EXPIRY_MINUTES),
        )

        conn.commit()
        return token

    except Exception as exc:
        if conn:
            conn.rollback()
        _log_failure("create_password_reset_token", exc)
        return None

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

def reset_password(token, new_password):
    if not token or not _valid_password(new_password):
        return False, "Password must contain at least 8 characters."

    conn = None
    cursor = None

    try:
        conn = get_connection()
        conn.start_transaction()
        cursor = conn.cursor()

        token_hash = _hash_token(token)

        cursor.execute(
            """
            SELECT id, user_id, expires_at, (NOW() > expires_at) AS is_expired
            FROM password_reset_tokens
            WHERE token_hash = %s AND used_at IS NULL
            LIMIT 1
            FOR UPDATE
            """,
            (token_hash,),
        )
        record = cursor.fetchone()

        if not record:
            conn.rollback()
            return False, "Invalid or already used reset link."

        token_id, user_id, expires_at, is_expired = record

        if is_expired:          # database clock, see verify_email_otp
            conn.rollback()
            return False, "Reset link has expired. Request a new one."

        password_hash = ph.hash(new_password)

        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (password_hash, user_id),
        )
        if cursor.rowcount != 1:
            conn.rollback()
            return False, "Account not found. Please try again."

        # Consume this token and invalidate all other outstanding tokens.
        cursor.execute(
            """
            UPDATE password_reset_tokens
            SET used_at = NOW()
            WHERE user_id = %s AND used_at IS NULL
            """,
            (user_id,),
        )

        conn.commit()
        return True, "Password reset successfully. Please log in."

    except Exception as exc:
        if conn:
            conn.rollback()
        _log_failure("reset_password", exc)
        if _db_unavailable(exc):
            return False, DB_UNAVAILABLE_MSG
        return False, "Could not reset password. Please try again."

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
