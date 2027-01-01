import base64
import html
import io
import time
from datetime import datetime
from pathlib import Path

import streamlit as st
from PIL import Image, ImageOps

BASE_DIR = Path(__file__).parent
logo = Image.open(BASE_DIR / "assets" / "logo.jpg")

# PAGE CONFIG: first Streamlit command
st.set_page_config(
    page_title="TRAFFIX | Smart Traffic System",
    page_icon=logo,
    layout="wide"
)

import pandas as pd
import joblib
import plotly.express as px
import plotly.graph_objects as go
from login import show_login
from security_settings import render_authenticator_card
from permissions import can_access, is_admin
import location_store as store
import report_builder as rb
import settings_store as sset

store.init_db()


# ---------------- AUTHENTICATION (unchanged logic) ----------------
if "logged_in" not in st.session_state:
    st.session_state["logged_in"] = False

if not st.session_state["logged_in"]:
    show_login()
    st.stop()


# ---------------- CONSTANTS ----------------
DENSITY_LABELS = ["Low", "Medium", "High", "Heavy"]
DENSITY_BINS = [0, 1500, 3000, 5000, float("inf")]   # [0,1500) Low ... [5000,inf) Heavy
DENSITY_COLORS = {
    "Low": "#22c55e",
    "Medium": "#eab308",
    "High": "#f97316",
    "Heavy": "#ef4444",
}

NAV_ITEMS = [
    ("Dashboard", ":material/dashboard:"),
    ("Traffic Density Predictor", ":material/speed:"),
    ("Vehicle Detection", ":material/videocam:"),
    ("Peak Hour Analysis", ":material/schedule:"),
    ("Future Prediction", ":material/trending_up:"),
    ("Location Monitoring", ":material/location_on:"),
    ("Traffic Reports", ":material/description:"),
    ("Settings", ":material/settings:"),
]

MONITORING_LOCATIONS = [
    "Erode Bus Stand",
    "Perundurai Road",
    "Brough Road",
    "Gobichettipalayam Road",
]


# ---------------- THEME CSS ----------------
APP_CSS = """
<style>
@import url("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap");

.stApp { background: #0a1224; color: #e2e8f0; font-family: "Inter", sans-serif; }
[data-testid="stMarkdownContainer"] { font-family: "Inter", sans-serif; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { max-width: 1400px; padding: 1.6rem 2.2rem 3rem 2.2rem; }
h1, h2, h3 { color: #ffffff; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] { background: #0d1730; border-right: 1px solid #1b2a4a; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.3rem; }
[data-testid="stSidebar"] button {
    border: none;
    background: transparent;
    color: #b6c4e2;
    border-radius: 10px;
    padding: 0.55rem 0.85rem;
    box-shadow: none;
}
[data-testid="stSidebar"] button > div { justify-content: flex-start; width: 100%; }
[data-testid="stSidebar"] button p { color: inherit; font-size: 14px; font-weight: 500; }
[data-testid="stSidebar"] button:hover { background: #15234a; color: #ffffff; }
[data-testid="stSidebar"] button[kind="primary"],
[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] { background: #1d4ed8; color: #ffffff; }
[data-testid="stSidebar"] button[kind="primary"]:hover,
[data-testid="stSidebar"] button[data-testid="stBaseButton-primary"]:hover { background: #2563eb; }
.st-key-nav_logout button { color: #fca5a5; border: 1px solid #3b2230; }
.st-key-nav_logout button:hover { background: #2a1520; color: #fecaca; }

.brand-box { display: flex; align-items: center; gap: 12px; padding: 0.3rem 0.2rem 0.8rem 0.2rem; }
.brand-box img { height: 42px; width: 54px; object-fit: contain; background: #ffffff; border-radius: 12px; padding: 4px; }
.brand-title { font-size: 18px; font-weight: 700; letter-spacing: 0.04em; color: #ffffff; }
.brand-sub { font-size: 11px; color: #8aa0c8; }
.nav-label { padding: 0.6rem 0 0.9rem 0.3rem; font-size: 11px; line-height: 1.4; letter-spacing: 0.12em; text-transform: uppercase; color: #6b7fa6; }
.user-wrap { padding-bottom: 0.9rem; }
.user-chip { display: flex; align-items: center; gap: 10px; padding: 0.6rem 0.8rem; border-radius: 10px; background: #111c33; border: 1px solid #1f2f4d; font-size: 13px; color: #b6c4e2; }
.user-chip b { color: #ffffff; }
.avatar { border-radius: 50%; object-fit: cover; flex-shrink: 0; border: 2px solid #1d4ed8; }
.avatar-initials { display: flex; align-items: center; justify-content: center; border-radius: 50%; flex-shrink: 0; background: #1d4ed8; color: #ffffff; font-weight: 600; }

/* ---------- page header ---------- */
.page-header { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.2rem; }
.page-title { font-size: 30px; font-weight: 700; letter-spacing: -0.02em; color: #ffffff; }
.page-sub { margin-top: 4px; font-size: 14px; color: #8aa0c8; }
.clock { background: #111c33; border: 1px solid #1f2f4d; border-radius: 14px; padding: 0.7rem 1rem; text-align: right; }
.clock .d { font-size: 13px; color: #8aa0c8; }
.clock .t { font-size: 20px; font-weight: 600; color: #ffffff; }

/* ---------- KPI cards ---------- */
.kpi { background: #111c33; border: 1px solid #1f2f4d; border-radius: 16px; padding: 1.1rem 1.2rem; height: 170px; overflow: hidden; }
.kpi .l { display: flex; justify-content: space-between; align-items: center; gap: 8px; font-size: 13px; color: #8aa0c8; }
.kpi .l span:first-child { white-space: nowrap; }
.kpi .v { margin: 0.55rem 0 0.35rem 0; font-size: 30px; font-weight: 700; color: #ffffff; }
.kpi .s { font-size: 12px; line-height: 1.5; color: #7f93b8; }
.badge { padding: 2px 8px; border-radius: 999px; background: #13306a; color: #7db3ff; font-size: 10px; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; white-space: nowrap; }

/* ---------- cards and sections ---------- */
[class*="st-key-card_"] { background: #111c33; border: 1px solid #1f2f4d; border-radius: 16px; padding: 1rem 1.2rem; }
.section-title { font-size: 17px; font-weight: 600; color: #ffffff; }
.section-sub { margin: 2px 0 0.6rem 0; font-size: 13px; color: #7f93b8; }
.note-card { background: #0d1730; border: 1px dashed #2c4170; border-radius: 12px; padding: 1.2rem; font-size: 14px; line-height: 1.6; color: #9db0d3; }
.note-card b { color: #e2e8f0; }
.soon { background: #111c33; border: 1px solid #1f2f4d; border-radius: 16px; padding: 2rem; }
.soon-title { margin: 0.8rem 0 0.4rem 0; font-size: 20px; font-weight: 600; color: #ffffff; }
.soon-text { font-size: 14px; color: #8aa0c8; }
.soon ul { margin: 1rem 0 0 0; padding-left: 1.2rem; color: #9db0d3; font-size: 14px; line-height: 1.8; }

@media (max-width: 768px) {
    .block-container { padding: 1rem; }
    .page-title { font-size: 24px; }
}
</style>
"""
st.markdown(APP_CSS, unsafe_allow_html=True)


# ---------------- DATA AND MODEL LOADING ----------------
@st.cache_data
def load_traffic_data():
    df = pd.read_csv(BASE_DIR / "dataset" / "Metro_Interstate_Traffic_Volume.csv")
    df["date_time"] = pd.to_datetime(df["date_time"], format="%d-%m-%Y %H:%M")
    # Some copies of this dataset repeat a timestamp once per weather row.
    # Keep one row per hour so totals and averages are not double counted.
    df = (
        df.drop_duplicates(subset="date_time", keep="first")
        .sort_values("date_time")
        .reset_index(drop=True)
    )
    df["hour"] = df["date_time"].dt.hour
    df["density"] = pd.cut(
        df["traffic_volume"],
        bins=DENSITY_BINS,
        labels=DENSITY_LABELS,
        right=False,
    )
    return df


@st.cache_resource
def load_model():
    return joblib.load(BASE_DIR / "models" / "traffic_model_compressed.pkl")

@st.cache_data
def logo_b64():
    return base64.b64encode((BASE_DIR / "assets" / "logo.jpg").read_bytes()).decode()


traffic_data = load_traffic_data()


# ---------------- HELPERS ----------------
def fmt_hour(h):
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'}"


def congestion_level(ratio):
    # Thresholds are my own choice, adjust them if you prefer.
    if ratio < 0.8:
        return "Light", "#22c55e"
    if ratio < 1.15:
        return "Normal", "#38bdf8"
    if ratio < 1.35:
        return "Busy", "#f97316"
    return "Congested", "#ef4444"


def kpi_card(label, value, sub, badge, value_color="#ffffff"):
    return (
        f'<div class="kpi"><div class="l"><span>{label}</span><span class="badge">{badge}</span></div>'
        f'<div class="v" style="color:{value_color}">{value}</div>'
        f'<div class="s">{sub}</div></div>'
    )


def section(title, sub=""):
    sub_html = f'<div class="section-sub">{sub}</div>' if sub else ""
    return f'<div class="section-title">{title}</div>{sub_html}'


def note(title, text):
    return f'<div class="note-card"><b>{title}</b><br>{text}</div>'


def unavailable(title, reason):
    return note(title, reason)


def page_header(title, subtitle):
    st.markdown(
        f'<div class="page-header"><div><div class="page-title">{title}</div>'
        f'<div class="page-sub">{subtitle}</div></div></div>',
        unsafe_allow_html=True,
    )


def style_fig(fig, height=340):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#cbd5e1", family="Inter, sans-serif"),
        margin=dict(l=8, r=8, t=10, b=8),
        height=height,
    )
    fig.update_xaxes(gridcolor="#1f2f4d", zeroline=False)
    fig.update_yaxes(gridcolor="#1f2f4d", zeroline=False)
    return fig


def show_chart(fig):
    st.plotly_chart(fig, use_container_width=True, theme=None)


def avatar_html(username, size=36):
    """A round profile picture, or a circle with the user's initial if none is saved."""
    data = sset.get_avatar(username) if username else None
    if data:
        b64 = base64.b64encode(data).decode()
        return (
            f'<img class="avatar" src="data:image/jpeg;base64,{b64}" '
            f'width="{size}" height="{size}" alt="Profile picture">'
        )
    initial = html.escape((username or "?")[:1].upper())
    return (
        f'<div class="avatar-initials" style="width:{size}px;height:{size}px;'
        f'font-size:{size // 2}px">{initial}</div>'
    )


def coming_soon(title, summary, planned):
    page_header(title, summary)
    items = "".join(f"<li>{p}</li>" for p in planned)
    st.markdown(
        '<div class="soon"><span class="badge">Coming soon</span>'
        f'<div class="soon-title">{title} is not available yet</div>'
        '<div class="soon-text">This page is a placeholder. No data or functionality is shown '
        "until it is built in a later phase.</div>"
        f"<ul>{items}</ul></div>",
        unsafe_allow_html=True,
    )


# ---------------- SIDEBAR ----------------
st.session_state.setdefault("current_page", "Dashboard")


def logout_user():
    """Clear the authenticated session and any unfinished authenticator flow."""
    st.session_state["logged_in"] = False

    for key in (
        "username",
        "role",
        "current_page",
        "totp_setup_pending",
        "totp_pending",
        "pending_user_id",
        "pending_username",
        "otp_pending",  # Remove any leftover SMS-OTP session state.
    ):
        st.session_state.pop(key, None)

    st.rerun()


def go_to(page_name):
    st.session_state["current_page"] = page_name


st.sidebar.markdown(
    f'<div class="brand-box"><img src="data:image/jpeg;base64,{logo_b64()}" alt="TRAFFIX">'
    '<div><div class="brand-title">TRAFFIX</div>'
    '<div class="brand-sub">Traffic Intelligence System</div></div></div>'
    '<div class="nav-label">Navigation</div>',
    unsafe_allow_html=True,
)

for i, (label, icon) in enumerate(NAV_ITEMS):
    if not can_access(label):
        continue
    st.sidebar.button(
        label,
        key=f"nav_{i}",
        icon=icon,
        use_container_width=True,
        type="primary" if st.session_state["current_page"] == label else "secondary",
        on_click=go_to,
        args=(label,),
    )

st.sidebar.divider()
_uname = str(st.session_state.get("username", ""))
st.sidebar.markdown(
    '<div class="user-wrap"><div class="user-chip">'
    f"{avatar_html(_uname, 38)}"
    f"<div>Signed in as<br><b>{html.escape(_uname)}</b>"
    f"<br><small>{'Administrator' if is_admin() else 'User'}</small></div></div></div>",
    unsafe_allow_html=True,
)

if st.sidebar.button(
    "Logout", key="nav_logout", icon=":material/logout:", use_container_width=True
):
    logout_user()


# ---------------- PAGE: DASHBOARD ----------------
def render_dashboard():
    df = traffic_data
    now = datetime.now()
    username = html.escape(str(st.session_state.get("username", "")))

    st.markdown(
        '<div class="page-header"><div>'
        '<div class="page-title">Traffic Intelligence Dashboard</div>'
        f'<div class="page-sub">Welcome back, <b>{username}</b>. '
        "Figures come from the historical Metro Interstate dataset, not live sensors.</div></div>"
        f'<div class="clock"><div class="d">{now:%A, %d %B %Y}</div>'
        f'<div class="t">{now:%I:%M %p}</div></div></div>',
        unsafe_allow_html=True,
    )

    # ----- KPI values (all computed from the dataset) -----
    total_vehicles = int(df["traffic_volume"].sum())
    first_dt, last_dt = df["date_time"].iloc[0], df["date_time"].iloc[-1]

    latest = df.iloc[-1]
    latest_volume = int(latest["traffic_volume"])
    latest_density = str(latest["density"])

    hourly_avg = df.groupby("hour")["traffic_volume"].mean()
    peak_hour = int(hourly_avg.idxmax())
    ratio = latest_volume / hourly_avg[int(latest["hour"])]
    level_label, level_color = congestion_level(ratio)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            kpi_card(
                "Total Vehicles",
                f"{total_vehicles / 1e6:.1f}M",
                f"Sum of hourly counts across {len(df):,} records "
                f"({first_dt:%b %Y} to {last_dt:%b %Y})",
                "Historical",
            ),
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            kpi_card(
                "Current Traffic Density",
                latest_density,
                f"{latest_volume:,} vehicles/hour, recorded "
                f"{latest['date_time']:%d %b %Y, %I:%M %p}. Not live data.",
                "Latest",
                DENSITY_COLORS[latest_density],
            ),
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            kpi_card(
                "Congestion Level",
                level_label,
                f"Latest record is {ratio * 100:.0f}% of the typical volume for {fmt_hour(int(latest['hour']))}",
                "vs. typical",
                level_color,
            ),
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            kpi_card(
                "Peak Traffic Period",
                f"{fmt_hour(peak_hour)} – {fmt_hour((peak_hour + 1) % 24)}",
                f"Highest hourly average: {hourly_avg.max():,.0f} vehicles/hour",
                "Historical avg",
            ),
            unsafe_allow_html=True,
        )

    # ----- Traffic volume trend -----
    st.write("")
    granularity = {"Daily": "D", "Weekly": "W", "Monthly": "MS"}
    with st.container(key="card_trend"):
        st.markdown(
            section(
                "Traffic Volume Trend",
                "Average vehicles per hour. Gaps in the chart mean the dataset has no records for that period.",
            ),
            unsafe_allow_html=True,
        )
        choice = st.radio(
            "Aggregation",
            list(granularity.keys()),
            index=list(granularity.keys()).index(user_prefs()["trend_granularity"]),
            horizontal=True,
            label_visibility="collapsed",
            key="trend_granularity",
        )
        trend = (
            df.set_index("date_time")["traffic_volume"]
            .resample(granularity[choice])
            .mean()
            .reset_index()
        )

        # Split the series into continuous runs and fill each run separately,
        # so periods with no records stay empty instead of being joined by a slope.
        trend["run"] = trend["traffic_volume"].isna().cumsum()
        valid = trend.dropna(subset=["traffic_volume"])

        fig = go.Figure()
        for _, run in valid.groupby("run"):
            fig.add_trace(
                go.Scatter(
                    x=run["date_time"],
                    y=run["traffic_volume"],
                    mode="lines",
                    line=dict(color="#38bdf8", width=2),
                    fill="tozeroy",
                    fillcolor="rgba(56,189,248,0.18)",
                    showlegend=False,
                    hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} vehicles/hour<extra></extra>",
                )
            )
        fig.update_yaxes(title_text="Avg vehicles per hour", rangemode="tozero")
        show_chart(style_fig(fig, 360))

    # ----- Hourly pattern + density distribution -----
    st.write("")
    c1, c2 = st.columns([1.5, 1])
    with c1:
        with st.container(key="card_hourly"):
            st.markdown(
                section("Average Traffic by Hour of Day", "Peak hour highlighted."),
                unsafe_allow_html=True,
            )
            hourly = hourly_avg.reset_index()
            fig = px.bar(
                hourly,
                x="hour",
                y="traffic_volume",
                labels={"hour": "Hour of day", "traffic_volume": "Avg vehicles"},
            )
            fig.update_traces(
                marker_color=["#38bdf8" if h == peak_hour else "#2563eb" for h in hourly["hour"]]
            )
            fig.update_xaxes(dtick=2)
            show_chart(style_fig(fig, 320))
    with c2:
        with st.container(key="card_density"):
            st.markdown(
                section("Traffic Density Distribution", "Share of historical hours by density class."),
                unsafe_allow_html=True,
            )
            counts = (
                df["density"]
                .value_counts()
                .reindex(DENSITY_LABELS)
                .reset_index()
            )
            counts.columns = ["Density", "Records"]
            fig = px.pie(
                counts,
                names="Density",
                values="Records",
                hole=0.6,
                color="Density",
                color_discrete_map=DENSITY_COLORS,
            )
            fig.update_traces(sort=False)
            show_chart(style_fig(fig, 320))

    # ----- Camera detection (saved from the Vehicle Detection page) -----
    st.write("")
    camera_summary = [s for s in store.location_summary() if s["readings"] > 0]
    camera_recent = store.list_detections(limit=10)
    st.markdown(
        section(
            "Camera Detection",
            "Readings saved from the Vehicle Detection page. Each reading is the number of vehicles "
            "in view at one moment. It is not hourly volume and not a count of unique vehicles.",
        ),
        unsafe_allow_html=True,
    )
    if camera_summary:
        total_readings = sum(s["readings"] for s in camera_summary)
        busiest = max(camera_summary, key=lambda s: s["avg_total"])
        peak_loc = max(camera_summary, key=lambda s: s["peak_total"])
        last_read = camera_recent[0]

        d1, d2, d3, d4 = st.columns(4)
        with d1:
            st.markdown(
                kpi_card(
                    "Camera Readings",
                    f"{total_readings:,}",
                    f"Saved across {len(camera_summary)} location(s)",
                    "Camera",
                ),
                unsafe_allow_html=True,
            )
        with d2:
            st.markdown(
                kpi_card(
                    "Highest Average",
                    f"{busiest['avg_total']:.1f}",
                    f"Vehicles per reading at {html.escape(busiest['name'])}",
                    "Camera",
                ),
                unsafe_allow_html=True,
            )
        with d3:
            st.markdown(
                kpi_card(
                    "Peak Reading",
                    f"{peak_loc['peak_total']:,}",
                    f"Most vehicles in view at once, at {html.escape(peak_loc['name'])}",
                    "Camera",
                    "#f97316",
                ),
                unsafe_allow_html=True,
            )
        with d4:
            st.markdown(
                kpi_card(
                    "Latest Reading",
                    f"{last_read['total']:,}",
                    f"{html.escape(last_read['location_name'])}, {fmt_reading_time(last_read['recorded_at'])}",
                    "Latest",
                ),
                unsafe_allow_html=True,
            )
    else:
        st.markdown(
            note(
                "No camera readings yet",
                "Open <b>Vehicle Detection</b>, choose a monitoring location and save a reading. "
                "The results then appear here.",
            ),
            unsafe_allow_html=True,
        )

    # ----- Location + vehicle category (from saved camera readings) -----
    st.write("")
    c3, c4 = st.columns(2)
    with c3:
        with st.container(key="card_location"):
            st.markdown(
                section(
                    "Camera Readings by Location",
                    "Average vehicles in view per saved reading.",
                ),
                unsafe_allow_html=True,
            )
            if camera_summary:
                loc_df = pd.DataFrame(
                    {
                        "Location": [s["name"] for s in camera_summary],
                        "Avg vehicles per reading": [round(s["avg_total"], 1) for s in camera_summary],
                        "Readings": [s["readings"] for s in camera_summary],
                    }
                ).sort_values("Avg vehicles per reading")
                fig = px.bar(
                    loc_df,
                    x="Avg vehicles per reading",
                    y="Location",
                    orientation="h",
                    hover_data=["Readings"],
                )
                fig.update_traces(marker_color="#2563eb")
                show_chart(style_fig(fig, 280))
            else:
                st.markdown(
                    unavailable(
                        "No camera readings yet",
                        "Save readings from <b>Vehicle Detection</b> and the locations are compared here.",
                    ),
                    unsafe_allow_html=True,
                )
    with c4:
        with st.container(key="card_vehicle"):
            st.markdown(
                section(
                    "Vehicle Category Distribution",
                    "Share of vehicle types across saved camera readings.",
                ),
                unsafe_allow_html=True,
            )
            type_totals = store.vehicle_type_totals()
            if type_totals:
                cats = pd.DataFrame(
                    {
                        "Vehicle type": [name.title() for name in type_totals],
                        "Detected": list(type_totals.values()),
                    }
                )
                fig = px.pie(cats, names="Vehicle type", values="Detected", hole=0.6)
                show_chart(style_fig(fig, 280))
            else:
                st.markdown(
                    unavailable(
                        "No camera readings yet",
                        "Vehicle types (car, bus, truck and so on) appear here once readings are saved.",
                    ),
                    unsafe_allow_html=True,
                )

    # ----- Recent traffic activity -----
    st.write("")
    with st.container(key="card_recent"):
        st.markdown(
            section(
                "Recent Traffic Activity",
                "The 15 most recent records in the historical dataset (not live readings).",
            ),
            unsafe_allow_html=True,
        )
        recent = df.sort_values("date_time", ascending=False).head(15)
        table = pd.DataFrame(
            {
                "Date / Time": recent["date_time"].dt.strftime("%d %b %Y, %I:%M %p"),
                "Vehicle Count": recent["traffic_volume"],
                "Traffic Density": recent["density"].astype(str),
                "Weather": recent["weather_main"],
            }
        )
        if "location" in recent.columns:
            table.insert(1, "Location", recent["location"])
        else:
            st.caption("The dataset has no location column, so no location is shown.")
        st.dataframe(table, use_container_width=True, hide_index=True)


    # ----- Recent camera readings -----
    if camera_recent:
        st.write("")
        with st.container(key="card_camera_recent"):
            st.markdown(
                section(
                    "Recent Camera Readings",
                    "The 10 most recent readings saved from Vehicle Detection.",
                ),
                unsafe_allow_html=True,
            )
            st.dataframe(
                pd.DataFrame(
                    {
                        "Date / Time": [fmt_reading_time(r["recorded_at"]) for r in camera_recent],
                        "Location": [r["location_name"] for r in camera_recent],
                        "Source": [r["source"].title() for r in camera_recent],
                        "Vehicles in View": [r["total"] for r in camera_recent],
                        "By Type": [breakdown_text(r["breakdown"]) for r in camera_recent],
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )


# ---------------- PAGE: TRAFFIC DENSITY PREDICTOR (prediction logic unchanged) ----------------
def render_predictor():
    page_header(
        "Traffic Density Predictor",
        "Predict traffic volume using the trained Random Forest model.",
    )
    model = load_model()

    with st.container(key="card_inputs"):
        col1, col2 = st.columns(2)

        with col1:
            location_options = [loc["name"] for loc in store.list_locations()] or MONITORING_LOCATIONS
            location = st.selectbox("Select Location", location_options)
            hour = st.slider("Select Hour", 0, 23, 9)
            temp = st.number_input(
                "Temperature (Kelvin)", min_value=200.0, max_value=330.0, value=298.0
            )
            rain = st.number_input("Rain (mm)", min_value=0.0, max_value=100.0, value=0.0)

        with col2:
            snow = st.number_input("Snow (mm)", min_value=0.0, max_value=100.0, value=0.0)
            clouds = st.slider("Cloud Coverage (%)", 0, 100, 40)
            weather = st.selectbox(
                "Weather", ["Clear", "Clouds", "Rain", "Snow", "Mist", "Drizzle", "Fog"]
            )
            holiday = st.selectbox("Holiday", ["No Holiday", "Holiday"])

        predict_clicked = st.button("Predict Traffic", use_container_width=True, type="primary")

    if predict_clicked:
        input_data = pd.DataFrame([{
            "temp": temp,
            "rain_1h": rain,
            "snow_1h": snow,
            "clouds_all": clouds,
            "hour": hour,
            "day": 7,
            "month": 12,
            "day_of_week": 0,
            "holiday": holiday,
            "weather_main": weather,
            "weather_description": "sky is clear"
        }])

        prediction = model.predict(input_data)
        predicted_vehicles = max(0, int(prediction[0]))

        if predicted_vehicles < 1500:
            density = "LOW"
            color = DENSITY_COLORS["Low"]
        elif predicted_vehicles < 3000:
            density = "MEDIUM"
            color = DENSITY_COLORS["Medium"]
        elif predicted_vehicles < 5000:
            density = "HIGH"
            color = DENSITY_COLORS["High"]
        else:
            density = "HEAVY"
            color = DENSITY_COLORS["Heavy"]

        st.write("")
        r1, r2 = st.columns(2)
        with r1:
            st.markdown(
                kpi_card("Predicted Vehicle Volume", f"{predicted_vehicles:,}",
                         "Model output for the selected conditions", "AI prediction"),
                unsafe_allow_html=True,
            )
        with r2:
            st.markdown(
                kpi_card("Traffic Density", density,
                         "Classified from the predicted volume", "AI prediction", color),
                unsafe_allow_html=True,
            )

        st.markdown(
            f'<div class="note-card" style="border-style:solid;border-left:5px solid {color};margin-top:1rem;">'
            f"<b style='color:{color}'>{density} traffic</b><br>"
            f"The model predicts approximately {predicted_vehicles:,} vehicles for the selected conditions.</div>",
            unsafe_allow_html=True,
        )
        st.caption(
            "Prototype prediction using historical Metro Interstate traffic data. "
            "The selected Erode location does not affect this model's prediction."
        )


# ---------------- PAGE: PEAK HOUR ANALYSIS ----------------
def render_peak_hour_analysis():
    df = traffic_data.copy()

    page_header(
        "Peak Hour Analysis",
        "Understand hourly traffic patterns and identify congestion periods."
    )

    # Calculate average traffic for each hour
    hourly = (
        df.groupby("hour")["traffic_volume"]
        .mean()
        .reset_index()
        .sort_values("hour")
    )

    # Identify the four busiest hours
    peak_hours = hourly.nlargest(4, "traffic_volume")
    peak_hour = int(peak_hours.iloc[0]["hour"])
    peak_volume = float(peak_hours.iloc[0]["traffic_volume"])

    # Separate peak and off-peak records
    peak_hour_list = peak_hours["hour"].tolist()

    df["period"] = df["hour"].apply(
        lambda h: "Peak Hours" if h in peak_hour_list else "Off-Peak Hours"
    )

    period_avg = df.groupby("period")["traffic_volume"].mean()

    peak_avg = period_avg.get("Peak Hours", 0)
    offpeak_avg = period_avg.get("Off-Peak Hours", 0)

    # Weekday and weekend analysis
    df["day_type"] = df["date_time"].dt.dayofweek.apply(
        lambda day: "Weekend" if day >= 5 else "Weekday"
    )

    day_comparison = (
        df.groupby("day_type")["traffic_volume"]
        .mean()
        .reindex(["Weekday", "Weekend"])
        .reset_index()
    )

    # KPI cards
    st.write("")
    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown(
            kpi_card(
                "Busiest Traffic Hour",
                fmt_hour(peak_hour),
                "Highest average traffic volume",
                "Peak hour",
                "#f97316",
            ),
            unsafe_allow_html=True,
        )

    with c2:
        st.markdown(
            kpi_card(
                "Peak Hour Average",
                f"{peak_volume:,.0f}",
                "Average vehicles per hour",
                "Historical data",
            ),
            unsafe_allow_html=True,
        )

    with c3:
        st.markdown(
            kpi_card(
                "Off-Peak Average",
                f"{offpeak_avg:,.0f}",
                "Average vehicles per hour",
                "Historical data",
                "#22c55e",
            ),
            unsafe_allow_html=True,
        )

    # Hourly traffic chart
    st.write("")
    with st.container(key="card_peak_hour"):
        st.markdown(
            section(
                "Hourly Traffic Volume",
                "Average number of vehicles recorded during each hour.",
            ),
            unsafe_allow_html=True,
        )

        chart_data = hourly.copy()
        chart_data["Time"] = chart_data["hour"].apply(fmt_hour)

        fig = px.bar(
            chart_data,
            x="Time",
            y="traffic_volume",
            labels={
                "Time": "Time of Day",
                "traffic_volume": "Average Vehicles",
            },
        )

        fig.update_traces(
            marker_color=[
                "#f97316" if h in peak_hour_list else "#2563eb"
                for h in chart_data["hour"]
            ]
        )

        show_chart(style_fig(fig, 380))

    # Peak vs off-peak comparison
    st.write("")
    col1, col2 = st.columns(2)

    with col1:
        with st.container(key="card_peak_comparison"):
            st.markdown(
                section(
                    "Peak vs Off-Peak Traffic",
                    "Comparison of average traffic volume.",
                ),
                unsafe_allow_html=True,
            )

            comparison = pd.DataFrame({
                "Period": ["Peak Hours", "Off-Peak Hours"],
                "Average Vehicles": [peak_avg, offpeak_avg],
            })

            fig = px.bar(
                comparison,
                x="Period",
                y="Average Vehicles",
                color="Period",
                color_discrete_map={
                    "Peak Hours": "#f97316",
                    "Off-Peak Hours": "#22c55e",
                },
            )

            show_chart(style_fig(fig, 320))

    # Weekday vs weekend comparison
    with col2:
        with st.container(key="card_weekend_comparison"):
            st.markdown(
                section(
                    "Weekday vs Weekend",
                    "Average traffic volume by day type.",
                ),
                unsafe_allow_html=True,
            )

            fig = px.bar(
                day_comparison,
                x="day_type",
                y="traffic_volume",
                color="day_type",
                color_discrete_map={
                    "Weekday": "#2563eb",
                    "Weekend": "#a78bfa",
                },
                labels={
                    "day_type": "Day Type",
                    "traffic_volume": "Average Vehicles",
                },
            )

            show_chart(style_fig(fig, 320))

    st.markdown(
        unavailable(
            "Historical data insight",
            f"The busiest hour in this dataset is <b>{fmt_hour(peak_hour)}</b>, "
            f"with an average of <b>{peak_volume:,.0f} vehicles per hour</b>. "
            "These results describe historical records, not live traffic."
        ),
        unsafe_allow_html=True,
    )

# ---------------- PAGE: FUTURE TRAFFIC PREDICTION ----------------
def render_future_prediction():

    page_header(
        "Future Traffic Prediction",
        "Estimate upcoming traffic volume using the trained Random Forest model."
    )

    model = load_model()

    st.markdown(
        section(
            "Prediction Settings",
            "Choose weather conditions to estimate traffic for upcoming hours."
        ),
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)

    with col1:
        hours_ahead = st.slider(
            "Forecast Duration (Hours)",
            min_value=1,
            max_value=24,
            value=6
        )

        temperature = st.number_input(
            "Temperature (Kelvin)",
            min_value=200.0,
            max_value=330.0,
            value=298.0
        )

        rain = st.number_input(
            "Rain (mm)",
            min_value=0.0,
            max_value=100.0,
            value=0.0
        )

    with col2:
        snow = st.number_input(
            "Snow (mm)",
            min_value=0.0,
            max_value=100.0,
            value=0.0
        )

        clouds = st.slider(
            "Cloud Coverage (%)",
            min_value=0,
            max_value=100,
            value=40
        )

        weather = st.selectbox(
            "Weather",
            ["Clear", "Clouds", "Rain", "Snow", "Mist", "Drizzle", "Fog"]
        )

        holiday = st.selectbox(
            "Holiday",
            ["No Holiday", "Holiday"]
        )

    if st.button(
        "Generate Future Prediction",
        type="primary",
        use_container_width=True
    ):

        from datetime import timedelta

        now = datetime.now()

        future_dates = [
            now + timedelta(hours=i)
            for i in range(1, hours_ahead + 1)
        ]

        future_input = pd.DataFrame([
            {
                "temp": temperature,
                "rain_1h": rain,
                "snow_1h": snow,
                "clouds_all": clouds,
                "hour": dt.hour,
                "day": dt.day,
                "month": dt.month,
                "day_of_week": dt.weekday(),
                "holiday": holiday,
                "weather_main": weather,
                "weather_description": "sky is clear"
            }
            for dt in future_dates
        ])

        predictions = model.predict(future_input)

        forecast = pd.DataFrame({
            "Date / Time": future_dates,
            "Predicted Vehicles": [
                max(0, int(value)) for value in predictions
            ]
        })

        forecast["Density"] = pd.cut(
            forecast["Predicted Vehicles"],
            bins=DENSITY_BINS,
            labels=DENSITY_LABELS,
            right=False
        )

        st.session_state["future_forecast"] = forecast

    # Display forecast results
    if "future_forecast" in st.session_state:

        forecast = st.session_state["future_forecast"]

        st.write("")

        average_volume = forecast["Predicted Vehicles"].mean()
        maximum_volume = forecast["Predicted Vehicles"].max()

        density_counts = forecast["Density"].value_counts()
        highest_density = (
            density_counts.idxmax()
            if not density_counts.empty else "Unknown"
        )

        c1, c2, c3 = st.columns(3)

        with c1:
            st.markdown(
                kpi_card(
                    "Average Predicted Traffic",
                    f"{average_volume:,.0f}",
                    "Vehicles per hour",
                    "Forecast"
                ),
                unsafe_allow_html=True
            )

        with c2:
            st.markdown(
                kpi_card(
                    "Maximum Predicted Traffic",
                    f"{maximum_volume:,}",
                    "Highest forecast volume",
                    "Forecast",
                    "#f97316"
                ),
                unsafe_allow_html=True
            )

        with c3:
            st.markdown(
                kpi_card(
                    "Most Frequent Density",
                    str(highest_density),
                    "Most common predicted density",
                    "Forecast",
                    DENSITY_COLORS.get(str(highest_density), "#ffffff")
                ),
                unsafe_allow_html=True
            )

        st.write("")

        with st.container(key="card_future_forecast"):
            st.markdown(
                section(
                    "Future Traffic Trend",
                    "Estimated vehicle volume for upcoming hours."
                ),
                unsafe_allow_html=True
            )

            fig = px.line(
                forecast,
                x="Date / Time",
                y="Predicted Vehicles",
                markers=True,
                labels={
                    "Date / Time": "Forecast Time",
                    "Predicted Vehicles": "Predicted Vehicles"
                }
            )

            fig.update_traces(
                line=dict(color="#38bdf8", width=3)
            )

            show_chart(style_fig(fig, 380))

        st.markdown(
            section("Forecast Details"),
            unsafe_allow_html=True
        )

        display_forecast = forecast.copy()
        display_forecast["Date / Time"] = (
            display_forecast["Date / Time"].dt.strftime("%d %b %Y, %I:%M %p")
        )

        st.dataframe(
            display_forecast,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            "These are experimental model-based estimates using the selected "
            "weather conditions. They are not live traffic measurements."
        )


# ---------------- PAGE: VEHICLE DETECTION (live camera) ----------------
@st.cache_resource(show_spinner="Loading the detection model (the first run downloads a small file)...")
def load_vehicle_detector():
    # Imported here so the rest of the app still works if ultralytics is not installed
    from detection.vehicle_detection import load_detector
    return load_detector()


@st.cache_data(show_spinner=False, max_entries=8)
def run_image_detection(image_bytes, conf, _detector):
    from detection.vehicle_detection import detect_image
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
    annotated, counts = detect_image(_detector, image, conf)
    return annotated, dict(counts)


def show_image_results(res):
    counts = res["counts"]
    total = sum(counts.values())
    top_name, top_count = max(counts.items(), key=lambda kv: kv[1]) if counts else ("None", 0)

    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(
            kpi_card("Vehicles Detected", f"{total:,}", "Counted in this image only", "This image"),
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            kpi_card(
                "Most Common Type",
                html.escape(top_name.title()),
                f"{top_count:,} detected" if counts else "No vehicles found",
                "This image",
            ),
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            kpi_card("Confidence Threshold", f"{res['conf']:.0%}",
                     "Detections below this are ignored", "Setting"),
            unsafe_allow_html=True,
        )

    st.write("")
    left, right = st.columns(2)
    with left:
        st.image(res["original"], caption="Original image", use_container_width=True)
    with right:
        st.image(res["annotated"], caption="Detected vehicles", use_container_width=True)

    st.write("")
    if counts:
        with st.container(key="card_detect_counts"):
            st.markdown(
                section("Vehicles by Type", "Number of vehicles of each type found in this image."),
                unsafe_allow_html=True,
            )
            counts_df = pd.DataFrame(
                {"Vehicle type": [n.title() for n in counts], "Detected": list(counts.values())}
            ).sort_values("Detected", ascending=False)
            fig = px.bar(counts_df, x="Vehicle type", y="Detected")
            fig.update_traces(marker_color="#2563eb")
            show_chart(style_fig(fig, 300))
    else:
        st.markdown(
            note(
                "No vehicles detected",
                "Try lowering the confidence threshold, or point the camera closer to the road.",
            ),
            unsafe_allow_html=True,
        )


def fmt_reading_time(iso_text):
    return datetime.fromisoformat(iso_text).strftime("%d %b %Y, %I:%M %p")


def breakdown_text(breakdown):
    return ", ".join(f"{name.title()}: {count}" for name, count in breakdown.items()) or "No vehicles"


def render_vehicle_detection():
    page_header(
        "Vehicle Detection",
        "Detect vehicles from your camera or an image and save readings to a monitoring location.",
    )

    try:
        detector = load_vehicle_detector()
    except ImportError:
        st.markdown(
            note(
                "The detection library is not installed",
                "Install it with <code>py -m pip install ultralytics</code>, then restart Streamlit.",
            ),
            unsafe_allow_html=True,
        )
        return
    except Exception as exc:
        st.markdown(
            note(
                "The detection model could not be loaded",
                f"{html.escape(str(exc))}<br>If you have your own <code>models/vehicle_model.pt</code>, "
                "check that it is a valid Ultralytics YOLO detection model. Renaming that file makes "
                "this page use the standard model instead.",
            ),
            unsafe_allow_html=True,
        )
        return

    try:
        from streamlit_webrtc import webrtc_streamer
        from detection.live import LiveVehicleProcessor
    except ImportError:
        st.markdown(
            note(
                "The live camera library is not installed",
                "Install it with <code>py -m pip install streamlit-webrtc av</code>, "
                "then restart Streamlit.",
            ),
            unsafe_allow_html=True,
        )
        return

    locations = store.list_locations()
    by_id = {loc["id"]: loc for loc in locations}

    with st.container(key="card_detect_settings"):
        st.markdown(
            section(
                "Detection Settings",
                f"Model in use: <b>{html.escape(detector.label)}</b>. Saved readings appear on "
                "Location Monitoring and the Dashboard.",
            ),
            unsafe_allow_html=True,
        )

        if by_id:
            # A deleted location can leave a stale selection behind, so reset it first.
            if st.session_state.get("vd_location") not in by_id:
                st.session_state.pop("vd_location", None)
            location_ids = list(by_id.keys())
            default_loc = user_prefs()["default_location_id"]
            location_id = st.selectbox(
                "Monitoring location",
                location_ids,
                index=location_ids.index(default_loc) if default_loc in location_ids else 0,
                format_func=lambda i: by_id[i]["name"],
                key="vd_location",
                help="Readings you save are stored under this location.",
            )
            location_name = by_id[location_id]["name"]
        else:
            location_id = None
            location_name = None
            st.markdown(
                note(
                    "No monitoring locations",
                    "Detection works, but readings cannot be saved until you add a location on the "
                    "Location Monitoring page.",
                ),
                unsafe_allow_html=True,
            )

        conf = st.slider(
            "Confidence threshold",
            0.10, 0.90, user_prefs()["detect_conf"], 0.05,
            key="vd_conf",
            help="Higher values keep only detections the model is more sure about.",
        )
        live_tab, snap_tab, upload_tab = st.tabs(["Live Camera", "Snapshot", "Upload Image"])

        # ----- upload image (also before the live loop, which blocks the script) -----
        with upload_tab:
            uploaded = st.file_uploader(
                "Choose a traffic image", type=["jpg", "jpeg", "png"], key="vd_upload"
            )
            if uploaded is not None:
                upload_bytes = uploaded.getvalue()
                try:
                    with st.spinner("Detecting vehicles..."):
                        annotated, counts = run_image_detection(upload_bytes, conf, detector)
                except OSError:
                    st.error("This file could not be read as an image. Please choose another one.")
                else:
                    show_image_results(
                        {
                            "conf": conf,
                            "original": upload_bytes,
                            "annotated": annotated,
                            "counts": counts,
                        }
                    )
                    st.write("")
                    if st.button(
                        f"Save this reading to {location_name}" if location_name else "Save this reading",
                        key="vd_upload_save",
                        type="primary",
                        disabled=location_id is None,
                        use_container_width=True,
                    ):
                        try:
                            total = store.add_detection(location_id, "upload", counts)
                            st.success(f"Saved {total} vehicle(s) to {location_name}.")
                        except store.LocationError as exc:
                            st.error(str(exc))

        # ----- snapshot (written first because the live loop below blocks the script) -----
        with snap_tab:
            photo = st.camera_input("Take a photo of the traffic", key="vd_snapshot")
            if photo is not None:
                photo_bytes = photo.getvalue()
                with st.spinner("Detecting vehicles..."):
                    annotated, counts = run_image_detection(photo_bytes, conf, detector)
                show_image_results(
                    {
                        "conf": conf,
                        "original": photo_bytes,
                        "annotated": annotated,
                        "counts": counts,
                    }
                )
                st.write("")
                if st.button(
                    f"Save this reading to {location_name}" if location_name else "Save this reading",
                    key="vd_snap_save",
                    type="primary",
                    disabled=location_id is None,
                    use_container_width=True,
                ):
                    try:
                        total = store.add_detection(location_id, "snapshot", counts)
                        st.success(f"Saved {total} vehicle(s) to {location_name}.")
                    except store.LocationError as exc:
                        st.error(str(exc))

        # ----- live camera -----
        with live_tab:
            st.caption("Click START and allow camera access in your browser.")
            ctx = webrtc_streamer(
                key="vd_live",
                video_processor_factory=LiveVehicleProcessor,
                media_stream_constraints={"video": True, "audio": False},
                rtc_configuration={
                    "iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]
                },
                async_processing=True,
            )

            o1, o2 = st.columns(2)
            with o1:
                auto_save = st.toggle(
                    "Auto-save readings while the camera runs",
                    key="vd_autosave",
                    disabled=location_id is None,
                )
            with o2:
                interval = st.slider(
                    "Save one reading every (seconds)",
                    5, 60, user_prefs()["autosave_interval"], 5,
                    key="vd_interval",
                    disabled=not auto_save,
                )
            save_now = st.button(
                f"Save current reading to {location_name}" if location_name else "Save current reading",
                key="vd_save_now",
                disabled=location_id is None,
                use_container_width=True,
            )

            stats = st.empty()
            status = st.empty()

            if save_now:
                proc = ctx.video_processor if ctx.state.playing else None
                if proc is None:
                    st.warning("Start the camera first, then save a reading.")
                else:
                    try:
                        total = store.add_detection(location_id, "live", proc.get_counts())
                        st.success(f"Saved {total} vehicle(s) to {location_name}.")
                    except store.LocationError as exc:
                        st.error(str(exc))

            last_save = time.time()
            auto_saved = 0
            while ctx.state.playing:
                proc = ctx.video_processor
                if proc is not None:
                    proc.detector = detector
                    proc.conf = conf
                    counts = proc.get_counts()
                    total = sum(counts.values())
                    breakdown = ", ".join(
                        f"{name.title()}: {count}" for name, count in counts.items()
                    ) or "No vehicles in view"
                    stats.markdown(
                        kpi_card(
                            "Vehicles in Frame",
                            f"{total:,}",
                            html.escape(breakdown),
                            "Live",
                        ),
                        unsafe_allow_html=True,
                    )

                    if auto_save and location_id is not None and time.time() - last_save >= interval:
                        try:
                            store.add_detection(location_id, "live", counts)
                            auto_saved += 1
                            last_save = time.time()
                            status.caption(
                                f"Auto-saved {auto_saved} reading(s) to {location_name} in this session."
                            )
                        except store.LocationError as exc:
                            status.error(str(exc))
                            auto_save = False
                time.sleep(0.5)


# ---------------- PAGE: LOCATION MONITORING ----------------
STATUS_COLORS = {"Active": "#22c55e", "Planned": "#38bdf8", "Inactive": "#94a3b8"}


def loc_flash(message):
    """Show a success message after the page reruns."""
    st.session_state["loc_flash"] = message


def render_location_monitoring():
    page_header(
        "Location Monitoring",
        "Manage monitoring locations and review the camera readings saved for each one.",
    )

    flash = st.session_state.pop("loc_flash", None)
    if flash:
        st.success(flash)

    locations = store.list_locations()
    summary = {s["id"]: s for s in store.location_summary()}
    active = sum(1 for l in locations if l["status"] == "Active")
    planned = sum(1 for l in locations if l["status"] == "Planned")
    total_readings = sum(s["readings"] for s in summary.values())

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            kpi_card("Total Locations", f"{len(locations):,}", "Saved monitoring points", "Locations"),
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            kpi_card("Active", f"{active:,}", "Locations with camera readings", "Status",
                     STATUS_COLORS["Active"]),
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            kpi_card("Planned", f"{planned:,}", "Locations with no readings yet", "Status",
                     STATUS_COLORS["Planned"]),
            unsafe_allow_html=True,
        )
    with k4:
        st.markdown(
            kpi_card("Camera Readings", f"{total_readings:,}", "Saved from Vehicle Detection", "Camera"),
            unsafe_allow_html=True,
        )

    st.write("")
    with st.container(key="card_locations"):
        list_tab, readings_tab, add_tab, edit_tab = st.tabs(
            ["All Locations", "Camera Readings", "Add Location", "Edit / Delete"]
        )

        # ----- READ: locations -----
        with list_tab:
            st.markdown(
                section(
                    "Monitoring Locations",
                    "A location becomes Active when its first camera reading is saved.",
                ),
                unsafe_allow_html=True,
            )
            c1, c2 = st.columns([2, 1])
            with c1:
                search = st.text_input(
                    "Search", placeholder="Search by name or description", key="loc_search",
                    label_visibility="collapsed",
                )
            with c2:
                status_filter = st.selectbox(
                    "Status filter", ["All statuses"] + store.STATUSES, key="loc_filter",
                    label_visibility="collapsed",
                )

            shown = [
                l for l in locations
                if (status_filter == "All statuses" or l["status"] == status_filter)
                and (not search.strip()
                     or search.strip().lower() in (l["name"] + " " + l["description"]).lower())
            ]
            if shown:
                rows = []
                for l in shown:
                    s = summary.get(l["id"], {})
                    has_data = s.get("readings", 0) > 0
                    rows.append(
                        {
                            "ID": l["id"],
                            "Location": l["name"],
                            "Description": l["description"] or "-",
                            "Status": l["status"],
                            "Readings": s.get("readings", 0),
                            "Avg Vehicles": round(s["avg_total"], 1) if has_data else None,
                            "Peak": s["peak_total"] if has_data else None,
                            "Last Reading": fmt_reading_time(s["last_reading"]) if has_data else "-",
                        }
                    )
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            else:
                st.markdown(
                    note(
                        "No locations to show",
                        "Nothing matches the current search, or no locations have been added yet. "
                        "Use the Add Location tab to create one.",
                    ),
                    unsafe_allow_html=True,
                )

        # ----- READ: camera readings -----
        with readings_tab:
            st.markdown(
                section(
                    "Camera Readings",
                    "Each reading is the number of vehicles in view at one moment, saved from "
                    "Vehicle Detection. It is not hourly volume.",
                ),
                unsafe_allow_html=True,
            )
            if not locations:
                st.markdown(note("No locations", "Add a location first."), unsafe_allow_html=True)
            else:
                options = [0] + [l["id"] for l in locations]
                names = {0: "All locations", **{l["id"]: l["name"] for l in locations}}
                if st.session_state.get("loc_readings_select") not in options:
                    st.session_state.pop("loc_readings_select", None)
                picked = st.selectbox(
                    "Location", options, format_func=lambda i: names[i], key="loc_readings_select"
                )
                readings = store.list_detections(location_id=picked or None, limit=500)

                if not readings:
                    st.markdown(
                        note(
                            "No readings yet",
                            "Open <b>Vehicle Detection</b>, choose this location and save a reading.",
                        ),
                        unsafe_allow_html=True,
                    )
                else:
                    chart_df = pd.DataFrame(
                        {
                            "Time": [datetime.fromisoformat(r["recorded_at"]) for r in readings],
                            "Vehicles in view": [r["total"] for r in readings],
                            "Location": [r["location_name"] for r in readings],
                        }
                    ).sort_values("Time")
                    fig = px.line(
                        chart_df,
                        x="Time",
                        y="Vehicles in view",
                        color="Location" if picked == 0 else None,
                        markers=True,
                    )
                    if picked != 0:
                        fig.update_traces(line_color="#38bdf8", marker_color="#38bdf8")
                    fig.update_yaxes(rangemode="tozero")
                    show_chart(style_fig(fig, 300))

                    st.dataframe(
                        pd.DataFrame(
                            {
                                "Date / Time": [fmt_reading_time(r["recorded_at"]) for r in readings],
                                "Location": [r["location_name"] for r in readings],
                                "Source": [r["source"].title() for r in readings],
                                "Vehicles in View": [r["total"] for r in readings],
                                "By Type": [breakdown_text(r["breakdown"]) for r in readings],
                            }
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )
                    if len(readings) == 500:
                        st.caption("Showing the 500 most recent readings.")

                    if picked != 0:
                        st.write("")
                        confirm_clear = st.checkbox(
                            f'Yes, delete all readings for "{names[picked]}"',
                            key=f"loc_clear_confirm_{picked}",
                        )
                        if st.button(
                            "Delete readings for this location",
                            key=f"loc_clear_{picked}",
                            disabled=not confirm_clear,
                            use_container_width=True,
                        ):
                            removed = store.delete_detections(picked)
                            loc_flash(f'Deleted {removed} reading(s) for "{names[picked]}".')
                            st.rerun()

        # ----- CREATE -----
        with add_tab:
            st.markdown(
                section("Add a Location", "Names must be unique."),
                unsafe_allow_html=True,
            )
            with st.form("loc_add_form", clear_on_submit=True):
                new_name = st.text_input("Location name", max_chars=80)
                new_desc = st.text_area("Description (optional)", max_chars=300)
                new_status = st.selectbox("Status", store.STATUSES, index=0)
                add_clicked = st.form_submit_button(
                    "Add location", type="primary", use_container_width=True
                )
            if add_clicked:
                try:
                    store.add_location(new_name, new_desc, new_status)
                    loc_flash(f'Added "{new_name.strip()}".')
                    st.rerun()
                except store.LocationError as exc:
                    st.error(str(exc))

        # ----- UPDATE and DELETE -----
        with edit_tab:
            if not locations:
                st.markdown(
                    note("Nothing to edit", "Add a location first."),
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    section("Edit or Remove a Location", "Pick a location, then save changes or delete it."),
                    unsafe_allow_html=True,
                )
                by_id = {l["id"]: l for l in locations}
                if st.session_state.get("loc_edit_select") not in by_id:
                    st.session_state.pop("loc_edit_select", None)
                selected_id = st.selectbox(
                    "Location",
                    list(by_id.keys()),
                    format_func=lambda i: by_id[i]["name"],
                    key="loc_edit_select",
                )
                current = by_id[selected_id]

                # Keys include the id so the fields refresh when another location is picked.
                with st.form(f"loc_edit_form_{selected_id}"):
                    edit_name = st.text_input(
                        "Location name", value=current["name"], max_chars=80,
                        key=f"loc_name_{selected_id}",
                    )
                    edit_desc = st.text_area(
                        "Description (optional)", value=current["description"], max_chars=300,
                        key=f"loc_desc_{selected_id}",
                    )
                    edit_status = st.selectbox(
                        "Status", store.STATUSES,
                        index=store.STATUSES.index(current["status"]),
                        key=f"loc_status_{selected_id}",
                    )
                    save_clicked = st.form_submit_button(
                        "Save changes", type="primary", use_container_width=True
                    )
                if save_clicked:
                    try:
                        store.update_location(selected_id, edit_name, edit_desc, edit_status)
                        loc_flash(f'Updated "{edit_name.strip()}".')
                        st.rerun()
                    except store.LocationError as exc:
                        st.error(str(exc))

                st.write("")
                reading_count = summary.get(selected_id, {}).get("readings", 0)
                st.markdown(
                    section(
                        "Delete",
                        "This permanently removes the location"
                        + (f" and its {reading_count:,} saved reading(s)." if reading_count else "."),
                    ),
                    unsafe_allow_html=True,
                )
                confirm = st.checkbox(
                    f'Yes, delete "{current["name"]}"', key=f"loc_confirm_{selected_id}"
                )
                if st.button(
                    "Delete location",
                    key=f"loc_delete_{selected_id}",
                    disabled=not confirm,
                    use_container_width=True,
                ):
                    try:
                        store.delete_location(selected_id)
                        loc_flash(f'Deleted "{current["name"]}".')
                        st.rerun()
                    except store.LocationError as exc:
                        st.error(str(exc))

    st.caption(
        "Locations and readings are saved in data/traffix.db. Readings are vehicles in view at one "
        "moment from the camera, so they describe what the camera saw, not full traffic flow."
    )


# ---------------- PAGE: TRAFFIC REPORTS ----------------
def render_traffic_reports():
    page_header(
        "Traffic Reports",
        "Build a summary of saved camera readings and the historical dataset, then download it.",
    )

    all_readings = store.list_detections()
    by_id = {loc["id"]: loc["name"] for loc in store.list_locations()}
    today = datetime.now().date()

    # ----- settings -----
    with st.container(key="card_report_settings"):
        st.markdown(
            section(
                "Report Settings",
                "Dates and locations apply to camera readings. The historical dataset section "
                "always covers the whole dataset.",
            ),
            unsafe_allow_html=True,
        )
        if all_readings:
            reading_dates = [datetime.fromisoformat(r["recorded_at"]).date() for r in all_readings]
            default_range = (min(reading_dates), max(reading_dates))
        else:
            default_range = (today, today)

        s1, s2 = st.columns(2)
        with s1:
            picked_dates = st.date_input("Camera reading dates", value=default_range)
        with s2:
            chosen_ids = st.multiselect(
                "Locations",
                list(by_id.keys()),
                default=list(by_id.keys()),
                format_func=lambda i: by_id[i],
            )
        include_historical = st.checkbox(
            "Include the historical dataset section (Metro Interstate)", value=True
        )

    if not isinstance(picked_dates, (list, tuple)) or len(picked_dates) != 2:
        st.info("Pick an end date to finish the date range.")
        return
    start, end = picked_dates

    readings = [
        r for r in all_readings
        if r["location_id"] in chosen_ids
        and start <= datetime.fromisoformat(r["recorded_at"]).date() <= end
    ]
    camera = rb.summarise_readings(readings)
    historical = rb.historical_summary(traffic_data) if include_historical else None

    if not chosen_ids:
        location_text = "none selected"
    elif len(chosen_ids) == len(by_id):
        location_text = "all locations"
    else:
        location_text = ", ".join(by_id[i] for i in chosen_ids)
    filters_text = (
        f"Camera readings from {start:%d %b %Y} to {end:%d %b %Y}. Locations: {location_text}. "
        f"Historical dataset section: {'included' if include_historical else 'not included'}."
    )

    # ----- downloads -----
    st.write("")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    readings_csv = pd.DataFrame(
        {
            "Date / Time": [r["recorded_at"] for r in readings],
            "Location": [r["location_name"] for r in readings],
            "Source": [r["source"] for r in readings],
            "Vehicles in View": [r["total"] for r in readings],
            "By Type": [rb.breakdown_text(r["breakdown"]) for r in readings],
        }
    ).to_csv(index=False).encode("utf-8")
    locations_csv = pd.DataFrame(
        {
            "Location": [l["name"] for l in camera["locations"]],
            "Readings": [l["readings"] for l in camera["locations"]],
            "Average Vehicles": [round(l["avg"], 1) for l in camera["locations"]],
            "Peak": [l["peak"] for l in camera["locations"]],
            "Last Reading": [l["last"] for l in camera["locations"]],
        }
    ).to_csv(index=False).encode("utf-8")

    pdf_bytes = None
    pdf_problem = None
    try:
        pdf_bytes = rb.build_pdf(
            st.session_state.get("username", ""), filters_text, camera, historical
        )
    except ImportError:
        pdf_problem = (
            "PDF export needs one more package. Install it with "
            "<code>py -m pip install reportlab</code>, then restart Streamlit. "
            "The CSV downloads work without it."
        )
    except Exception as exc:
        pdf_problem = f"The PDF could not be built: {html.escape(str(exc))}"

    with st.container(key="card_report_downloads"):
        st.markdown(
            section("Download", "The PDF is the full report. The CSV files hold the raw numbers."),
            unsafe_allow_html=True,
        )
        d1, d2, d3, d4 = st.columns(4)
        with d1:
            st.download_button(
                "PDF report",
                data=pdf_bytes or b"",
                file_name=f"traffix_report_{stamp}.pdf",
                mime="application/pdf",
                type="primary",
                icon=":material/picture_as_pdf:",
                disabled=pdf_bytes is None,
                use_container_width=True,
            )
        with d2:
            st.download_button(
                "Readings CSV",
                data=readings_csv,
                file_name=f"traffix_readings_{stamp}.csv",
                mime="text/csv",
                icon=":material/download:",
                disabled=not readings,
                use_container_width=True,
            )
        with d3:
            st.download_button(
                "Locations CSV",
                data=locations_csv,
                file_name=f"traffix_locations_{stamp}.csv",
                mime="text/csv",
                icon=":material/download:",
                disabled=not readings,
                use_container_width=True,
            )
        with d4:
            hourly_csv = (
                pd.DataFrame(
                    {
                        "Hour": [h for h, _ in historical["hourly"]],
                        "Average Vehicles per Hour": [round(v, 1) for _, v in historical["hourly"]],
                    }
                ).to_csv(index=False).encode("utf-8")
                if historical else b""
            )
            st.download_button(
                "Hourly dataset CSV",
                data=hourly_csv,
                file_name=f"traffix_hourly_average_{stamp}.csv",
                mime="text/csv",
                icon=":material/download:",
                disabled=historical is None,
                use_container_width=True,
            )
        if pdf_problem:
            st.write("")
            st.markdown(note("PDF not available", pdf_problem), unsafe_allow_html=True)

    # ----- preview: camera readings -----
    st.write("")
    st.markdown(
        section(
            "Camera Readings",
            "Each reading is the number of vehicles in view at one moment. It is not hourly volume.",
        ),
        unsafe_allow_html=True,
    )
    if camera["count"] == 0:
        st.markdown(
            note(
                "No camera readings match these settings",
                "Widen the date range or location selection, or save readings from "
                "<b>Vehicle Detection</b>.",
            ),
            unsafe_allow_html=True,
        )
    else:
        r1, r2, r3, r4 = st.columns(4)
        with r1:
            st.markdown(
                kpi_card("Readings", f"{camera['count']:,}", "In the selected range", "Camera"),
                unsafe_allow_html=True,
            )
        with r2:
            st.markdown(
                kpi_card("Locations Reporting", f"{len(camera['locations']):,}",
                         "With at least one reading", "Camera"),
                unsafe_allow_html=True,
            )
        with r3:
            st.markdown(
                kpi_card("Average per Reading", f"{camera['avg']:.1f}",
                         "Vehicles in view", "Camera"),
                unsafe_allow_html=True,
            )
        with r4:
            st.markdown(
                kpi_card("Peak Reading", f"{camera['peak']:,}",
                         "Most vehicles in view at once", "Camera", "#f97316"),
                unsafe_allow_html=True,
            )

        st.write("")
        t1, t2 = st.columns([3, 2])
        with t1:
            with st.container(key="card_report_locations"):
                st.markdown(section("By Location"), unsafe_allow_html=True)
                st.dataframe(
                    pd.DataFrame(
                        {
                            "Location": [l["name"] for l in camera["locations"]],
                            "Readings": [l["readings"] for l in camera["locations"]],
                            "Avg Vehicles": [round(l["avg"], 1) for l in camera["locations"]],
                            "Peak": [l["peak"] for l in camera["locations"]],
                            "Last Reading": [rb.fmt_time(l["last"]) for l in camera["locations"]],
                        }
                    ),
                    use_container_width=True,
                    hide_index=True,
                )
        with t2:
            with st.container(key="card_report_types"):
                st.markdown(
                    section("Vehicle Types", "Counts add up across readings."),
                    unsafe_allow_html=True,
                )
                if camera["types"]:
                    st.dataframe(
                        pd.DataFrame(
                            {
                                "Vehicle type": [n.title() for n in camera["types"]],
                                "Detected": list(camera["types"].values()),
                            }
                        ),
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    st.caption("No vehicles were detected in these readings.")

    # ----- preview: historical dataset -----
    if historical:
        st.write("")
        st.markdown(
            section(
                "Historical Dataset (Metro Interstate)",
                f"{historical['records']:,} hourly records, {historical['start']:%b %Y} to "
                f"{historical['end']:%b %Y}. Not live traffic.",
            ),
            unsafe_allow_html=True,
        )
        h1, h2, h3, h4 = st.columns(4)
        with h1:
            st.markdown(
                kpi_card("Busiest Hour", rb.fmt_hour(historical["peak_hour"]),
                         f"{historical['peak_hour_avg']:,.0f} vehicles/hour on average",
                         "Historical", "#f97316"),
                unsafe_allow_html=True,
            )
        with h2:
            st.markdown(
                kpi_card("Peak vs Off-Peak", f"{historical['peak_avg']:,.0f}",
                         f"Peak-hour average. Off-peak is {historical['offpeak_avg']:,.0f}.",
                         "Historical"),
                unsafe_allow_html=True,
            )
        with h3:
            st.markdown(
                kpi_card("Weekday Average", f"{historical['weekday_avg']:,.0f}",
                         "Vehicles per hour", "Historical"),
                unsafe_allow_html=True,
            )
        with h4:
            st.markdown(
                kpi_card("Weekend Average", f"{historical['weekend_avg']:,.0f}",
                         "Vehicles per hour", "Historical"),
                unsafe_allow_html=True,
            )


# ---------------- PAGE: SETTINGS ----------------
def current_username():
    return str(st.session_state.get("username", "")) or "default"


def user_prefs():
    """The signed-in user's saved preferences (defaults where nothing is saved)."""
    return sset.get_settings(current_username())


def settings_flash(message):
    st.session_state["settings_flash"] = message


def fmt_size(num_bytes):
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 ** 2:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / 1024 ** 2:.1f} MB"


def render_settings():
    page_header(
        "Settings",
        "Your preferences, account and stored data.",
    )

    flash = st.session_state.pop("settings_flash", None)
    if flash:
        st.success(flash)

    username = current_username()
    prefs = user_prefs()
    locations = store.list_locations()

    with st.container(key="card_settings"):
        if is_admin():
            pref_tab, account_tab, data_tab, about_tab = st.tabs(
                ["Preferences", "Account", "Data & Storage", "About"]
            )
        else:
            # Normal users do not get the Data & Storage tab (backup / delete).
            pref_tab, account_tab, about_tab = st.tabs(
                ["Preferences", "Account", "About"]
            )
            data_tab = None

        # ----- preferences -----
        with pref_tab:
            st.markdown(
                section(
                    "Preferences",
                    "Saved for your account. They are the starting values on the pages below.",
                ),
                unsafe_allow_html=True,
            )
            loc_ids = [0] + [l["id"] for l in locations]
            loc_names = {0: "No default", **{l["id"]: l["name"] for l in locations}}
            current_loc = prefs["default_location_id"] if prefs["default_location_id"] in loc_ids else 0

            with st.form("settings_prefs_form"):
                st.markdown("**Vehicle Detection**")
                p_conf = st.slider(
                    "Default confidence threshold",
                    0.10, 0.90, prefs["detect_conf"], 0.05,
                    help="Higher values keep only detections the model is more sure about.",
                )
                p_interval = st.slider(
                    "Default auto-save interval (seconds)",
                    5, 60, prefs["autosave_interval"], 5,
                )
                p_loc = st.selectbox(
                    "Default monitoring location",
                    loc_ids,
                    index=loc_ids.index(current_loc),
                    format_func=lambda i: loc_names[i],
                )
                st.markdown("**Dashboard**")
                p_gran = st.radio(
                    "Default traffic trend view",
                    sset.GRANULARITIES,
                    index=sset.GRANULARITIES.index(prefs["trend_granularity"]),
                    horizontal=True,
                )
                saved = st.form_submit_button(
                    "Save preferences", type="primary", use_container_width=True
                )
            if saved:
                sset.set_settings(
                    username,
                    {
                        "detect_conf": p_conf,
                        "autosave_interval": p_interval,
                        "default_location_id": p_loc,
                        "trend_granularity": p_gran,
                    },
                )
                settings_flash("Preferences saved. They apply the next time you open those pages.")
                st.rerun()

            if st.button("Reset preferences to defaults", key="settings_reset"):
                sset.reset_settings(username)
                settings_flash("Preferences reset to defaults.")
                st.rerun()

        # ----- account -----
        with account_tab:
            st.markdown(
                section(
                    "Profile Picture",
                    "Shown in the sidebar. Any photo works; it is cropped to a square.",
                ),
                unsafe_allow_html=True,
            )
            st.session_state.setdefault("avatar_uploader_n", 0)
            a1, a2 = st.columns([1, 3])
            with a1:
                st.markdown(avatar_html(username, 120), unsafe_allow_html=True)
            with a2:
                upload = st.file_uploader(
                    "Choose a picture (PNG, JPG or WEBP, up to 5 MB)",
                    type=["png", "jpg", "jpeg", "webp"],
                    key=f"avatar_upload_{st.session_state['avatar_uploader_n']}",
                )
                if upload is not None:
                    st.image(upload, caption="Preview", width=120)
                    if st.button("Save profile picture", type="primary", key="avatar_save"):
                        try:
                            sset.set_avatar(username, upload.getvalue())
                            st.session_state["avatar_uploader_n"] += 1
                            settings_flash("Profile picture updated.")
                            st.rerun()
                        except sset.AvatarError as exc:
                            st.error(str(exc))
                if sset.get_avatar(username) is not None:
                    if st.button("Remove picture", key="avatar_remove"):
                        sset.remove_avatar(username)
                        settings_flash("Profile picture removed.")
                        st.rerun()

            st.write("")
            st.markdown(
                section("Account", "The account you are signed in with."),
                unsafe_allow_html=True,
            )
            st.markdown(
                note(
                    "Signed in as " + html.escape(username),
                    "Preferences and your profile picture are saved separately for each username, "
                    "so other people who sign in to TRAFFIX keep their own.",
                ),
                unsafe_allow_html=True,
            )
            st.write("")
            render_authenticator_card(
                st.session_state.get("user_id"), username, section
            )

            st.write("")
            if st.button(
                "Sign out", key="settings_logout", icon=":material/logout:", use_container_width=True
            ):
                logout_user()

        # ----- data and storage -----
        if data_tab is not None and is_admin():
            with data_tab:
                st.markdown(
                    section(
                        "Data & Storage",
                        "Everything TRAFFIX saves (locations, camera readings, preferences, profile "
                        "pictures) lives in one database file.",
                    ),
                    unsafe_allow_html=True,
                )
                info = sset.storage_info()
                m1, m2, m3 = st.columns(3)
                with m1:
                    st.markdown(
                        kpi_card("Database Size", fmt_size(info["size_bytes"]),
                                 html.escape(info["path"].name), "Storage"),
                        unsafe_allow_html=True,
                    )
                with m2:
                    st.markdown(
                        kpi_card("Locations", f"{info['locations']:,}", "Saved monitoring points", "Storage"),
                        unsafe_allow_html=True,
                    )
                with m3:
                    span = (
                        f"{rb.fmt_time(info['oldest'])} to {rb.fmt_time(info['newest'])}"
                        if info["readings"] else "No readings saved yet"
                    )
                    st.markdown(
                        kpi_card("Camera Readings", f"{info['readings']:,}", span, "Storage"),
                        unsafe_allow_html=True,
                    )

                st.write("")
                st.markdown(
                    section("Backup", "Download a copy of the whole database. Keep it somewhere safe."),
                    unsafe_allow_html=True,
                )
                if info["path"].exists():
                    st.download_button(
                        "Download database backup",
                        data=sset.backup_bytes(),
                        file_name=f"traffix_backup_{datetime.now():%Y%m%d_%H%M}.db",
                        mime="application/octet-stream",
                        icon=":material/download:",
                        use_container_width=True,
                    )

                st.write("")
                st.markdown(
                    section(
                        "Clear Camera Readings",
                        "Locations and preferences are kept. Only saved camera readings are removed.",
                    ),
                    unsafe_allow_html=True,
                )
                scopes = {
                    "Readings older than 7 days": 7,
                    "Readings older than 30 days": 30,
                    "Readings older than 90 days": 90,
                    "All readings": None,
                }
                scope_label = st.selectbox("What to delete", list(scopes.keys()), key="settings_scope")
                confirm_delete = st.checkbox(
                    f"Yes, delete: {scope_label.lower()}", key=f"settings_confirm_{scope_label}"
                )
                if st.button(
                    "Delete readings",
                    key="settings_delete_readings",
                    disabled=not confirm_delete or info["readings"] == 0,
                    use_container_width=True,
                ):
                    removed = sset.delete_readings(scopes[scope_label])
                    settings_flash(f"Deleted {removed:,} reading(s).")
                    st.rerun()

        # ----- about -----
        with about_tab:
            st.markdown("""
            ### Intelligent Traffic Density Prediction

            TRAFFIX is an AI-powered traffic monitoring system
            designed to analyse traffic patterns and predict
            road congestion.

            ### Key Features

            - Historical traffic data analysis
            - Machine learning-based traffic prediction
            - Traffic density classification
            - Peak-hour traffic analysis
            - Live camera vehicle detection
            - Monitoring locations with saved camera readings
            - Downloadable PDF and CSV traffic reports
            - Personal profile pictures

            ### Technologies Used

            - Python
            - Pandas and NumPy
            - Scikit-learn
            - Random Forest
            - YOLOv8 (Ultralytics)
            - SQLite
            - Plotly
            - Streamlit

            ### Project Objective

            To support smarter traffic monitoring and help
            understand traffic congestion patterns.
            """)


# ---------------- ROUTER ----------------
current_page = st.session_state["current_page"]

# Server-side check: hiding the menu is not enough, so block the page itself.
if not can_access(current_page):
    st.session_state["current_page"] = "Dashboard"
    st.error("You do not have permission to open this page. Ask an administrator for access.")
    st.stop()

if current_page == "Dashboard":
    render_dashboard()
elif current_page == "Traffic Density Predictor":
    render_predictor()
elif current_page == "Vehicle Detection":
    render_vehicle_detection()
elif current_page == "Peak Hour Analysis":
    render_peak_hour_analysis()
elif current_page == "Future Prediction":
    render_future_prediction()
elif current_page == "Location Monitoring":
    render_location_monitoring()
elif current_page == "Traffic Reports":
    render_traffic_reports()
elif current_page == "Settings":
    render_settings()


# ---------------- FOOTER ----------------
st.write("")
st.caption("TRAFFIX · Intelligent Traffic Density Prediction & Congestion Monitoring System")