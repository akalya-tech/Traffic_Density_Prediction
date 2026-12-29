import base64
import logging
import re
import time
from pathlib import Path

import streamlit as st

from auth import (
    register_user,
    login_user,
    create_email_otp,
    verify_email_otp,
    delete_pending_email_otp,
    create_password_reset_token,
    reset_password,
)
from db_connection import get_connection
from mysql.connector import Error as MySQLError
from permissions import get_user_role
from totp_service import get_totp_secret, verify_totp_code
from email_service import (
    send_email_otp,
    send_password_reset_email,
)


# ==================================================
# CONFIGURATION
# ==================================================

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LOGO_PATH = Path(__file__).parent / "assets" / "logo.jpg"


@st.cache_data
def get_logo_base64():
    if LOGO_PATH.exists():
        return base64.b64encode(LOGO_PATH.read_bytes()).decode("utf-8")
    return None


def get_user_profile(user_id):
    """Fetch the user's account details and always close the connection."""
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT username, email, full_name
            FROM users
            WHERE id = %s
            """,
            (user_id,),
        )
        return cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def clear_pending_auth():
    for key in (
        "pending_user_id",
        "pending_email",
        "pending_full_name",
        "pending_username",
        "pending_email_delivery_failed",
        "pending_totp_user_id",
        "auth_notice",
    ):
        st.session_state.pop(key, None)


def set_pending_auth(user_id, email, full_name=""):
    st.session_state["pending_user_id"] = user_id
    st.session_state["pending_email"] = email
    st.session_state["pending_full_name"] = full_name or ""
    st.session_state["auth_mode"] = "verify_email"


def start_email_verification(user_id, email, full_name=""):
    """
    Generate and send an OTP.

    If email delivery fails, remove the unsent OTP so the user is not left
    with a code they never received. The user can retry from the verification
    screen.
    """
    set_pending_auth(user_id, email, full_name)

    success, otp, message = create_email_otp(user_id)
    if not success:
        st.session_state["pending_email_delivery_failed"] = True
        return False, message

    sent, email_message = send_email_otp(email, otp)

    if not sent:
        # This helper is included in the refined auth.py.
        delete_pending_email_otp(user_id)
        st.session_state["pending_email_delivery_failed"] = True
        return False, "Email could not be sent. Please try again."

    st.session_state["pending_email_delivery_failed"] = False
    return True, "Verification code sent to your email."


def complete_login(user_id):
    """Create a normal session after password and email verification."""
    profile = get_user_profile(user_id)

    if not profile:
        st.error("Unable to load your account details.")
        return

    username, _email, full_name = profile

    st.session_state["logged_in"] = True
    st.session_state["user_id"] = user_id
    st.session_state["username"] = username
    st.session_state["full_name"] = full_name or username
    st.session_state["role"] = get_user_role(user_id)

    clear_pending_auth()
    st.session_state["auth_mode"] = "login"
    st.rerun()


# ==================================================
# LOGIN PAGE DESIGN
# ==================================================

LOGIN_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');

.stApp {
    background: #f2f6fc;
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
    padding-bottom: 2rem;
}

.st-key-auth_shell {
    background: white;
    border-radius: 26px;
    overflow: hidden;
    box-shadow: 0 24px 80px rgba(15, 35, 70, 0.12);
    font-family: "DM Sans", sans-serif;
}

.st-key-auth_shell [data-testid="stHorizontalBlock"] {
    gap: 0;
}

.st-key-auth_shell [data-testid="stColumn"]:last-child {
    padding: 2rem 3rem;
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
    font-size: 21px;
    font-weight: 700;
    color: white;
}

.hero-title {
    font-size: 38px;
    font-weight: 700;
    line-height: 1.2;
    color: white;
}

.hero-text {
    margin-top: 1.5rem;
    font-size: 16px;
    line-height: 1.7;
    color: rgba(255,255,255,.8);
}

.hero-pill {
    display: inline-block;
    margin-bottom: 2rem;
    padding: 12px 16px;
    border-radius: 14px;
    background: rgba(255,255,255,.14);
    font-size: 12px;
    color: white;
}

.hero-footer {
    font-size: 12px;
    color: rgba(255,255,255,.65);
}

.eyebrow {
    margin-top: 1rem;
    font-size: 13px;
    font-weight: 700;
    color: #1476d4;
}

.form-title {
    font-size: 32px;
    font-weight: 700;
    color: #14233c;
}

.form-sub {
    margin-bottom: 1.2rem;
    font-size: 14px;
    color: #718096;
}

.st-key-auth_shell label p {
    color: #26364d !important;
    font-weight: 600;
}

/* Both selectors on purpose: older Streamlit draws the box as a BaseWeb input,
   newer Streamlit (no BaseWeb) uses stTextInputRootElement. */
.st-key-auth_shell div[data-baseweb="input"],
.st-key-auth_shell [data-testid="stTextInputRootElement"] {
    min-height: 46px;
    background: #f8faff !important;
    border: 1px solid #dce5f1 !important;
    border-radius: 11px;
}

.st-key-auth_shell div[data-baseweb="input"]:focus-within,
.st-key-auth_shell [data-testid="stTextInputRootElement"]:focus-within {
    border-color: #1685e8 !important;
    background: white !important;
}

.st-key-auth_shell div[data-baseweb="input"] > div,
.st-key-auth_shell [data-testid="stTextInputRootElement"] > div {
    background: transparent !important;
}

.st-key-auth_shell input {
    background: transparent !important;
    color: #14233c !important;
    -webkit-text-fill-color: #14233c !important;
    caret-color: #14233c !important;
}

/* Keep the show/hide-password eye visible on the light box */
.st-key-auth_shell [data-testid="stTextInputRootElement"] button,
.st-key-auth_shell [data-testid="stTextInputRootElement"] button svg,
.st-key-auth_shell div[data-baseweb="input"] button,
.st-key-auth_shell div[data-baseweb="input"] button svg {
    color: #5b6b82 !important;
}

/* Browser autofill must not repaint the box */
.st-key-auth_shell input:-webkit-autofill {
    -webkit-box-shadow: 0 0 0 1000px #f8faff inset !important;
    -webkit-text-fill-color: #14233c !important;
}

.st-key-auth_shell input::placeholder {
    color: #9aa8bb !important;
    -webkit-text-fill-color: #9aa8bb !important;
    opacity: 1 !important;
}

.st-key-auth_shell [data-testid="stFormSubmitButton"] button {
    width: 100%;
    min-height: 46px;
    border: none;
    border-radius: 11px;
    background: #086bc5;
}

.st-key-auth_shell [data-testid="stFormSubmitButton"] button:hover {
    background: #07549b;
}

.st-key-auth_shell [data-testid="stFormSubmitButton"] button p {
    color: white;
    font-weight: 700;
}

.st-key-auth_shell [data-testid="stAlert"] p {
    color: #26364d;
}

.st-key-auth_shell .stButton button {
    border-radius: 10px;
}

@media (max-width: 850px) {
    .hero {
        min-height: 300px;
        padding: 2rem;
    }
}
</style>
"""


# ==================================================
# LEFT HERO PANEL
# ==================================================

def hero_html():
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


def heading(eyebrow, title, subtitle):
    st.markdown(
        f'<div class="eyebrow">{eyebrow}</div>'
        f'<div class="form-title">{title}</div>'
        f'<div class="form-sub">{subtitle}</div>',
        unsafe_allow_html=True,
    )


# ==================================================
# LOGIN
# ==================================================

def login_form():
    heading(
        "WELCOME BACK",
        "Sign in to TRAFFIX",
        "Enter your username or email and password.",
    )

    with st.form("login_form", border=False):
        identifier = st.text_input(
            "Username or email",
            placeholder="Enter username or email",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
        )
        submitted = st.form_submit_button(
            "Sign in",
            use_container_width=True,
        )

    if not submitted:
        return

    if not identifier.strip() or not password:
        st.warning("Please enter your username/email and password.")
        return

    try:
        success, user_id, _full_name, message = login_user(
            identifier.strip(),
            password,
        )

        if success:
            # Password and email are correct. If this user turned on Google
            # Authenticator in Settings, ask for the code before signing in.
            # (If the lookup fails we fall into the except below and the user
            # is NOT signed in: it fails closed, never open.)
            if get_totp_secret(user_id):
                st.session_state["pending_totp_user_id"] = user_id
                st.session_state["auth_mode"] = "totp_verify"
                st.rerun()
                return

            complete_login(user_id)
            return

        if user_id:
            # login_user returns a user_id only when the password was correct
            # but the email has not yet been verified.
            profile = get_user_profile(user_id)
            if not profile:
                st.error("Unable to load your account details.")
                return

            username, email, saved_name = profile
            sent, info = start_email_verification(
                user_id,
                email,
                saved_name or username,
            )

            # start_email_verification already switched to the verification
            # screen. Rerun so the user sees it (with a warning if the email
            # failed) instead of a half-updated login page.
            st.rerun()
            return

        st.error(message or "Invalid username/email or password.")

    except Exception as exc:
        # Record the real cause in the server log (type and MySQL error number
        # only: never passwords, codes or secrets) so it can be diagnosed in
        # Streamlit Cloud > Manage app > logs.
        name = type(exc).__name__
        logging.getLogger("traffix.auth").error(
            "Login error: %s (mysql errno=%s)", name, getattr(exc, "errno", None)
        )
        if isinstance(exc, MySQLError) or name in ("StreamlitSecretNotFoundError", "KeyError"):
            st.error("Cannot connect to the account database. Please try again later.")
        else:
            st.error("Login failed. Please try again.")


# ==================================================
# REGISTRATION
# ==================================================

def register_form():
    heading(
        "GET STARTED",
        "Create your account",
        "Register to access the TRAFFIX traffic dashboard.",
    )

    with st.form("register_form", border=False):
        full_name = st.text_input(
            "Full Name",
            placeholder="Enter your full name",
        )
        username = st.text_input(
            "Username",
            placeholder="Choose a username",
        )
        email = st.text_input(
            "Email address",
            placeholder="you@example.com",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="Minimum 8 characters",
        )
        confirm_password = st.text_input(
            "Confirm password",
            type="password",
            placeholder="Re-enter your password",
        )
        submitted = st.form_submit_button(
            "Create account",
            use_container_width=True,
        )

    if not submitted:
        return

    full_name = full_name.strip()
    username = username.strip()
    email = email.strip().lower()

    if not all((full_name, username, email, password, confirm_password)):
        st.warning("Please fill in all fields.")
        return

    if not EMAIL_PATTERN.match(email):
        st.error("Enter a valid email address.")
        return

    if len(password) < 8:
        st.error("Password must contain at least 8 characters.")
        return

    if password != confirm_password:
        st.error("Passwords do not match.")
        return

    try:
        success, user_id, message = register_user(
            full_name,
            username,
            email,
            password,
        )

        if not success:
            st.error(message)
            return

        start_email_verification(user_id, email, full_name)

        # Success or failure, go to the verification screen now. If the email
        # failed, that screen shows a warning and a working Resend button.
        st.rerun()

    except Exception:
        st.error("Registration failed. Please try again.")


# ==================================================
# EMAIL OTP VERIFICATION
# ==================================================

def email_verification_form():
    email = st.session_state.get("pending_email", "")
    user_id = st.session_state.get("pending_user_id")

    heading(
        "EMAIL VERIFICATION",
        "Verify your email",
        "Enter the six-digit code sent to your email address.",
    )

    if not user_id or not email:
        st.error("Verification session not found. Please sign in again.")
        if st.button("Back to sign in", key="missing_verify_back"):
            clear_pending_auth()
            st.session_state["auth_mode"] = "login"
            st.rerun()
        return

    if st.session_state.get("pending_email_delivery_failed"):
        st.warning(
            "The verification email was not sent. "
            "Use the resend button below to try again."
        )
    else:
        st.info(f"Verification code sent to: {email}")

    with st.form("email_otp_form", border=False):
        entered_otp = st.text_input(
            "Six-digit verification code",
            max_chars=6,
            placeholder="Enter your OTP",
        )
        submitted = st.form_submit_button(
            "Verify email",
            use_container_width=True,
        )

    if submitted:
        if not entered_otp.isdigit() or len(entered_otp) != 6:
            st.warning("Enter a valid six-digit code.")
            return

        try:
            success, message = verify_email_otp(user_id, entered_otp.strip())

            if success:
                clear_pending_auth()
                st.session_state["auth_mode"] = "login"
                st.success("Email verified successfully! Please sign in.")
                st.rerun()
            else:
                st.error(message)
        except Exception:
            st.error("Email verification failed. Please try again.")

    if st.button("Resend verification code", key="resend_email_otp"):
        try:
            sent, message = start_email_verification(
                user_id,
                email,
                st.session_state.get("pending_full_name", ""),
            )

            if sent:
                st.success(message)
                st.rerun()
            else:
                st.warning(message)
        except Exception:
            st.error("Unable to resend the verification code.")

    if st.button("Back to sign in", key="back_from_verify"):
        clear_pending_auth()
        st.session_state["auth_mode"] = "login"
        st.rerun()


# ==================================================
# AUTHENTICATOR CODE (ONLY FOR USERS WHO ENABLED IT)
# ==================================================

TOTP_MAX_FAILS = 5
TOTP_LOCK_SECONDS = 60


def totp_verify_form():
    user_id = st.session_state.get("pending_totp_user_id")

    heading(
        "TWO-STEP VERIFICATION",
        "Enter your authenticator code",
        "Open Google Authenticator and enter the 6-digit code for TRAFFIX.",
    )

    if not user_id:
        st.error("Sign-in session not found. Please sign in again.")
        if st.button("Back to sign in", key="missing_totp_back"):
            clear_pending_auth()
            st.session_state["auth_mode"] = "login"
            st.rerun()
        return

    locked = max(0, int(st.session_state.get("login_totp_lock_until", 0) - time.time()))
    if locked:
        st.warning(f"Too many wrong codes. Try again in {locked} seconds.")

    with st.form("login_totp_form", border=False):
        code = st.text_input(
            "6-digit code",
            max_chars=6,
            placeholder="123456",
        )
        submitted = st.form_submit_button(
            "Verify and sign in",
            use_container_width=True,
        )

    if submitted and not locked:
        code = code.strip()

        if not (code.isdigit() and len(code) == 6):
            st.warning("Enter the 6-digit code from the app.")
        else:
            try:
                secret = get_totp_secret(user_id)

                if secret and not verify_totp_code(secret, code):
                    fails = st.session_state.get("login_totp_fails", 0) + 1
                    if fails >= TOTP_MAX_FAILS:
                        st.session_state["login_totp_lock_until"] = (
                            time.time() + TOTP_LOCK_SECONDS
                        )
                        fails = 0
                    st.session_state["login_totp_fails"] = fails
                    st.error("That code is not correct. Wait for a new code and try again.")
                else:
                    st.session_state.pop("login_totp_fails", None)
                    st.session_state.pop("login_totp_lock_until", None)
                    complete_login(user_id)
                    return
            except Exception:
                st.error("Could not verify the code. Please try again.")

    if st.button("Back to sign in", key="back_from_totp"):
        clear_pending_auth()
        st.session_state["auth_mode"] = "login"
        st.rerun()


# ==================================================
# FORGOT PASSWORD
# ==================================================

def forgot_password_form():
    heading(
        "ACCOUNT RECOVERY",
        "Forgot password?",
        "Enter your registered email address to request a reset link.",
    )

    with st.form("forgot_password_form", border=False):
        email = st.text_input(
            "Registered email address",
            placeholder="you@example.com",
        )
        submitted = st.form_submit_button(
            "Send reset link",
            use_container_width=True,
        )

    if submitted:
        email = email.strip().lower()

        if not EMAIL_PATTERN.match(email):
            st.warning("Enter a valid email address.")
            return

        # Keep the same user-facing response whether the email exists,
        # token creation fails, or the email provider is unavailable.
        try:
            token = create_password_reset_token(email)
            if token:
                sent, detail = send_password_reset_email(email, token)
                if not sent:
                    logging.getLogger("traffix.email").error(
                        "Password reset email failed: %s", detail
                    )
        except Exception as exc:
            logging.getLogger("traffix.email").error(
                "Password reset error: %s", type(exc).__name__
            )

        st.success(
            "If an account exists for that email, "
            "a password reset link will be sent."
        )

    if st.button("Back to sign in", key="back_from_forgot"):
        st.session_state["auth_mode"] = "login"
        st.rerun()


# ==================================================
# RESET PASSWORD
# ==================================================

def reset_password_form(token):
    heading(
        "ACCOUNT RECOVERY",
        "Create a new password",
        "Choose a new password for your TRAFFIX account.",
    )

    with st.form("reset_password_form", border=False):
        new_password = st.text_input(
            "New password",
            type="password",
            placeholder="Minimum 8 characters",
        )
        confirm_password = st.text_input(
            "Confirm new password",
            type="password",
            placeholder="Re-enter your new password",
        )
        submitted = st.form_submit_button(
            "Reset password",
            use_container_width=True,
        )

    if not submitted:
        return

    if not new_password or not confirm_password:
        st.warning("Please fill in both password fields.")
        return

    if len(new_password) < 8:
        st.error("Password must contain at least 8 characters.")
        return

    if new_password != confirm_password:
        st.error("Passwords do not match.")
        return

    try:
        success, message = reset_password(token, new_password)

        if success:
            st.query_params.clear()
            st.session_state["auth_mode"] = "login"
            st.success(
                "Password reset successfully. "
                "Please sign in with your new password."
            )
            st.rerun()
        else:
            st.error(message)
    except Exception:
        st.error("Unable to reset your password. Please try again.")


# ==================================================
# MAIN AUTHENTICATION PAGE
# ==================================================

def show_login():
    st.session_state.setdefault("auth_mode", "login")

    st.markdown(LOGIN_CSS, unsafe_allow_html=True)

    reset_token = st.query_params.get("reset")

    with st.container(key="auth_shell"):
        left, right = st.columns([1.04, 0.96], gap="small")

        with left:
            st.markdown(hero_html(), unsafe_allow_html=True)

        with right:
            if reset_token:
                reset_password_form(reset_token)
                return

            mode = st.session_state.get("auth_mode", "login")

            if mode == "login":
                login_form()

                st.button(
                    "Forgot password?",
                    key="forgot_password_button",
                    on_click=lambda: st.session_state.update(auth_mode="forgot"),
                )
                st.button(
                    "New to TRAFFIX? Create an account",
                    key="switch_to_register",
                    on_click=lambda: st.session_state.update(auth_mode="register"),
                )

            elif mode == "register":
                register_form()
                st.button(
                    "Already have an account? Sign in",
                    key="switch_to_login",
                    on_click=lambda: st.session_state.update(auth_mode="login"),
                )

            elif mode == "verify_email":
                email_verification_form()

            elif mode == "totp_verify":
                totp_verify_form()

            elif mode == "forgot":
                forgot_password_form()

            else:
                st.session_state["auth_mode"] = "login"
                st.rerun()
