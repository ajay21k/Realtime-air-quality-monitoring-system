# collector_server.py

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
import uvicorn
import asyncio
import sqlite3
from datetime import datetime
import json
from typing import List

DB_FILE = "aq_readings.db"
app = FastAPI()
clients: List[WebSocket] = []


# ---------- DATABASE SETUP ----------
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sensor_id TEXT,
            ts TEXT,
            lat REAL,
            lon REAL,
            pm25 REAL,
            pm10 REAL,
            no2 REAL,
            co REAL,
            temp REAL,
            humidity REAL,
            aqi_pm25 INTEGER,
            aqi_overall INTEGER
        )
    """)
    conn.commit()
    conn.close()


def insert_reading(data):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        INSERT INTO readings (sensor_id, ts, lat, lon, pm25, pm10, no2, co, temp, humidity, aqi_pm25, aqi_overall)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data['sensor_id'], data['timestamp'], data['lat'], data['lon'],
        data['pm25'], data['pm10'], data['no2'], data['co'],
        data['temp'], data['humidity'], data['aqi_pm25'], data['aqi_overall']
    ))
    conn.commit()
    conn.close()


# ---------- AQI CALCULATION ----------
def aqi_from_pm25(conc):
    """Basic AQI computation for PM2.5"""
    bp = [
        (0.0, 12.0, 0, 50),
        (12.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 150.4, 151, 200),
        (150.5, 250.4, 201, 300),
        (250.5, 350.4, 301, 400),
        (350.5, 500.4, 401, 500)
    ]
    for (Clow, Chigh, Ilow, Ihigh) in bp:
        if Clow <= conc <= Chigh:
            aqi = ((Ihigh - Ilow) / (Chigh - Clow)) * (conc - Clow) + Ilow
            return round(aqi)
    return 500


# ---------- API ENDPOINTS ----------
@app.post("/ingest")
async def ingest(req: Request):
    """Receive simulated sensor data"""
    payload = await req.json()
    meta = payload.get("meta", {})
    reading = payload.get("reading", {})

    data = {
        "sensor_id": reading.get("sensor_id"),
        "timestamp": reading.get("timestamp"),
        "lat": meta.get("lat"),
        "lon": meta.get("lon"),
        "pm25": reading.get("pm25"),
        "pm10": reading.get("pm10"),
        "no2": reading.get("no2"),
        "co": reading.get("co"),
        "temp": reading.get("temp"),
        "humidity": reading.get("humidity"),
    }

    data["aqi_pm25"] = aqi_from_pm25(data["pm25"])
    data["aqi_overall"] = data["aqi_pm25"]

    insert_reading(data)
    await broadcast(json.dumps({"type": "reading", "data": data}))
    return {"status": "ok"}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """WebSocket for dashboard updates"""
    await ws.accept()
    clients.append(ws)
    try:
        while True:
            await asyncio.sleep(10)
    except WebSocketDisconnect:
        clients.remove(ws)


async def broadcast(message: str):
    remove = []
    for c in clients:
        try:
            await c.send_text(message)
        except Exception:
            remove.append(c)
    for r in remove:
        clients.remove(r)


@app.get("/latest")
def latest(limit: int = 100):
    """Return recent readings"""
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        SELECT sensor_id, ts, lat, lon, pm25, pm10, no2, co, temp, humidity, aqi_overall
        FROM readings ORDER BY id DESC LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()

    cols = ["sensor_id", "timestamp", "lat", "lon", "pm25", "pm10",
            "no2", "co", "temp", "humidity", "aqi_overall"]
    return [dict(zip(cols, r)) for r in rows]


if __name__ == "__main__":
    init_db()
    uvicorn.run(app, host="0.0.0.0", port=8000)
