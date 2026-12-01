import re
from datetime import date

import streamlit as st

from db import (
    create_user,
    check_login,
    email_exists
)


# ==================================================
# VALIDATION
# ==================================================

GENDER_OPTIONS = ["Female", "Male", "Other"]

EMAIL_PATTERN = re.compile(
    r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$"
)


def validate_signup(name, email, password, confirm, dob):

    if len(name.strip()) < 2:
        return "Please enter your full name."

    if not EMAIL_PATTERN.match(email):
        return "Please enter a valid email address."

    if len(password) < 6:
        return "Password must be at least 6 characters long."

    if password != confirm:
        return "Passwords do not match."

    if dob >= date.today():
        return "Please select a valid date of birth."

    if email_exists(email):
        return "This email is already registered. Please login."

    return ""


# ==================================================
# SESSION
# ==================================================

def init_login():

    st.session_state.setdefault("page", "shop")
    st.session_state.setdefault("auth_mode", "login")
    st.session_state.setdefault("auth_message", "")
    st.session_state.setdefault("user", None)


def get_logged_in_user():

    return st.session_state.get("user")


def logout_user():

    st.session_state.user = None
    st.session_state.page = "shop"


def open_login_page():

    st.session_state.page = "login"
    st.session_state.auth_mode = "login"


def go_to_signup():

    st.session_state.auth_mode = "signup"
    st.session_state.auth_message = ""


def go_to_login():

    st.session_state.auth_mode = "login"
    st.session_state.auth_message = ""


def back_to_shop():

    st.session_state.page = "shop"
    st.session_state.auth_message = ""


# ==================================================
# CSS
# ==================================================

def apply_style():

    st.markdown(
        """
        <style>

        #MainMenu, footer, header {
            visibility: hidden;
        }

        .stApp {
            background: linear-gradient(
                180deg,
                #f3d0d9 0%,
                #ecaebb 50%,
                #e37c91 100%
            ) !important;
        }

        .block-container {
            max-width: 520px !important;
            padding-top: 2.5rem !important;
        }

        .login-brand {
            text-align: center;
            font-size: 34px;
            font-weight: 900;
            letter-spacing: 3px;
            color: black;
        }

        .login-title {
            text-align: center;
            font-size: 26px;
            font-weight: 900;
            color: black;
            margin: 4px 0 2px 0;
        }

        .login-sub {
            text-align: center;
            font-size: 14px;
            font-weight: 700;
            color: black;
            margin-bottom: 14px;
        }

        .login-or {
            text-align: center;
            font-size: 15px;
            font-weight: 800;
            color: black;
            margin: 18px 0 8px 0;
        }

        [data-testid="stForm"] {
            background: white;
            border: none;
            border-radius: 22px;
            padding: 26px 26px 18px 26px;
            box-shadow: 0 10px 30px rgba(120, 30, 70, 0.25);
        }

        [data-testid="stWidgetLabel"] p {
            color: black !important;
            font-weight: 800 !important;
            font-size: 15px !important;
        }

        [data-testid="stForm"] input,
        [data-testid="stForm"] [data-baseweb="select"] > div {
            background: #fdf2f6 !important;
            color: black !important;
            border-radius: 10px !important;
        }

        [data-testid="stFormSubmitButton"] button {
            background: #8f3456 !important;
            color: white !important;
            font-weight: 800 !important;
            font-size: 16px !important;
            border: none !important;
            border-radius: 12px !important;
            padding: 10px 0 !important;
        }

        [data-testid="stFormSubmitButton"] button p {
            color: white !important;
        }

        [data-testid="stFormSubmitButton"] button:hover {
            background: #742642 !important;
        }

        .stButton > button {
            background: white !important;
            border: 2px solid black !important;
            border-radius: 12px !important;
            font-weight: 800 !important;
            padding: 8px 0 !important;
        }

        .stButton > button p {
            color: black !important;
            font-weight: 800 !important;
        }

        .stButton > button:hover {
            background: black !important;
        }

        .stButton > button:hover p {
            color: white !important;
        }

        </style>
        """,
        unsafe_allow_html=True
    )


# ==================================================
# LOGIN PAGE
# ==================================================

def login_view():

    st.markdown(
        '<div class="login-title">Welcome Back</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="login-sub">Login to continue shopping</div>',
        unsafe_allow_html=True
    )

    if st.session_state.auth_message:
        st.success(st.session_state.auth_message)

    with st.form("login_form"):

        email = st.text_input(
            "Email",
            placeholder="you@example.com"
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password"
        )

        submitted = st.form_submit_button(
            "Login",
            use_container_width=True
        )

    if submitted:

        email = email.strip().lower()

        if not email or not password:

            st.error("Please enter your email and password.")

        else:

            user = check_login(email, password)

            if user is None:

                st.error("Wrong email or password.")

            else:

                st.session_state.user = user
                st.session_state.page = "shop"
                st.session_state.auth_message = ""

                st.rerun()

    st.markdown(
        '<div class="login-or">New to StyleHub?</div>',
        unsafe_allow_html=True
    )

    st.button(
        "Create Account",
        on_click=go_to_signup,
        use_container_width=True,
        key="goto_signup"
    )


# ==================================================
# SIGNUP PAGE
# ==================================================

def signup_view():

    st.markdown(
        '<div class="login-title">Create Account</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="login-sub">Join StyleHub in a minute</div>',
        unsafe_allow_html=True
    )

    with st.form("signup_form"):

        name = st.text_input(
            "Name",
            placeholder="Your full name"
        )

        email = st.text_input(
            "Email",
            placeholder="you@example.com"
        )

        password = st.text_input(
            "Password",
            type="password",
            placeholder="At least 6 characters"
        )

        confirm = st.text_input(
            "Confirm Password",
            type="password",
            placeholder="Type the password again"
        )

        dob = st.date_input(
            "Date of Birth",
            value=date(2000, 1, 1),
            min_value=date(1940, 1, 1),
            max_value=date.today()
        )

        gender = st.selectbox(
            "Gender",
            GENDER_OPTIONS
        )

        submitted = st.form_submit_button(
            "Create Account",
            use_container_width=True
        )

    if submitted:

        email = email.strip().lower()

        error = validate_signup(
            name,
            email,
            password,
            confirm,
            dob
        )

        if error:

            st.error(error)

        else:

            create_user(
                name.strip(),
                email,
                password,
                dob,
                gender
            )

            st.session_state.auth_mode = "login"

            st.session_state.auth_message = (
                "Account created successfully! Please login."
            )

            st.rerun()

    st.markdown(
        '<div class="login-or">Already have an account?</div>',
        unsafe_allow_html=True
    )

    st.button(
        "Login",
        on_click=go_to_login,
        use_container_width=True,
        key="goto_login"
    )


# ==================================================
# MAIN LOGIN PAGE
# ==================================================

def show_login_page():

    apply_style()

    st.markdown(
        '<div class="login-brand">STYLEHUB</div>',
        unsafe_allow_html=True
    )

    st.write("")

    if st.session_state.auth_mode == "signup":

        signup_view()

    else:

        login_view()

    st.write("")

    st.button(
        "← Back to Shop",
        on_click=back_to_shop,
        use_container_width=True,
        key="back_to_shop"
    )