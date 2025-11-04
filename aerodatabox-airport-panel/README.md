# Airport Control Panel — Streamlit + AeroDataBox (RapidAPI)

A password-protected Streamlit dashboard to search airports and view:
- Airport details (timezone, elevation, region, map)
- Runways
- Latest METAR weather
- Arrivals/Departures in the next 6 hours (UTC)

**Data Source**: AeroDataBox via RapidAPI (requires API key).

## Secrets & Password
Set the following secrets (or environment variables):

```toml
# .streamlit/secrets.toml
APP_PASSWORD = "your_ui_password"           # App UI gate
AERODATABOX_KEY = "your_rapidapi_key"       # RapidAPI key for AeroDataBox
```

## Local Run

```bash
pip install -r requirements.txt
# macOS/Linux
export APP_PASSWORD="your_ui_password"
export AERODATABOX_KEY="your_rapidapi_key"
streamlit run app.py
# Windows (PowerShell)
# $env:APP_PASSWORD="your_ui_password"
# $env:AERODATABOX_KEY="your_rapidapi_key"
```

## Deploy on Streamlit Community Cloud
1. Push this folder to a GitHub repo.
2. In Streamlit Cloud → New app → set **Main file path** to `app.py`.
3. **Advanced settings → Secrets** paste:
   ```
   APP_PASSWORD = "your_ui_password"
   AERODATABOX_KEY = "your_rapidapi_key"
   ```
4. Deploy. The sidebar will show a password field.

## Notes
- This app uses multiple common endpoint variants to be compatible with different RapidAPI plans.
- If your plan doesn't include flights, arrivals/departures may be empty — upgrade the plan or adjust the window.
- METAR availability varies by airport.