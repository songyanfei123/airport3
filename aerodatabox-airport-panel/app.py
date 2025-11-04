import os
import time
from datetime import datetime, timedelta, timezone
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Airport Control Panel — AeroDataBox", page_icon="✈️", layout="wide")

# ---------------- Password Gate ----------------
def check_password():
    """Sidebar password gate. Configure APP_PASSWORD in Streamlit Secrets or env var."""
    secret_pw = st.secrets.get("APP_PASSWORD", os.environ.get("APP_PASSWORD", ""))
    if not secret_pw:
        with st.sidebar:
            st.warning("No UI password configured. Set **APP_PASSWORD** in Secrets to enable protection.")
        return True  # allow if not configured

    if st.session_state.get("pw_ok"):
        return True

    with st.sidebar:
        st.header("🔐 Sign in")
        pw = st.text_input("Password", type="password")
        if st.button("Enter", use_container_width=True):
            if pw == secret_pw:
                st.session_state["pw_ok"] = True
                st.experimental_rerun()
            else:
                st.error("Wrong password.")
    return False

if not check_password():
    st.stop()

# ---------------- API Setup ----------------
AERODATABOX_HOST = "aerodatabox.p.rapidapi.com"
API_KEY = st.secrets.get("AERODATABOX_KEY", os.environ.get("AERODATABOX_KEY", ""))

def api_headers():
    return {
        "x-rapidapi-host": AERODATABOX_HOST,
        "x-rapidapi-key": API_KEY
    }

if not API_KEY:
    st.error("Missing API key. Add **AERODATABOX_KEY** to Streamlit Secrets (or environment).")
    st.stop()

def get_json(url, params=None, timeout=25):
    try:
        r = requests.get(url, headers=api_headers(), params=params, timeout=timeout)
        if r.status_code != 200:
            return {"_error": f"HTTP {r.status_code}: {r.text[:400]}"}
        return r.json()
    except Exception as e:
        return {"_error": str(e)}

# ---------------- Sidebar Controls ----------------
with st.sidebar:
    st.header("🔎 Search")
    mode = st.radio("Search by", ["City / Term", "IATA / ICAO"], horizontal=True)
    q = st.text_input("Keyword", value="Seoul" if mode == "City / Term" else "ICN")
    st.caption("Data: AeroDataBox via RapidAPI")

st.title("✈️ Airport Control Panel")
st.caption("Source: **AeroDataBox** (RapidAPI). Features: airport details, runways, METAR weather, arrivals & departures.")

# ---------------- Search Airports ----------------
def search_airports(term: str):
    # AeroDataBox: /airports/search/term/{term}
    url = f"https://{AERODATABOX_HOST}/airports/search/term/{term}"
    js = get_json(url)
    if "_error" in js:
        st.error(f"Search failed: {js['_error']}")
        return []
    # API returns list under "items" or a list directly depending on endpoint version
    items = js.get("items", js if isinstance(js, list) else [])
    return items

def get_airport_info_by_icao(icao: str):
    # Prefer detailed endpoint; try a few common variants
    for path in [
        f"/airports/icao/{icao}/information",
        f"/airports/icao/{icao}",
    ]:
        url = f"https://{AERODATABOX_HOST}{path}"
        js = get_json(url)
        if js and "_error" not in js:
            return js
    return {"_error": "No airport info found."}

def get_runways_by_icao(icao: str):
    for path in [
        f"/airports/icao/{icao}/runways",
        f"/airports/icao/{icao}/runways/full"
    ]:
        url = f"https://{AERODATABOX_HOST}{path}"
        js = get_json(url)
        if js and "_error" not in js:
            # normalize to list
            if isinstance(js, dict) and "runways" in js:
                return js["runways"]
            return js if isinstance(js, list) else []
    return []

def get_metar_latest(icao: str):
    for path in [
        f"/airports/icao/{icao}/metar/latest",
        f"/airports/icao/{icao}/weather"
    ]:
        url = f"https://{AERODATABOX_HOST}{path}"
        js = get_json(url)
        if js and "_error" not in js:
            return js
    return {}

def get_flights_window(icao: str, hours_ahead: int = 6):
    # AeroDataBox flights endpoint often looks like:
    # /flights/airports/icao/{icao}/{from}/{to}
    # We'll fetch a small time window in UTC.
    now = datetime.now(timezone.utc)
    start = now.strftime("%Y-%m-%dT%H:%M")
    end = (now + timedelta(hours=hours_ahead)).strftime("%Y-%m-%dT%H:%M")
    url = f"https://{AERODATABOX_HOST}/flights/airports/icao/{icao}/{start}/{end}"
    params = {"withLeg": "true", "direction": "Both"}  # Some versions support direction=Arrivals/Departures/Both
    js = get_json(url, params=params)
    if js and "_error" not in js:
        return js
    # Fallback: try separate arrivals/departures if available
    arr = get_json(f"https://{AERODATABOX_HOST}/flights/airports/icao/{icao}/{start}/{end}", params={"direction":"Arrivals"})
    dep = get_json(f"https://{AERODATABOX_HOST}/flights/airports/icao/{icao}/{start}/{end}", params={"direction":"Departures"})
    return {"arrivals": arr if "_error" not in arr else {}, "departures": dep if "_error" not in dep else {}}

# Execute search
if mode == "City / Term":
    results = search_airports(q.strip())
else:
    # If user typed code, still use search to resolve
    results = search_airports(q.strip())

if not results:
    st.warning("No airports found. Try another keyword (city, IATA, ICAO, airport name).")
    st.stop()

# Build options to choose
def fmt_item(it):
    name = it.get("name") or it.get("fullName") or "Unknown"
    icao = it.get("icao") or it.get("icaoCode") or ""
    iata = it.get("iata") or it.get("iataCode") or ""
    city = it.get("municipalityName") or it.get("city") or ""
    country = it.get("country",{}).get("name") if isinstance(it.get("country"), dict) else (it.get("countryName") or it.get("country") or "")
    return f"{name} — {city}, {country}  ({iata or '—'}/{icao or '—'})"

opt_labels = [fmt_item(x) for x in results]
sel = st.selectbox("Choose an airport", options=opt_labels, index=0)
sel_idx = opt_labels.index(sel)
airport = results[sel_idx]

icao = airport.get("icao") or airport.get("icaoCode") or ""
iata = airport.get("iata") or airport.get("iataCode") or ""
name = airport.get("name") or airport.get("fullName") or "Unknown"
city = airport.get("municipalityName") or airport.get("city") or ""
country = airport.get("country",{}).get("name") if isinstance(airport.get("country"), dict) else (airport.get("countryName") or airport.get("country") or "")

st.markdown(f"## {name}")
st.caption(f"{city}, {country} • IATA: {iata or '—'} • ICAO: {icao or '—'}")

cols_top = st.columns(3)
with cols_top[0]:
    st.subheader("ℹ️ Airport Details")
    info = get_airport_info_by_icao(icao) if icao else {}
    if info and "_error" not in info:
        # Normalize common fields
        tz = info.get("timezone", info.get("timeZone"))
        elev = info.get("elevationFeet") or info.get("elevation") or info.get("elevationFt")
        r = info.get("region", {})
        st.write(f"**Timezone:** {tz or '—'}")
        st.write(f"**Elevation:** {elev or '—'} ft")
        st.write(f"**Region:** {r.get('name','—') if isinstance(r, dict) else r or '—'}")
        if info.get("location"):
            lat = info["location"].get("lat")
            lon = info["location"].get("lon")
            if lat and lon:
                st.map(pd.DataFrame([{'lat': lat, 'lon': lon}]), use_container_width=True)
    else:
        st.info("No detailed airport info available.")

with cols_top[1]:
    st.subheader("🛣️ Runways")
    rws = get_runways_by_icao(icao) if icao else []
    if rws:
        rows = []
        for rw in rws:
            rows.append({
                "Name": rw.get("name") or rw.get("ident"),
                "Length (m/ft)": f"{rw.get('lengthMeters') or '—'} / {rw.get('lengthFeet') or '—'}",
                "Width (m/ft)": f"{rw.get('widthMeters') or '—'} / {rw.get('widthFeet') or '—'}",
                "Surface": rw.get("surface") or rw.get("surfaceType") or '—',
                "Lighted": rw.get("lighted", rw.get("isLighted", '—'))
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
    else:
        st.info("Runway data not available.")

with cols_top[2]:
    st.subheader("🌤️ METAR (Latest)")
    metar = get_metar_latest(icao) if icao else {}
    if metar and "_error" not in metar:
        # Show raw METAR string if available
        raw = metar.get("raw") or metar.get("rawText") or metar.get("metar") or ""
        if raw:
            st.code(raw, language="text")
        # Commonly parsed fields
        obs_time = metar.get("observed") or metar.get("timestamp")
        vis = metar.get("visibility",{}).get("meters") if isinstance(metar.get("visibility"), dict) else metar.get("visibility")
        temp = metar.get("temperature",{}).get("celsius") if isinstance(metar.get("temperature"), dict) else metar.get("temperature")
        wind = metar.get("wind",{})
        wind_dir = wind.get("direction") if isinstance(wind, dict) else None
        wind_spd = wind.get("speedKts") or wind.get("speedKph") or wind.get("speedMps") if isinstance(wind, dict) else None
        if any([obs_time, vis, temp, wind_dir, wind_spd]):
            st.write(f"**Observed:** {obs_time or '—'}")
            st.write(f"**Temp:** {temp} °C" if temp is not None else "**Temp:** —")
            st.write(f"**Visibility:** {vis} m" if vis is not None else "**Visibility:** —")
            st.write(f"**Wind:** {wind_dir or '—'}° @ {wind_spd or '—'}")
    else:
        st.info("No METAR weather available.")

st.subheader("🛬 Arrivals / 🛫 Departures (next 6 hours, UTC)")
flights = get_flights_window(icao) if icao else {}
def normalize_flights(block):
    if not block:
        return pd.DataFrame()
    # API often returns {'arrivals': [...], 'departures': [...]}, or list of flights with 'movement': {'direction': ...}
    flights_list = []
    if isinstance(block, dict) and any(k in block for k in ("arrivals","departures")):
        for d in ("arrivals","departures"):
            for f in block.get(d, []) or []:
                f["__direction"] = d
                flights_list.append(f)
    elif isinstance(block, list):
        flights_list = block
    else:
        flights_list = []

    rows = []
    for f in flights_list:
        mv = f.get("movement", {})
        dirn = f.get("__direction") or mv.get("direction")
        status = f.get("status") or f.get("statusText")
        airline = (f.get("airline") or {}).get("name") if isinstance(f.get("airline"), dict) else f.get("airline")
        flight = (f.get("number") or f.get("iata") or f.get("icao") or f.get("callsign") or "")
        origin = mv.get("airport",{}).get("name") if isinstance(mv.get("airport"), dict) else None
        sched = mv.get("scheduledTimeLocal") or mv.get("scheduledTimeUtc") or mv.get("scheduledTime")
        actual = mv.get("actualTimeLocal") or mv.get("actualTimeUtc") or mv.get("actualTime")
        rows.append({
            "Dir": "ARR" if str(dirn).lower().startswith("arr") else "DEP",
            "Flight": flight,
            "Airline": airline,
            "From/To": origin or mv.get("airport",{}).get("icao") or mv.get("airport",{}).get("iata") or '—',
            "Scheduled": sched or '—',
            "Actual": actual or '—',
            "Status": status or '—'
        })
    return pd.DataFrame(rows)

df_f = normalize_flights(flights)
if df_f.empty:
    st.info("No flight data found for the chosen time window or plan. Try a hub airport or adjust window in code.")
else:
    st.dataframe(df_f, use_container_width=True)

st.caption("Note: Some endpoints and fields vary by plan; the app tries multiple common variants and shows what is available.")