
import base64
import re
from pathlib import Path

import streamlit as st

from auth import register_user, login_user
from db_connection import get_connection
from totp_service import (
    get_or_create_totp_secret,
    generate_qr_code,
    verify_totp_code
)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

LOGO_PATH = Path(__file__).parent / "assets" / "logo.jpg"


@st.cache_data
def get_logo_base64():
    if LOGO_PATH.exists():
        return base64.b64encode(LOGO_PATH.read_bytes()).decode()
    return None


# --------------------------------------------------
# LOGIN PAGE CSS
# --------------------------------------------------

LOGIN_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');

.stApp {
    background: #f5f3ee;
}

header[data-testid="stHeader"] {
    display: none;
}

footer {
    visibility: hidden;
}

.block-container {
    max-width: 1380px;
    padding-top: 2rem;
}

.st-key-auth_shell {
    background: white;
    border-radius: 28px;
    overflow: hidden;
    box-shadow: 0 24px 80px rgba(46,42,31,0.10);
    font-family: "DM Sans", sans-serif;
}

.st-key-auth_shell [data-testid="stHorizontalBlock"] {
    gap: 0;
}

.st-key-auth_shell [data-testid="stColumn"]:last-child {
    padding: 2.2rem 3rem;
}

.hero {
    min-height: 740px;
    padding: 3rem;
    color: white;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background: linear-gradient(135deg,#061d4f,#073e89,#078ee8);
    font-family: "DM Sans", sans-serif;
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
}

.brand-logo {
    height: 44px;
    width: 56px;
    object-fit: contain;
    background: white;
    border-radius: 12px;
    padding: 4px;
}

.brand-name {
    font-size: 20px;
    font-weight: 700;
    color: white;
}

.hero-title {
    font-size: 38px;
    font-weight: 600;
    line-height: 1.2;
    color: white;
}

.hero-text {
    margin-top: 1.5rem;
    font-size: 16px;
    line-height: 1.7;
    color: rgba(255,255,255,.75);
}

.hero-pill {
    margin-bottom: 2rem;
    padding: 12px;
    border-radius: 14px;
    background: #07387f;
    font-size: 12px;
    color: white;
}

.hero-footer {
    font-size: 12px;
    color: rgba(255,255,255,.6);
}

.eyebrow {
    margin-top: 1.5rem;
    font-size: 14px;
    font-weight: 600;
    color: #87847b;
}

.form-title {
    font-size: 36px;
    font-weight: 700;
    color: #20201e;
}

.form-sub {
    margin-bottom: 1.5rem;
    font-size: 14px;
    color: #77746c;
}

.st-key-auth_shell label p {
    color: #20201e !important;
    font-weight: 600;
}

/* Input boxes */
.st-key-auth_shell div[data-baseweb="input"] {
    height: 48px;
    background: #fcfbf9;
    border: 1px solid #ddd9d0;
    border-radius: 12px;
}

.st-key-auth_shell div[data-baseweb="input"]:focus-within {
    border-color: #22221f;
    background: #ffffff;
}

.st-key-auth_shell div[data-baseweb="input"] > div {
    background: transparent;
}

.st-key-auth_shell div[data-baseweb="base-input"] {
    height: 100% !important;
    background: transparent !important;
}

.st-key-auth_shell input {
    height: 100% !important;
    line-height: 1.2 !important;
    padding: 0 1rem !important;
    background: transparent !important;
    color: #20201e !important;
    -webkit-text-fill-color: #20201e !important;
    caret-color: #20201e !important;
}

.st-key-auth_shell input::placeholder {
    color: #aaa69d !important;
    -webkit-text-fill-color: #aaa69d !important;
    opacity: 1 !important;
}

.st-key-auth_shell div[data-baseweb="input"] button {
    background: transparent;
    color: #858178;
}

.st-key-auth_shell div[data-baseweb="input"] button svg {
    fill: #858178;
}

.st-key-auth_shell input:-webkit-autofill,
.st-key-auth_shell input:-webkit-autofill:focus {
    -webkit-box-shadow: 0 0 0 1000px #fcfbf9 inset !important;
    -webkit-text-fill-color: #20201e !important;
}

/* Buttons */
.st-key-auth_shell [data-testid="stFormSubmitButton"] button {
    width: 100%;
    height: 48px;
    border: none;
    border-radius: 12px;
    background: #22221f;
}

.st-key-auth_shell [data-testid="stFormSubmitButton"] button:hover {
    background: #343430;
}

.st-key-auth_shell [data-testid="stFormSubmitButton"] button p {
    color: white;
    font-weight: 600;
}

.st-key-switch_mode {
    margin-top: 1rem;
}

.st-key-switch_mode button {
    background: transparent;
    border: none;
}

.st-key-switch_mode button p {
    color: #20201e;
    font-weight: 600;
}

.st-key-auth_shell [data-testid="stAlert"] p {
    color: #20201e;
}
</style>
"""


# --------------------------------------------------
# HERO SECTION
# --------------------------------------------------

def _hero_html():

    logo = get_logo_base64()

    logo_tag = (
        f'<img class="brand-logo" src="data:image/jpeg;base64,{logo}">'
        if logo else ""
    )

    return (
        '<div class="hero">'
        f'<div class="brand">{logo_tag}'
        '<span class="brand-name">TRAFFIX</span></div>'
        '<div>'
        '<div class="hero-pill">'
        'AI-powered traffic prediction | Smart congestion insights'
        '</div>'
        '<div class="hero-title">'
        'Predict traffic. Beat congestion.<br>'
        'Smarter roads start with data.'
        '</div>'
        '<div class="hero-text">'
        'Monitor traffic density, find peak hours, '
        'and get AI-based predictions in one dashboard.'
        '</div>'
        '</div>'
        '<div class="hero-footer">'
        '© 2026 TRAFFIX | Academic Project'
        '</div>'
        '</div>'
    )


# --------------------------------------------------
# PAGE HEADING
# --------------------------------------------------

def _heading(eyebrow, title, subtitle):

    st.markdown(
        f'<div class="eyebrow">{eyebrow}</div>'
        f'<div class="form-title">{title}</div>'
        f'<div class="form-sub">{subtitle}</div>',
        unsafe_allow_html=True
    )


# --------------------------------------------------
# SWITCH LOGIN / REGISTER
# --------------------------------------------------

def _switch_mode():

    current = st.session_state.get("auth_mode", "login")

    st.session_state["auth_mode"] = (
        "register" if current == "login" else "login"
    )


# --------------------------------------------------
# GET AUTHENTICATOR STATUS
# --------------------------------------------------

def get_totp_status(user_id):

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT totp_enabled
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        result = cursor.fetchone()

        if result is None:
            return False

        return bool(result[0])

    finally:
        cursor.close()
        conn.close()


def enable_totp(user_id):

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            UPDATE users
            SET totp_enabled = TRUE
            WHERE id = %s
            """,
            (user_id,)
        )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()


def clear_totp_session():

    for key in [
        "totp_setup_pending",
        "totp_pending",
        "pending_user_id",
        "pending_username"
    ]:
        st.session_state.pop(key, None)


# --------------------------------------------------
# LOGIN FORM - STEP 1
# --------------------------------------------------

def _login_form():

    _heading(
        "Welcome back",
        "Sign in to TRAFFIX",
        "Enter your username and password."
    )

    with st.form("login_form", border=False):

        username = st.text_input(
            "Username",
            placeholder="Enter your username"
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password"
        )

        submitted = st.form_submit_button(
            "Sign in",
            use_container_width=True
        )

    if submitted:

        if not username or not password:
            st.warning("Please enter your username and password.")
            return

        success, user_id, mobile_number = login_user(
            username, password
        )

        if not success:
            st.error("Invalid username or password.")
            return

        try:
            st.session_state["pending_user_id"] = user_id
            st.session_state["pending_username"] = username

            if get_totp_status(user_id):

                st.session_state["totp_pending"] = True

            else:

                # First-time authenticator setup
                st.session_state["totp_setup_pending"] = True

            st.rerun()

        except Exception:
            clear_totp_session()
            st.error("Unable to start authenticator verification.")


# --------------------------------------------------
# FIRST-TIME AUTHENTICATOR SETUP
# --------------------------------------------------

def _authenticator_setup():

    _heading(
        "Account security",
        "Set up Google Authenticator",
        "Connect your mobile authenticator app to TRAFFIX."
    )

    user_id = st.session_state["pending_user_id"]
    username = st.session_state["pending_username"]

    try:
        secret = get_or_create_totp_secret(user_id)

        if not secret:
            st.error("Unable to create authenticator secret.")
            return

        qr_image = generate_qr_code(username, secret)

        st.write("Follow these steps:")

        st.write("1. Install Google Authenticator on your phone.")

        st.write("2. Open the app and tap the + button.")

        st.write("3. Select Scan a QR code.")

        st.write("4. Scan the QR code shown below.")

        st.image(qr_image, width=220)

        with st.form("totp_setup_form", border=False):

            code = st.text_input(
                "Enter your 6-digit authenticator code",
                max_chars=6,
                placeholder="Enter verification code"
            )

            submitted = st.form_submit_button(
                "Verify and Enable",
                use_container_width=True
            )

        if submitted:

            if not verify_totp_code(secret, code.strip()):
                st.error("Invalid code. Please try again.")
                return

            enable_totp(user_id)

            st.session_state["logged_in"] = True
            st.session_state["username"] = username

            clear_totp_session()

            st.success("Google Authenticator enabled successfully!")
            st.rerun()

    except Exception:
        st.error("Authenticator setup failed. Please try again.")


# --------------------------------------------------
# AUTHENTICATOR LOGIN - STEP 2
# --------------------------------------------------

def _authenticator_login():

    _heading(
        "Two-factor authentication",
        "Verify your identity",
        "Open Google Authenticator and enter your current code."
    )

    with st.form("totp_login_form", border=False):

        code = st.text_input(
            "6-digit verification code",
            max_chars=6,
            placeholder="Enter authenticator code"
        )

        submitted = st.form_submit_button(
            "Verify Login",
            use_container_width=True
        )

    if submitted:

        if not code.isdigit() or len(code) != 6:
            st.warning("Please enter a valid six-digit code.")
            return

        user_id = st.session_state["pending_user_id"]
        username = st.session_state["pending_username"]

        try:
            secret = get_or_create_totp_secret(user_id)

            if secret and verify_totp_code(secret, code.strip()):

                st.session_state["logged_in"] = True
                st.session_state["username"] = username

                clear_totp_session()

                st.success("Authenticator verification successful!")
                st.rerun()

            else:
                st.error("Incorrect or expired authenticator code.")

        except Exception:
            st.error("Unable to verify the authenticator code.")


# --------------------------------------------------
# REGISTRATION FORM
# --------------------------------------------------

def _register_form():

    _heading(
        "Get started",
        "Create your account",
        "Register to use the TRAFFIX traffic dashboard."
    )

    with st.form("register_form", border=False):

        new_username = st.text_input(
            "Username",
            placeholder="Choose a username"
        )

        email = st.text_input(
            "Email address",
            placeholder="you@example.com"
        )

        new_password = st.text_input(
            "Password",
            type="password",
            placeholder="Minimum 8 characters"
        )

        confirm_password = st.text_input(
            "Confirm password",
            type="password",
            placeholder="Re-enter your password"
        )

        submitted = st.form_submit_button(
            "Create account",
            use_container_width=True
        )

    if submitted:

        if not all([
            new_username,
            email,
            new_password,
            confirm_password
        ]):
            st.warning("Please fill in all fields.")

        elif not EMAIL_PATTERN.match(email):
            st.error("Enter a valid email address.")

        elif len(new_password) < 8:
            st.error("Password must contain at least 8 characters.")

        elif new_password != confirm_password:
            st.error("Passwords do not match.")

        else:

            success, message = register_user(
                new_username,
                email,
                new_password
            )

            if success:
                st.success(message)
                st.info(
                    "Your account is ready. Sign in to set up "
                    "Google Authenticator."
                )

            else:
                st.error(message)


# --------------------------------------------------
# MAIN LOGIN PAGE
# --------------------------------------------------

def show_login():

    st.session_state.setdefault("auth_mode", "login")

    st.markdown(
        LOGIN_CSS,
        unsafe_allow_html=True
    )

    with st.container(key="auth_shell"):

        left, right = st.columns(
            [1.04, 0.96],
            gap="small"
        )

        with left:
            st.markdown(
                _hero_html(),
                unsafe_allow_html=True
            )

        with right:

            if st.session_state.get("totp_setup_pending", False):

                _authenticator_setup()

            elif st.session_state.get("totp_pending", False):

                _authenticator_login()

            elif st.session_state["auth_mode"] == "login":

                _login_form()

                st.button(
                    "New to TRAFFIX? Create an account",
                    key="switch_mode",
                    on_click=_switch_mode
                )

            else:

                _register_form()

                st.button(
                    "Already have an account? Sign in",
                    key="switch_mode",
                    on_click=_switch_mode
                )
