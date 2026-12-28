"""
Role-based access for TRAFFIX.

Two roles:
  user  - can open the pages listed in USER_PAGES below
  admin - can open everything

To change what normal users can see, edit USER_PAGES only.
Every page name must match a name in NAV_ITEMS in app.py.
"""
import streamlit as st

from db_connection import get_connection

ADMIN = "admin"
USER = "user"

# Pages a normal user can open. Anything not listed here is admin-only.
USER_PAGES = {
    "Dashboard",
    "Traffic Density Predictor",
    "Peak Hour Analysis",
    "Future Prediction",
    "Traffic Reports",
    "Settings",          # Preferences, Account, About (Data & Storage is admin-only)
}


def get_user_role(user_id):
    """
    Read the role from MySQL. Fails safe: if the role column is missing, the
    database is unreachable, or the value is unknown, the user gets the
    normal 'user' role, never admin.
    """
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT role FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
        return ADMIN if row and row[0] == ADMIN else USER
    except Exception:
        return USER
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def current_role():
    return ADMIN if st.session_state.get("role") == ADMIN else USER


def is_admin():
    return current_role() == ADMIN


def can_access(page_name):
    return is_admin() or page_name in USER_PAGES