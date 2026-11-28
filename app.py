import base64
import os
import re
from datetime import date, datetime, timedelta
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# --- KONFIGURATION ---
st.set_page_config(
    page_title="AGF Svømning – Performance Dashboard",
    page_icon="⚪",
    layout="wide",
)

SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vQ4z1vstw_vNusCuZdgYesIYbmvI52mD3sYKlTykpk370wyGAnfpbdru0VCj7c7CX9JBWzeBi_d1Evf/pub?gid=1598959285&single=true&output=csv"
POLAR_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vQ4z1vstw_vNusCuZdgYesIYbmvI52mD3sYKlTykpk370wyGAnfpbdru0VCj7c7CX9JBWzeBi_d1Evf/pub?gid=244605641&single=true&output=csv"
ATHLETE_NAME = "Sofus"
LOGO_FILE = "agf_logo.png"

# Faste træningstider (0 = Mandag ... 6 = Søndag)
TRAINING_SCHEDULE = {
    0: {"dag": "Mandag", "pas": ["Morgen: 05:50 – 07:30", "Aften: 15:45 – 17:45"]},
    1: {"dag": "Tirsdag", "pas": ["Morgen: 05:50 – 07:30", "Aften: 15:30 – 17:30"]},
    2: {"dag": "Onsdag", "pas": ["Aften: 15:30 – 17:30"]},
    3: {"dag": "Torsdag", "pas": ["Morgen: 05:50 – 07:30", "Aften: 16:00 – 18:00"]},
    4: {"dag": "Fredag", "pas": ["Morgen: 05:50 – 07:30"]},
    5: {"dag": "Lørdag", "pas": ["Morgen: 06:00 – 08:00"]},
    6: {"dag": "Søndag", "pas": ["Ingen fast planlagt træning"]},
}

# Procentvise 50m split-profiler baseret på internationale finaler (50m langbane reference)
RACE_PROFILES = {
    "100m Butterfly": {
        "distance": 100,
        "default_time": "0:54.50",
        "splits_50": [0.472, 0.528],
        "kortbane_only": False,
        "beskrivelse": "Høj front-end speed med startspring; typisk ~5,6 % fald på 2. 50m pga. høj laktatophobning.",
    },
    "100m Brystsvømning": {
        "distance": 100,
        "default_time": "1:02.00",
        "splits_50": [0.475, 0.525],
        "kortbane_only": False,
        "beskrivelse": "Kraftigt startspring og langt undervandsarbejde gør 1. 50m ca. 5,0 % hurtigere end 2. 50m.",
    },
    "100m Fri": {
        "distance": 100,
        "default_time": "0:50.50",
        "splits_50": [0.481, 0.519],
        "kortbane_only": False,
        "beskrivelse": "Kontrolleret høj fart på 1. 50m uden at oversyre frekvensen før vendingen (~3,8 % forskel).",
    },
    "100m Rygsvømning": {
        "distance": 100,
        "default_time": "0:56.00",
        "splits_50": [0.484, 0.516],
        "kortbane_only": False,
        "beskrivelse": "Den mest jævne 100m-profil med stabil armfrekvens gennem hele løbet (~3,2 % forskel).",
    },
    "100m Medley (kun 25m)": {
        "distance": 100,
        "default_time": "0:56.50",
        "splits_50": [0.476, 0.524],
        "kortbane_only": True,
        "beskrivelse": "Fly + Ryg på 1. 50m mod Bryst + Fri på 2. 50m (brystbenet trækker 2. halvdel op).",
    },
    "200m Fri": {
        "distance": 200,
        "default_time": "1:50.00",
        "splits_50": [0.237, 0.254, 0.256, 0.253],
        "kortbane_only": False,
        "beskrivelse": "Hurtig 1. 50m (start), stabilt højt cruise-tempo på 2. og 3. 50m, og lille kick hjem på sidste 50m.",
    },
    "200m Butterfly": {
        "distance": 200,
        "default_time": "2:00.00",
        "splits_50": [0.232, 0.253, 0.257, 0.258],
        "kortbane_only": False,
        "beskrivelse": "Økonomisk rytme på de første 100m er afgørende for at undgå markant dyk på sidste 50m.",
    },
    "200m Rygsvømning": {
        "distance": 200,
        "default_time": "2:02.00",
        "splits_50": [0.238, 0.253, 0.255, 0.254],
        "kortbane_only": False,
        "beskrivelse": "Meget jævn fordeling over de sidste tre 50'ere med fokus på ensartet undervandsarbejde.",
    },
    "200m Brystsvømning": {
        "distance": 200,
        "default_time": "2:15.00",
        "splits_50": [0.235, 0.253, 0.256, 0.256],
        "kortbane_only": False,
        "beskrivelse": "Lange tag og høj glideeffektivitet på første 100m bevarer kraften til sidste 50m.",
    },
    "200m Medley": {
        "distance": 200,
        "default_time": "2:04.00",
        "splits_50": [0.226, 0.254, 0.282, 0.238],
        "kortbane_only": False,
        "beskrivelse": "Fordelt efter stilart: Fly (22,6%) → Ryg (25,4%) → Bryst (28,2%) → Fri afslutning (23,8%).",
    },
    "400m Fri": {
        "distance": 400,
        "default_time": "3:55.00",
        "splits_50": [0.118, 0.126, 0.127, 0.127, 0.127, 0.127, 0.126, 0.122],
        "kortbane_only": False,
        "beskrivelse": "Klassisk negativ/jævn pacing med kontrolleret midterfase og stærk afslutning på sidste 100m.",
    },
    "400m Medley": {
        "distance": 400,
        "default_time": "4:22.00",
        "splits_50": [0.111, 0.120, 0.126, 0.128, 0.140, 0.142, 0.118, 0.115],
        "kortbane_only": False,
        "beskrivelse": "100m Fly (23,1%) → 100m Ryg (25,4%) → 100m Bryst (28,2%) → 100m Fri (23,3%).",
    },
}


# --- INDLÆS LOGO TIL BAGGRUND & SIDEBAR ---
def get_base64_image(image_path: str) -> str:
    if not os.path.exists(image_path):
        return ""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode()


logo_b64 = get_base64_image(LOGO_FILE)

# --- AGF.DK FARVETEMA, PILL-NAVIGATION & RESTITUTIONSBAR (CSS) ---
watermark_css = (
    f"""
    .stApp::before {{
        content: "";
        position: fixed;
        top: 0;
        left: 0;
        width: 100vw;
        height: 100vh;
        background-image: url("data:image/png;base64,{logo_b64}");
        background-repeat: no-repeat;
        background-position: 56% center;
        background-size: 460px;
        opacity: 0.08;
        filter: grayscale(1) invert(1) contrast(2);
        mix-blend-mode: screen;
        pointer-events: none;
        z-index: 0;
    }}
    """
    if logo_b64
    else ""
)

st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    html, body, [class*="css"], .stApp {{
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
    }}

    /* AGF.dk dyb midnatsblå baggrund */
    .stApp {{
        background-color: #131727;
        color: #ffffff;
    }}

    {watermark_css}

    /* AGF.dk overskrifter i Montserrat */
    h1 {{
        font-family: 'Montserrat', sans-serif !important;
        font-weight: 800 !important;
        text-transform: uppercase;
        letter-spacing: 0.02em !important;
        color: #ffffff !important;
        font-size: 2.05rem !important;
        margin-bottom: 0.25rem !important;
    }}

    h2, h3 {{
        font-family: 'Montserrat', sans-serif !important;
        font-weight: 700 !important;
        letter-spacing: 0.01em !important;
        color: #ffffff !important;
    }}

    /* Sidebar i mørkere AGF-marine */
    [data-testid="stSidebar"] {{
        background-color: #0e111e;
        border-right: 1px solid rgba(255, 255, 255, 0.12);
    }}

    [data-testid="stSidebar"] > div:first-child {{
        padding-top: 1.4rem;
    }}

    .sidebar-logo {{
        width: 112px;
        filter: grayscale(1) invert(1) contrast(2);
        mix-blend-mode: screen;
        margin-bottom: 14px;
    }}

    /* Hold-header i sidebar (inspireret af AGF1-dropdown i referencebillede) */
    .agf-team-header {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 10px 14px;
        margin-bottom: 14px;
        border-radius: 12px;
        background-color: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
    }}

    .agf-team-left {{
        display: flex;
        align-items: center;
        gap: 11px;
        font-family: 'Montserrat', sans-serif;
        font-weight: 800;
        font-size: 0.96rem;
        letter-spacing: 0.02em;
        color: #ffffff;
    }}

    .agf-team-arrows {{
        color: #8f9bb3;
        font-size: 0.72rem;
        line-height: 1;
        display: flex;
        flex-direction: column;
    }}

    .agf-nav-section {{
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.75rem;
        font-weight: 600;
        color: #7c879e;
        padding: 14px 14px 6px 14px;
        letter-spacing: 0.03em;
    }}

    /* Pill-navigation knapper i sidebar */
    [data-testid="stSidebar"] .stButton > button {{
        width: 100% !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        text-align: left !important;
        padding: 0.78rem 1.1rem !important;
        border-radius: 16px !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        font-size: 0.96rem !important;
        text-transform: none !important;
        letter-spacing: 0.005em !important;
        margin-bottom: 4px !important;
        transition: all 0.18s ease !important;
    }}

    /* Aktiv side = Hvidt pill-kort (som Dashboard i referencebilledet) */
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {{
        background-color: #ffffff !important;
        color: #131727 !important;
        font-weight: 700 !important;
        border: none !important;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35) !important;
    }}

    [data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {{
        background-color: #f4f6fa !important;
        transform: none !important;
    }}

    /* Inaktiv side = Transparent med afdæmpet tekst */
    [data-testid="stSidebar"] .stButton > button[kind="secondary"] {{
        background-color: transparent !important;
        color: #9ba5be !important;
        font-weight: 600 !important;
        border: 1px solid transparent !important;
        box-shadow: none !important;
    }}

    [data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {{
        background-color: rgba(255, 255, 255, 0.06) !important;
        color: #ffffff !important;
        transform: none !important;
    }}

    /* Micro-labels (uppercase i AGF-stil) */
    .agf-label {{
        font-family: 'Montserrat', sans-serif;
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        color: #b8c0d4;
        margin-bottom: 6px;
    }}

    /* AGF.dk kort med skarp kant */
    .agf-card {{
        background-color: rgba(27, 32, 54, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 6px;
        padding: 18px 20px;
        margin-bottom: 16px;
    }}

    /* 5-punkts KPI-grid (3 øverst, 2 nederst) */
    .agf-kpi-grid-3 {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 10px;
        margin-top: 12px;
        margin-bottom: 10px;
    }}

    .agf-kpi-grid-2 {{
        display: grid;
        grid-template-columns: repeat(2, 1fr);
        gap: 10px;
        margin-bottom: 16px;
    }}

    .agf-kpi {{
        background-color: rgba(27, 32, 54, 0.9);
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 6px;
        padding: 13px 15px;
    }}

    .agf-kpi-value {{
        font-family: 'Montserrat', sans-serif;
        font-size: 1.55rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #ffffff;
        line-height: 1.2;
    }}

    .agf-kpi-unit {{
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.85rem;
        font-weight: 500;
        color: #9ba5be;
    }}

    .agf-kpi-sub {{
        font-size: 0.74rem;
        color: #9ba5be;
        margin-top: 3px;
    }}

    /* Træningsplan-banner i AGF-stil */
    .agf-schedule {{
        background-color: rgba(27, 32, 54, 0.92);
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-left: 4px solid #ffffff;
        border-radius: 6px;
        padding: 13px 18px;
        margin-bottom: 22px;
        font-size: 0.92rem;
        color: #ffffff;
    }}

    /* Hovedindholdets pille-formede hvide knapper */
    [data-testid="stAppViewContainer"] .stButton>button,
    [data-testid="stFormSubmitButton"]>button {{
        background-color: #ffffff !important;
        color: #131727 !important;
        border: none !important;
        border-radius: 999px !important;
        font-family: 'Montserrat', sans-serif !important;
        font-weight: 700 !important;
        font-size: 0.76rem !important;
        text-transform: uppercase !important;
        letter-spacing: 0.06em !important;
        padding: 0.55rem 1.35rem !important;
        transition: all 0.2s ease !important;
    }}

    [data-testid="stAppViewContainer"] .stButton>button:hover,
    [data-testid="stFormSubmitButton"]>button:hover {{
        background-color: #e2e6f0 !important;
        transform: translateY(-1px);
    }}

    /* FIFA 13 Restitutionsbar */
    .cylinder-bar-bg {{
        background: #0e111e;
        border: 1.5px solid rgba(255, 255, 255, 0.2);
        border-radius: 12px;
        height: 26px;
        width: 100%;
        position: relative;
        overflow: hidden;
        box-shadow: inset 0 2px 5px rgba(0,0,0,0.7);
        margin-top: 10px;
    }}

    .cylinder-bar-fill {{
        height: 100%;
        border-radius: 10px 0 0 10px;
        box-shadow: inset 0 6px 10px rgba(255,255,255,0.35), inset 0 -6px 10px rgba(0,0,0,0.4);
        transition: width 0.5s ease-in-out;
    }}

    .glow-green {{
        background: linear-gradient(180deg, #5eff33 0%, #32b305 50%, #1e6d02 100%);
    }}
    .glow-yellow {{
        background: linear-gradient(180deg, #ffee33 0%, #b39b05 50%, #6d5d02 100%);
    }}
    .glow-red {{
        background: linear-gradient(180deg, #ff3333 0%, #b30505 50%, #6d0202 100%);
    }}

    /* Pulszone-bjælke */
    .zone-bar {{
        display: flex;
        height: 12px;
        width: 100%;
        border-radius: 6px;
        overflow: hidden;
        background: #0e111e;
        margin: 10px 0 8px 0;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# --- BEREGNINGSMODEL (5-PUNKTS MORGENTJEK + MODEL A POLAR) ---
def clean_danish_timestamp(val: str) -> str:
    s = str(val).strip()
    s = re.sub(r"(\d{1,2})\.(\d{2})\.(\d{2})", r"\1:\2:\3", s)
    return s


def scale_1_to_5(val: float, invert: bool = False) -> float:
    """Omregner 1-5 skala til 1.0 - 10.0 (hvor 3 = 5.5, 5 = 10.0 eller omvendt)."""
    v = min(5.0, max(1.0, float(val)))
    if invert:
        return round(10.0 - (v - 1.0) * 2.25, 2)
    return round(1.0 + (v - 1.0) * 2.25, 2)


def calc_morning_score(
    soevn_timer: float,
    soevn_kvalitet: float,
    energi: float,
    oemhed: float,
    stress: float,
) -> float:
    """5-punkts vægtning: Søvn 20%, Søvnkvalitet 15%, Energi 25%, Ømhed (omvendt) 25%, Stress (omvendt) 15%."""
    s_len = min(10.0, max(1.0, 1.0 + (float(soevn_timer) - 4.0) * 2.25))
    s_qual = scale_1_to_5(soevn_kvalitet, invert=False)
    s_energi = scale_1_to_5(energi, invert=False)
    s_oemhed = scale_1_to_5(oemhed, invert=True)
    s_stress = scale_1_to_5(stress, invert=True)

    weighted = (
        0.20 * s_len
        + 0.15 * s_qual
        + 0.25 * s_energi
        + 0.25 * s_oemhed
        + 0.15 * s_stress
    )
    return round(weighted, 1)


def calc_polar_recovery_score(varighed_min: float, z4_min: float, z5_min: float) -> float:
    """Model A: Omregner gårsdagens Polar-belastning til restitutionsscore (1.0 - 10.0)."""
    load_points = (varighed_min * 0.035) + (z4_min * 0.10) + (z5_min * 0.18)
    recovery = 10.0 - load_points
    return round(min(10.0, max(1.0, recovery)), 1)


def get_readiness_status(score: float):
    if score >= 7.5:
        return "Klar til fuld belastning", "glow-green"
    elif score >= 5.5:
        return "Moderat parathed – overvej justering", "glow-yellow"
    else:
        return "Lav parathed – tag en snak / sænk volumen", "glow-red"


# --- HJÆLPEFUNKTIONER TIL RACE PACING GUIDE ---
def parse_swim_time(time_str: str) -> float:
    """Konverterer input som '54.50', '0:54,50' eller '1:50.25' til sekunder."""
    s = str(time_str).strip().replace(",", ".")
    if not s:
        return 0.0
    if ":" in s:
        parts = s.split(":")
        if len(parts) != 2:
            return 0.0
        mins = float(parts[0])
        secs = float(parts[1])
        return mins * 60.0 + secs
    return float(s)


def format_swim_time(total_sec: float) -> str:
    """Formaterer sekunder pænt som SS.xx eller M:SS.xx."""
    if total_sec < 0:
        total_sec = 0.0
    mins = int(total_sec // 60)
    secs = total_sec - (mins * 60)
    if mins > 0:
        return f"{mins}:{secs:05.2f}"
    return f"{secs:.2f}"


def calculate_race_splits(total_sec: float, splits_50_pct: list, is_short_course: bool):
    """Udregner 50m og 25m splits ud fra procentfordeling og bassinlængde."""
    pcts = list(splits_50_pct)

    # Kortbane (25m) har flere vendinger og giver en smule mere jævn 2. halvdel (~0,4% skift)
    if is_short_course and len(pcts) >= 2:
        half = len(pcts) // 2
        shift_per_split = 0.004 / half
        for i in range(half):
            pcts[i] += shift_per_split
        for i in range(half, len(pcts)):
            pcts[i] -= shift_per_split

    total_pct = sum(pcts)
    pcts = [p / total_pct for p in pcts]

    rows_50 = []
    cum_50 = 0.0
    for idx, p in enumerate(pcts):
        dist = (idx + 1) * 50
        split_t = total_sec * p
        cum_50 += split_t
        rows_50.append(
            {
                "Distance": f"{dist}m",
                "50m Split": format_swim_time(split_t),
                "Akkumuleret": format_swim_time(cum_50),
                "Andel (%)": f"{p * 100:.1f} %",
                "split_sec": round(split_t, 2),
                "cum_sec": round(cum_50, 2),
            }
        )

    rows_25 = []
    cum_25 = 0.0
    for idx, r50 in enumerate(rows_50):
        s50 = r50["split_sec"]
        if idx == 0:
            t25_a = s50 * 0.472
            t25_b = s50 - t25_a
        else:
            t25_a = s50 * 0.496
            t25_b = s50 - t25_a

        for sub_idx, t25 in enumerate([t25_a, t25_b]):
            dist_25 = idx * 50 + (sub_idx + 1) * 25
            cum_25 += t25
            rows_25.append(
                {
                    "Distance": f"{dist_25}m",
                    "25m Split": format_swim_time(t25),
                    "Akkumuleret": format_swim_time(cum_25),
                    "split_sec": round(t25, 2),
                }
            )

    return pd.DataFrame(rows_50), pd.DataFrame(rows_25)


@st.cache_data(ttl=60)
def load_sheet_data(url: str) -> pd.DataFrame:
    if not url or "INDSÆT_DIT_CSV_LINK_HER" in url:
        return pd.DataFrame()

    raw = pd.read_csv(url)
    if raw.empty or raw.shape[1] < 6:
        return pd.DataFrame()

    df = pd.DataFrame()
    ts_clean = raw.iloc[:, 0].apply(clean_danish_timestamp)
    df["timestamp"] = pd.to_datetime(ts_clean, dayfirst=True, errors="coerce")
    df = df.dropna(subset=["timestamp"]).copy()

    df["dato"] = df["timestamp"].dt.strftime("%Y-%m-%d")
    df["tidspunkt_sendt"] = df["timestamp"].dt.strftime("%H:%M")

    df["soevn_timer"] = pd.to_numeric(
        raw.loc[df.index, raw.columns[1]].astype(str).str.replace(",", ".", regex=False),
        errors="coerce",
    )
    df["soevn_kvalitet"] = pd.to_numeric(raw.loc[df.index, raw.columns[2]], errors="coerce")
    df["energi"] = pd.to_numeric(raw.loc[df.index, raw.columns[3]], errors="coerce")
    df["oemhed"] = pd.to_numeric(raw.loc[df.index, raw.columns[4]], errors="coerce")
    df["stress"] = pd.to_numeric(raw.loc[df.index, raw.columns[5]], errors="coerce")

    if raw.shape[1] >= 7:
        df["kommentar"] = raw.loc[df.index, raw.columns[6]].fillna("").astype(str).str.slice(0, 80)
    else:
        df["kommentar"] = ""

    df = df.dropna(subset=["soevn_timer", "soevn_kvalitet", "energi", "oemhed", "stress"]).copy()
    df = df.sort_values("timestamp").drop_duplicates(subset=["dato"], keep="last").reset_index(drop=True)

    df["morgen_score"] = df.apply(
        lambda r: calc_morning_score(
            r["soevn_timer"],
            r["soevn_kvalitet"],
            r["energi"],
            r["oemhed"],
            r["stress"],
        ),
        axis=1,
    )
    return df


@st.cache_data(ttl=60)
def load_polar_data(url: str) -> pd.DataFrame:
    if not url or "INDSÆT_POLAR_CSV_LINK_HER" in url:
        return pd.DataFrame()

    try:
        raw = pd.read_csv(url)
    except Exception:
        return pd.DataFrame()

    if raw.empty or "Dato" not in raw.columns:
        return pd.DataFrame()

    num_cols = [
        "Varighed_min", "Gns_puls", "Maks_puls", "Kcal",
        "Distance_m", "Zone1_min", "Zone2_min", "Zone3_min", "Zone4_min", "Zone5_min"
    ]
    for col in num_cols:
        if col in raw.columns:
            raw[col] = pd.to_numeric(
                raw[col].astype(str).str.replace(",", ".", regex=False),
                errors="coerce",
            ).fillna(0.0)
        else:
            raw[col] = 0.0

    raw["Dato"] = raw["Dato"].astype(str).str.strip().str.slice(0, 10)
    return raw


def get_polar_summary_for_date(polar_df: pd.DataFrame, target_date_str: str):
    """Henter Polar-pas fra dagen før (de seneste 24 timer) til Model A."""
    if polar_df.empty:
        return None

    target_dt = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    prev_date_str = (target_dt - timedelta(days=1)).isoformat()

    day_sessions = polar_df[polar_df["Dato"] == prev_date_str]
    if day_sessions.empty:
        return None

    varighed = float(day_sessions["Varighed_min"].sum())
    z1 = float(day_sessions["Zone1_min"].sum())
    z2 = float(day_sessions["Zone2_min"].sum())
    z3 = float(day_sessions["Zone3_min"].sum())
    z4 = float(day_sessions["Zone4_min"].sum())
    z5 = float(day_sessions["Zone5_min"].sum())
    kcal = int(day_sessions["Kcal"].sum())
    gns_puls = int(round(day_sessions[day_sessions["Gns_puls"] > 0]["Gns_puls"].mean())) if (day_sessions["Gns_puls"] > 0).any() else 0
    maks_puls = int(day_sessions["Maks_puls"].max())
    antal_pas = len(day_sessions)
    polar_rec_score = calc_polar_recovery_score(varighed, z4, z5)

    return {
        "dato": prev_date_str,
        "antal_pas": antal_pas,
        "varighed_min": round(varighed, 1),
        "gns_puls": gns_puls,
        "maks_puls": maks_puls,
        "kcal": kcal,
        "z1": round(z1, 1),
        "z2": round(z2, 1),
        "z3": round(z3, 1),
        "z4": round(z4, 1),
        "z5": round(z5, 1),
        "polar_recovery": polar_rec_score,
    }


def check_deadline_status(tid_str: str) -> str:
    try:
        t = datetime.strptime(tid_str, "%H:%M").time()
        if t <= datetime.strptime("12:00", "%H:%M").time():
            return f"Modtaget kl. {tid_str} · Inden deadline (12:00)"
        return f"Modtaget sent kl. {tid_str} · Efter deadline (12:00)"
    except Exception:
        return f"Modtaget kl. {tid_str}"


# --- PINKODE-BESKYTTELSE ---
def get_coach_pin() -> str:
    try:
        return str(st.secrets["COACH_PIN"])
    except Exception:
        return "5711"


if "coach_logged_in" not in st.session_state:
    st.session_state["coach_logged_in"] = False

if not st.session_state["coach_logged_in"]:
    st.markdown('<div class="agf-label">AGF SVØMNING · PERFORMANCE</div>', unsafe_allow_html=True)
    st.title("Træner Login")
    st.write("Indtast pinkode for at tilgå atletdata.")
    with st.form("login_form"):
        pin_input = st.text_input("Pinkode", type="password", max_chars=10)
        submitted = st.form_submit_button("Log ind →")
        if submitted:
            if pin_input == get_coach_pin():
                st.session_state["coach_logged_in"] = True
                st.rerun()
            else:
                st.error("Forkert pinkode. Prøv igen.")
    st.stop()


# --- SIDEBAR NAVIGATION (PILL-STIL SOM REFERENCEBILLEDE) ---
if "active_page" not in st.session_state:
    st.session_state["active_page"] = "Daglig Parathed"

with st.sidebar:
    if logo_b64:
        st.markdown(
            f'<img src="data:image/png;base64,{logo_b64}" class="sidebar-logo" alt="AGF Svømning">',
            unsafe_allow_html=True,
        )

    # Hold-header øverst (AGF Svømning)
    st.markdown(
        """
        <div class="agf-team-header">
            <div class="agf-team-left">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#9ba5be" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
                    <circle cx="9" cy="7" r="4"></circle>
                    <path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>
                    <path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
                </svg>
                <span>AGF Svømning</span>
            </div>
            <div class="agf-team-arrows">
                <span>⌃</span>
                <span style="margin-top:-4px;">⌄</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Primære menupunkter med hvidt pill-kort på aktiv side
    nav_items = [
        ("Daglig Parathed", "⌂   Dashboard & Parathed"),
        ("Race Pacing Guide", "⏱   Race Pacing Guide"),
    ]

    for page_key, label_txt in nav_items:
        is_active = st.session_state["active_page"] == page_key
        if st.button(
            label_txt,
            key=f"nav_{page_key}",
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):
            st.session_state["active_page"] = page_key
            st.rerun()

    st.markdown('<div class="agf-nav-section">Atlet & Data</div>', unsafe_allow_html=True)

    if st.session_state["active_page"] == "Daglig Parathed":
        st.selectbox("Vælg atlet", [ATHLETE_NAME], label_visibility="collapsed")
        st.write("")
        if st.button("↻   Opdatér data", key="btn_refresh_nav", type="secondary", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
        st.caption("Synkroniseret med Google Sheets & Polar Flow.")
    else:
        st.caption("Procentbaseret split-model ud fra internationale finaler.")

valgt_side = st.session_state["active_page"]


# ==============================================================================
# SIDE 1: DAGLIG PARATHED (HOVED-DASHBOARD)
# ==============================================================================
if valgt_side == "Daglig Parathed":
    st.markdown('<div class="agf-label">ATLET-OVERBLIK · DAGLIG PARATHED</div>', unsafe_allow_html=True)
    st.title(f"{ATHLETE_NAME}")

    if "INDSÆT_DIT_CSV_LINK_HER" in SHEET_CSV_URL:
        st.error("Husk at indsætte dit Google Sheets `.csv`-link i `SHEET_CSV_URL` i `app.py`.")
        st.stop()

    try:
        df = load_sheet_data(SHEET_CSV_URL)
    except Exception as e:
        st.error(f"Kunne ikke hente data fra Google Sheets. Tjek at arket har de 6 nye kolonner. Fejl: {e}")
        st.stop()

    polar_df = load_polar_data(POLAR_CSV_URL)

    # Beregn samlet score (Model A: 80% morgentjek + 20% Polar hvis tilgængelig, ellers 100% morgentjek)
    if not df.empty:
        samlede_scores = []
        polar_brugt = []
        for _, r in df.iterrows():
            p_sum = get_polar_summary_for_date(polar_df, str(r["dato"]))
            if p_sum is not None:
                combined = round(0.80 * float(r["morgen_score"]) + 0.20 * float(p_sum["polar_recovery"]), 1)
                samlede_scores.append(combined)
                polar_brugt.append(True)
            else:
                samlede_scores.append(float(r["morgen_score"]))
                polar_brugt.append(False)
        df["samlet_score"] = samlede_scores
        df["polar_aktiv"] = polar_brugt

    valgt_dato = st.date_input("Træningsdato", value=date.today())
    valgt_dato_str = valgt_dato.isoformat()
    ugedag_info = TRAINING_SCHEDULE[valgt_dato.weekday()]
    pas_tekst = "  ·  ".join(ugedag_info["pas"])

    st.markdown(
        f"""
        <div class="agf-schedule">
            <span style="color:#b8c0d4; font-family:'Montserrat',sans-serif; font-weight:700; text-transform:uppercase; font-size:0.75rem; letter-spacing:0.08em;">
                {ugedag_info['dag']} {valgt_dato.strftime('%d/%m/%Y')}
            </span><br>
            <strong>Planlagte pas:</strong> {pas_tekst}
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns([1.05, 1.3], gap="large")

    with col_left:
        st.markdown('<div class="agf-label">DAGENS STATUS</div>', unsafe_allow_html=True)

        if df.empty:
            st.warning("Ingen svar fundet med den nye 5-punkts skabelon endnu.")
        else:
            dagens_raekke = df[df["dato"] == valgt_dato_str]

            if dagens_raekke.empty:
                st.warning(f"Ingen melding modtaget fra {ATHLETE_NAME} for denne dato endnu (deadline kl. 12:00).")
            else:
                row = dagens_raekke.iloc[-1]
                score = float(row["samlet_score"])
                morgen_sc = float(row["morgen_score"])
                status_tekst, fill_class = get_readiness_status(score)
                percentage = int(score * 10)
                deadline_txt = check_deadline_status(str(row["tidspunkt_sendt"]))
                polar_info = get_polar_summary_for_date(polar_df, valgt_dato_str)

                if polar_info is not None:
                    model_note = f"Model A aktiv (80% morgentjek [{morgen_sc}] + 20% Polar [{polar_info['polar_recovery']}])"
                else:
                    model_note = "100% morgentjek (ingen Polar-pas registreret i går)"

                # Paratheds-kort med FIFA 13 restitutionsbar
                st.markdown(
                    f"""
                    <div class="agf-card">
                        <div class="agf-label">SAMLET PARATHEDSSCORE</div>
                        <div style="display:flex; align-items:baseline; justify-content:space-between;">
                            <span style="font-family:'Montserrat',sans-serif; font-size: 2.15rem; font-weight: 800; letter-spacing: -0.02em; color: #ffffff;">
                                {score} <span style="font-family:'Plus Jakarta Sans',sans-serif; font-size: 1rem; font-weight: 500; color: #9ba5be;">/ 10</span>
                            </span>
                            <span style="font-size: 0.9rem; font-weight: 600; color: #ffffff;">{status_tekst}</span>
                        </div>
                        <div class="cylinder-bar-bg">
                            <div class="cylinder-bar-fill {fill_class}" style="width: {percentage}%;"></div>
                        </div>
                        <div style="font-size: 0.76rem; color: #9ba5be; margin-top: 10px;">
                            {deadline_txt}<br>
                            <span style="color:#b8c0d4;">{model_note}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # 5 KPI-kort (3 øverst: Søvn, Søvnkvalitet, Energi | 2 nederst: Muskelømhed, Stress)
                oemhed_val = int(row["oemhed"])
                stress_val = int(row["stress"])
                oemhed_txt = "Friske ben/skuldre" if oemhed_val <= 2 else ("Moderat ømhed" if oemhed_val == 3 else "Tung/øm muskulatur")
                stress_txt = "Roligt overskud" if stress_val <= 2 else ("Middel belastning" if stress_val == 3 else "Højt stressniveau")

                st.markdown(
                    f"""
                    <div class="agf-kpi-grid-3">
                        <div class="agf-kpi">
                            <div class="agf-label">SØVNLÆNGDE</div>
                            <div class="agf-kpi-value">{row['soevn_timer']} <span class="agf-kpi-unit">t</span></div>
                            <div class="agf-kpi-sub">Vægt: 20%</div>
                        </div>
                        <div class="agf-kpi">
                            <div class="agf-label">SØVNKVALITET</div>
                            <div class="agf-kpi-value">{int(row['soevn_kvalitet'])} <span class="agf-kpi-unit">/ 5</span></div>
                            <div class="agf-kpi-sub">5 = bedst (15%)</div>
                        </div>
                        <div class="agf-kpi">
                            <div class="agf-label">ENERGINIVEAU</div>
                            <div class="agf-kpi-value">{int(row['energi'])} <span class="agf-kpi-unit">/ 5</span></div>
                            <div class="agf-kpi-sub">5 = højest (25%)</div>
                        </div>
                    </div>
                    <div class="agf-kpi-grid-2">
                        <div class="agf-kpi">
                            <div class="agf-label">MUSKULÆR ØMHED</div>
                            <div class="agf-kpi-value">{oemhed_val} <span class="agf-kpi-unit">/ 5</span></div>
                            <div class="agf-kpi-sub">{oemhed_txt} · 1 = bedst (25%)</div>
                        </div>
                        <div class="agf-kpi">
                            <div class="agf-label">STRESSNIVEAU</div>
                            <div class="agf-kpi-value">{stress_val} <span class="agf-kpi-unit">/ 5</span></div>
                            <div class="agf-kpi-sub">{stress_txt} · 1 = bedst (15%)</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # Kommentar-kort
                kommentar = str(row["kommentar"]).strip()
                kommentar_indhold = f'"{kommentar}"' if kommentar else "Ingen kommentar tilføjet."
                kommentar_farve = "#ffffff" if kommentar else "#9ba5be"
                st.markdown(
                    f"""
                    <div class="agf-card">
                        <div class="agf-label">ATLET-KOMMENTAR</div>
                        <div style="font-size: 0.95rem; color: {kommentar_farve}; font-style: italic;">
                            {kommentar_indhold}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # Polar Verity Sense kort (Gårsdagens træningsbelastning)
        st.markdown('<div class="agf-label">POLAR VERITY SENSE · SENESTE 24 TIMER</div>', unsafe_allow_html=True)
        polar_card_data = get_polar_summary_for_date(polar_df, valgt_dato_str)

        if "INDSÆT_POLAR_CSV_LINK_HER" in POLAR_CSV_URL:
            st.markdown(
                """
                <div class="agf-card">
                    <div style="font-size: 0.88rem; color: #9ba5be;">
                        Afventer <code>POLAR_CSV_URL</code> fra fanen <strong>Polar_Data</strong>.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif polar_card_data is None:
            st.markdown(
                """
                <div class="agf-card">
                    <div style="font-size: 0.88rem; color: #9ba5be;">
                        Ingen Polar-pas registreret i går (hviledag eller sensor ikke brugt).
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            tot_z = max(1.0, polar_card_data["z1"] + polar_card_data["z2"] + polar_card_data["z3"] + polar_card_data["z4"] + polar_card_data["z5"])
            w1 = round((polar_card_data["z1"] / tot_z) * 100, 1)
            w2 = round((polar_card_data["z2"] / tot_z) * 100, 1)
            w3 = round((polar_card_data["z3"] / tot_z) * 100, 1)
            w4 = round((polar_card_data["z4"] / tot_z) * 100, 1)
            w5 = round((polar_card_data["z5"] / tot_z) * 100, 1)

            st.markdown(
                f"""
                <div class="agf-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <span class="agf-label" style="margin:0;">BELASTNING I GÅR ({polar_card_data['antal_pas']} PAS)</span>
                        <span style="font-size:0.82rem; font-weight:600; color:#ffffff;">Restitutionsscore: {polar_card_data['polar_recovery']} / 10</span>
                    </div>
                    <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap:8px; margin-top:12px;">
                        <div>
                            <div class="agf-kpi-sub">Varighed</div>
                            <div style="font-family:'Montserrat',sans-serif; font-weight:700; font-size:1.1rem;">{polar_card_data['varighed_min']} m</div>
                        </div>
                        <div>
                            <div class="agf-kpi-sub">Gns. puls</div>
                            <div style="font-family:'Montserrat',sans-serif; font-weight:700; font-size:1.1rem;">{polar_card_data['gns_puls']} bpm</div>
                        </div>
                        <div>
                            <div class="agf-kpi-sub">Maks puls</div>
                            <div style="font-family:'Montserrat',sans-serif; font-weight:700; font-size:1.1rem;">{polar_card_data['maks_puls']} bpm</div>
                        </div>
                        <div>
                            <div class="agf-kpi-sub">Energi</div>
                            <div style="font-family:'Montserrat',sans-serif; font-weight:700; font-size:1.1rem;">{polar_card_data['kcal']} kcal</div>
                        </div>
                    </div>
                    <div class="zone-bar">
                        <div style="width:{w1}%; background:#94a3b8;" title="Zone 1"></div>
                        <div style="width:{w2}%; background:#38bdf8;" title="Zone 2"></div>
                        <div style="width:{w3}%; background:#4ade80;" title="Zone 3"></div>
                        <div style="width:{w4}%; background:#facc15;" title="Zone 4"></div>
                        <div style="width:{w5}%; background:#ef4444;" title="Zone 5"></div>
                    </div>
                    <div style="display:flex; justify-content:space-between; font-size:0.72rem; color:#b8c0d4;">
                        <span>Z1: {polar_card_data['z1']}m</span>
                        <span>Z2: {polar_card_data['z2']}m</span>
                        <span>Z3: {polar_card_data['z3']}m</span>
                        <span style="color:#fde047;">Z4: {polar_card_data['z4']}m</span>
                        <span style="color:#f87171;">Z5: {polar_card_data['z5']}m</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with col_right:
        st.markdown('<div class="agf-label">TENDENS · SIDSTE 7 MÅLINGER</div>', unsafe_allow_html=True)

        if df.empty:
            st.info("Ingen historik endnu.")
        else:
            df_hist = df[df["dato"] <= valgt_dato_str].tail(7).copy()

            if df_hist.empty:
                st.info("Ingen målinger på eller før den valgte dato.")
            else:
                df_hist["dato_label"] = pd.to_datetime(df_hist["dato"]).dt.strftime("%d/%m")
                df_hist["energi_10"] = df_hist["energi"].apply(lambda x: scale_1_to_5(x, invert=False))
                df_hist["friskhed_10"] = df_hist["oemhed"].apply(lambda x: scale_1_to_5(x, invert=True))

                fig = go.Figure()

                fig.add_trace(
                    go.Scatter(
                        x=df_hist["dato_label"],
                        y=df_hist["friskhed_10"],
                        mode="lines+markers",
                        name="Muskel-friskhed (omv. ømhed)",
                        line=dict(color="rgba(74, 222, 128, 0.40)", width=1.8),
                        marker=dict(size=5, color="rgba(74, 222, 128, 0.55)"),
                    )
                )
                fig.add_trace(
                    go.Scatter(
                        x=df_hist["dato_label"],
                        y=df_hist["energi_10"],
                        mode="lines+markers",
                        name="Energi (skaleret 1-10)",
                        line=dict(color="rgba(96, 165, 250, 0.40)", width=1.8),
                        marker=dict(size=5, color="rgba(96, 165, 250, 0.55)"),
                    )
                )
                fig.add_trace(
                    go.Scatter(
                        x=df_hist["dato_label"],
                        y=df_hist["soevn_timer"],
                        mode="lines+markers",
                        name="Søvn (timer)",
                        line=dict(color="rgba(184, 192, 212, 0.40)", width=1.6, dash="dot"),
                        marker=dict(size=5, color="rgba(184, 192, 212, 0.55)"),
                    )
                )

                fig.add_trace(
                    go.Scatter(
                        x=df_hist["dato_label"],
                        y=df_hist["samlet_score"],
                        mode="lines+markers",
                        name="Samlet parathed",
                        line=dict(color="#ffffff", width=4),
                        marker=dict(
                            size=10,
                            color="#ffffff",
                            line=dict(width=2, color="#131727"),
                        ),
                    )
                )

                fig.add_hline(
                    y=5.5,
                    line_dash="dash",
                    line_color="rgba(239, 68, 68, 0.45)",
                    annotation_text="OBS-grænse (5.5)",
                    annotation_position="bottom right",
                    annotation_font=dict(color="#f87171", size=11),
                )

                fig.update_layout(
                    font=dict(family="Plus Jakarta Sans, sans-serif", color="#b8c0d4"),
                    paper_bgcolor="rgba(27, 32, 54, 0.88)",
                    plot_bgcolor="rgba(0, 0, 0, 0)",
                    yaxis=dict(
                        range=[0, 10.5],
                        title="Score / Timer",
                        gridcolor="rgba(255, 255, 255, 0.08)",
                        zerolinecolor="rgba(255, 255, 255, 0.12)",
                        tickfont=dict(color="#b8c0d4"),
                    ),
                    xaxis=dict(
                        title="Dato",
                        gridcolor="rgba(255, 255, 255, 0.08)",
                        tickfont=dict(color="#b8c0d4"),
                    ),
                    legend=dict(
                        orientation="h",
                        yanchor="bottom",
                        y=1.03,
                        xanchor="left",
                        x=0,
                        font=dict(color="#ffffff", size=11.5),
                    ),
                    margin=dict(l=16, r=16, t=54, b=16),
                    height=420,
                    hovermode="x unified",
                )

                st.plotly_chart(fig, use_container_width=True)

                with st.expander("Se rå tal for de sidste 7 målinger"):
                    vis_df = df_hist[
                        [
                            "dato",
                            "samlet_score",
                            "soevn_timer",
                            "soevn_kvalitet",
                            "energi",
                            "oemhed",
                            "stress",
                            "kommentar",
                        ]
                    ].rename(
                        columns={
                            "dato": "Dato",
                            "samlet_score": "Parathed",
                            "soevn_timer": "Søvn (t)",
                            "soevn_kvalitet": "Kvalitet (1-5)",
                            "energi": "Energi (1-5)",
                            "oemhed": "Ømhed (1-5)",
                            "stress": "Stress (1-5)",
                            "kommentar": "Kommentar",
                        }
                    )
                    st.dataframe(vis_df, use_container_width=True, hide_index=True)


# ==============================================================================
# SIDE 2: RACE PACING GUIDE (PROCENTBASERET SPLIT-BEREGNER)
# ==============================================================================
else:
    st.markdown('<div class="agf-label">LØBSPLANLÆGNING · WORLD AQUATICS SPLIT-MODEL</div>', unsafe_allow_html=True)
    st.title("Race Pacing Guide")

    col_in1, col_in2, col_in3 = st.columns([1.1, 1.3, 1.0], gap="medium")

    with col_in1:
        bassin = st.radio("Bassinlængde", ["25m Kortbane", "50m Langbane"], horizontal=True)
        is_sc = bassin == "25m Kortbane"

    with col_in2:
        tilgaengelige_loeb = [
            k for k, v in RACE_PROFILES.items()
            if not (v["kortbane_only"] and not is_sc)
        ]
        valgt_loeb = st.selectbox("Distance & Stilart", tilgaengelige_loeb)

    profil = RACE_PROFILES[valgt_loeb]

    with col_in3:
        maal_tid_str = st.text_input(
            "Måltid (f.eks. 0:54.50 eller 1:50.00)",
            value=profil["default_time"],
            key=f"time_{valgt_loeb}",
        )

    try:
        total_sek = parse_swim_time(maal_tid_str)
    except Exception:
        total_sek = 0.0

    if total_sek <= 5.0:
        st.warning("Indtast en gyldig måltid i formatet `SS.xx` (f.eks. `54.50`) eller `M:SS.xx` (f.eks. `1:50.00`).")
        st.stop()

    df_50, df_25 = calculate_race_splits(total_sek, profil["splits_50"], is_sc)

    half_idx = len(df_50) // 2
    first_half_sec = df_50.iloc[:half_idx]["split_sec"].sum()
    second_half_sec = df_50.iloc[half_idx:]["split_sec"].sum()
    diff_sec = round(second_half_sec - first_half_sec, 2)
    diff_sign = "+" if diff_sec >= 0 else ""
    avg_100 = format_swim_time(total_sek / (profil["distance"] / 100.0))

    st.markdown(
        f"""
        <div class="agf-schedule">
            <span style="color:#b8c0d4; font-family:'Montserrat',sans-serif; font-weight:700; text-transform:uppercase; font-size:0.75rem; letter-spacing:0.08em;">
                {valgt_loeb.upper()} · {bassin.upper()}
            </span><br>
            {profil['beskrivelse']}
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="agf-kpi-grid-3">
            <div class="agf-kpi">
                <div class="agf-label">MÅLTID / GNS. 100M</div>
                <div class="agf-kpi-value">{format_swim_time(total_sek)} <span class="agf-kpi-unit">({avg_100}/100m)</span></div>
                <div class="agf-kpi-sub">Samlet sluttid</div>
            </div>
            <div class="agf-kpi">
                <div class="agf-label">1. HALVDEL / 2. HALVDEL</div>
                <div class="agf-kpi-value">{format_swim_time(first_half_sec)} <span class="agf-kpi-unit">/ {format_swim_time(second_half_sec)}</span></div>
                <div class="agf-kpi-sub">Opdeling ved halvvejsmærket</div>
            </div>
            <div class="agf-kpi">
                <div class="agf-label">SPLIT-FORSKEL (2. VS 1. HALVDEL)</div>
                <div class="agf-kpi-value">{diff_sign}{diff_sec:.2f} <span class="agf-kpi-unit">sek</span></div>
                <div class="agf-kpi-sub">Positiv = hurtigere udlæg</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_pace_left, col_pace_right = st.columns([1.15, 1.15], gap="large")

    with col_pace_left:
        st.markdown('<div class="agf-label">50M MELLEMTIDER & AKKUMULEREDE SPLITS</div>', unsafe_allow_html=True)
        st.dataframe(
            df_50[["Distance", "50m Split", "Akkumuleret", "Andel (%)"]],
            use_container_width=True,
            hide_index=True,
        )

        with st.expander("Se 25m mellemtider (inkl. startspring-korrektion)"):
            st.dataframe(
                df_25[["Distance", "25m Split", "Akkumuleret"]],
                use_container_width=True,
                hide_index=True,
            )

    with col_pace_right:
        st.markdown('<div class="agf-label">VISUEL SPLIT-KURVE (50M INTERVAL)</div>', unsafe_allow_html=True)

        fig_pace = go.Figure()
        fig_pace.add_trace(
            go.Scatter(
                x=df_50["Distance"],
                y=df_50["split_sec"],
                mode="lines+markers+text",
                text=df_50["50m Split"],
                textposition="top center",
                textfont=dict(color="#ffffff", size=11.5, family="Montserrat, sans-serif"),
                name="50m split (sek)",
                line=dict(color="#ffffff", width=3.5),
                marker=dict(size=10, color="#ffffff", line=dict(width=2, color="#131727")),
            )
        )

        y_min = max(0, df_50["split_sec"].min() - 1.5)
        y_max = df_50["split_sec"].max() + 1.8

        fig_pace.update_layout(
            font=dict(family="Plus Jakarta Sans, sans-serif", color="#b8c0d4"),
            paper_bgcolor="rgba(27, 32, 54, 0.88)",
            plot_bgcolor="rgba(0, 0, 0, 0)",
            yaxis=dict(
                range=[y_min, y_max],
                title="Sekunder pr. 50m",
                gridcolor="rgba(255, 255, 255, 0.08)",
                tickfont=dict(color="#b8c0d4"),
            ),
            xaxis=dict(
                title="Distance",
                gridcolor="rgba(255, 255, 255, 0.08)",
                tickfont=dict(color="#b8c0d4"),
            ),
            margin=dict(l=16, r=16, t=30, b=16),
            height=360,
            showlegend=False,
        )

        st.plotly_chart(fig_pace, use_container_width=True)
