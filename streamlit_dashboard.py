# streamlit_dashboard.py

import streamlit as st
import pandas as pd
import requests
import websocket
import json
import threading
import time

BACKEND = "http://localhost:8000"
WS_URL = "ws://localhost:8000/ws"

st.set_page_config(page_title="Real-Time Air Quality Dashboard", layout="wide")
st.title("🌫️ Real-Time Air Quality Monitoring Dashboard")

# Fetch latest data
@st.cache_data(ttl=10)
def get_latest():
    try:
        r = requests.get(f"{BACKEND}/latest?limit=200")
        return pd.DataFrame(r.json())
    except:
        return pd.DataFrame()

# Placeholders for live metrics and charts
avg_placeholder = st.empty()
worst_placeholder = st.empty()
chart_placeholder = st.empty()
map_placeholder = st.empty()
table_placeholder = st.empty()

# Thread to receive WebSocket updates
def ws_listener():
    def on_message(ws, message):
        obj = json.loads(message)
        if obj.get("type") == "reading":
            new_data = pd.DataFrame([obj["data"]])
            st.session_state["live_data"] = pd.concat(
                [st.session_state.get("live_data", pd.DataFrame()), new_data]
            ).tail(200)

    while True:
        try:
            ws = websocket.WebSocketApp(WS_URL, on_message=on_message)
            ws.run_forever()
        except Exception as e:
            print("WebSocket error:", e)
        time.sleep(3)

# Initialize WebSocket thread
if "ws_started" not in st.session_state:
    threading.Thread(target=ws_listener, daemon=True).start()
    st.session_state.ws_started = True
    st.session_state.live_data = get_latest()

# Function to color-code AQI
def aqi_color(aqi):
    if aqi <= 50:
        return "green"
    elif aqi <= 100:
        return "yellow"
    elif aqi <= 200:
        return "orange"
    else:
        return "red"

# Live update loop
while True:
    df = st.session_state.get("live_data", pd.DataFrame())
    if not df.empty:
        df = df.sort_values("timestamp", ascending=False)
        avg_pm25 = df["pm25"].mean()

        # Most polluted sensor
        worst = df.loc[df["aqi_overall"].idxmax()]
        worst_sensor = worst["sensor_id"]
        worst_aqi = worst["aqi_overall"]

        # Update metrics
        avg_placeholder.metric("Average PM2.5", f"{avg_pm25:.1f} µg/m³")
        worst_placeholder.markdown(
            f"<span style='color:{aqi_color(worst_aqi)}'><b>Most Polluted Sensor:</b> {worst_sensor} — AQI {worst_aqi}</span>",
            unsafe_allow_html=True
        )

        # Line chart for PM2.5 over time
        chart_placeholder.line_chart(df[["pm25"]].iloc[::-1])

        # Map of sensors
        if {"lat", "lon"}.issubset(df.columns):
            map_placeholder.map(df.rename(columns={"lat": "latitude", "lon": "longitude"}))

        # Data table
        table_placeholder.dataframe(df.head(50))
    else:
        st.write("Waiting for data...")

    time.sleep(5)
