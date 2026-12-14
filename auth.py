
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from db_connection import get_connection


# Create Argon2id password hasher
ph = PasswordHasher()


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

def register_user(username, email, password, mobile_number=None):

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Hash password using Argon2id
        password_hash = ph.hash(password)

        query = """
        INSERT INTO users
        (username, email, password_hash, mobile_number)
        VALUES (%s, %s, %s, %s)
        """

        cursor.execute(
            query,
            (username, email, password_hash, mobile_number)
        )

        conn.commit()

        return True, "Registration successful!"

    except Exception:
        conn.rollback()

        return False, (
            "Registration failed. Username, email or "
            "mobile number may already exist."
        )

    finally:
        cursor.close()
        conn.close()


# --------------------------------------------------
# USER LOGIN - PASSWORD VERIFICATION
# --------------------------------------------------

def login_user(username, password):

    conn = get_connection()
    cursor = conn.cursor()

    try:
        query = """
        SELECT id, password_hash, mobile_number
        FROM users
        WHERE username = %s
        """

        cursor.execute(query, (username,))

        result = cursor.fetchone()

        if result is None:
            return False, None, None

        user_id, stored_hash, mobile_number = result

        # Verify password using Argon2id
        ph.verify(stored_hash, password)

        return True, user_id, mobile_number

    except (VerifyMismatchError, InvalidHashError):
        return False, None, None

    finally:
        cursor.close()
        conn.close()
