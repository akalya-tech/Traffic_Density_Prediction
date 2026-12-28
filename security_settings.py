"""
Optional Google Authenticator card for the Settings > Account tab.

It never blocks sign-in or the dashboard. The user can turn it on or off
at any time from Settings.
"""
import time

import streamlit as st

from auth import login_user
from totp_service import (
    generate_totp_secret,
    generate_qr_code,
    verify_totp_code,
    get_totp_secret,
    enable_totp,
    disable_totp,
)

MAX_FAILS = 5
LOCK_SECONDS = 60
PENDING_KEY = "totp_setup_pending"   # also cleared by logout_user() in app.py


def _lock_remaining():
    return max(0, int(st.session_state.get("totp_lock_until", 0) - time.time()))


def _register_failure():
    fails = st.session_state.get("totp_fails", 0) + 1
    if fails >= MAX_FAILS:
        st.session_state["totp_lock_until"] = time.time() + LOCK_SECONDS
        fails = 0
    st.session_state["totp_fails"] = fails


def _clear_failures():
    st.session_state["totp_fails"] = 0
    st.session_state.pop("totp_lock_until", None)


def render_authenticator_card(user_id, username, section):
    """`section` is app.py's section(title, subtitle) HTML helper."""
    st.markdown(
        section(
            "Google Authenticator (optional)",
            "Adds a second security step. When it is on, signing in asks "
            "for a code from your phone after your password.",
        ),
        unsafe_allow_html=True,
    )

    if not user_id:
        st.info("Sign in again to manage the authenticator.")
        return

    try:
        enabled = get_totp_secret(user_id) is not None
    except Exception:
        st.error("Could not read your security settings. Check the database.")
        return

    locked = _lock_remaining()
    if locked:
        st.warning(f"Too many wrong attempts. Try again in {locked} seconds.")

    # ---------------- ALREADY ENABLED ----------------
    if enabled:
        st.success("Google Authenticator is ON for your account.")
        with st.form("totp_disable_form", border=False):
            password = st.text_input(
                "Enter your account password to turn it off",
                type="password",
                key="totp_disable_pw",
            )
            turn_off = st.form_submit_button("Turn off Google Authenticator")

        if turn_off:
            if locked:
                return
            if not password:
                st.warning("Enter your password.")
                return
            try:
                ok, _uid, _name, _msg = login_user(username, password)
            except Exception:
                st.error("Could not check your password. Please try again.")
                return
            if not ok:
                _register_failure()
                st.error("Incorrect password.")
                return
            try:
                disable_totp(user_id)
            except Exception:
                st.error("Could not turn it off. Please try again.")
                return
            _clear_failures()
            st.session_state["settings_flash"] = "Google Authenticator turned off."
            st.rerun()
        return

    # ---------------- NOT ENABLED: START SETUP ----------------
    secret = st.session_state.get(PENDING_KEY)

    if not secret:
        st.info("Google Authenticator is OFF. Turning it on is optional.")
        if st.button("Set up Google Authenticator", key="totp_start", type="primary"):
            st.session_state[PENDING_KEY] = generate_totp_secret()
            st.rerun()
        return

    # ---------------- SETUP IN PROGRESS ----------------
    st.markdown(
        "**1.** Open Google Authenticator on your phone and tap **+**, "
        "then **Scan a QR code**.\n\n"
        "**2.** Scan this code (or type the key below it):"
    )
    q1, q2 = st.columns([1, 2])
    with q1:
        st.image(generate_qr_code(username, secret), width=200)
    with q2:
        st.caption("Can't scan? Choose *Enter a setup key* and type:")
        st.code(secret, language=None)

    st.markdown("**3.** Type the 6-digit code shown in the app to confirm:")
    with st.form("totp_confirm_form", border=False):
        code = st.text_input("6-digit code", max_chars=6, key="totp_confirm_code")
        confirm = st.form_submit_button("Confirm and turn on")

    if confirm:
        if locked:
            return
        code = code.strip()
        if not (code.isdigit() and len(code) == 6):
            st.warning("Enter the 6-digit code from the app.")
        elif not verify_totp_code(secret, code):
            _register_failure()
            st.error("That code is not correct. Wait for a new code and try again.")
        else:
            try:
                enable_totp(user_id, secret)
            except Exception:
                st.error("Could not save the setting. Please try again.")
                return
            st.session_state.pop(PENDING_KEY, None)
            _clear_failures()
            st.session_state["settings_flash"] = "Google Authenticator is now ON."
            st.rerun()

    if st.button("Cancel setup", key="totp_cancel"):
        st.session_state.pop(PENDING_KEY, None)
        st.rerun()