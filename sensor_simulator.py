# sensor_simulator.py

import time, uuid, random, json, requests
from datetime import datetime, timezone

NUM_SENSORS = 10
INTERVAL = 5
COLLECTOR_URL = "http://localhost:8000/ingest"

LAT_MIN, LAT_MAX = 12.90, 13.10
LON_MIN, LON_MAX = 77.50, 77.80


def generate_reading(sensor_id):
    t = datetime.now().hour
    rush_hour = 1.3 if (7 <= t <= 10 or 18 <= t <= 21) else 1.0

    pm25 = max(2, random.gauss(25 * rush_hour, 8))
    pm10 = max(5, random.gauss(50 * rush_hour, 15))
    no2 = max(1, random.gauss(30 * rush_hour, 7))
    co = max(0.1, random.gauss(0.7 * rush_hour, 0.2))
    temp = random.gauss(28, 3)
    humidity = random.uniform(40, 80)

    return {
        "sensor_id": sensor_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pm25": round(pm25, 2),
        "pm10": round(pm10, 2),
        "no2": round(no2, 2),
        "co": round(co, 2),
        "temp": round(temp, 1),
        "humidity": round(humidity, 1),
    }


def main():
    sensors = [
        {"id": str(uuid.uuid4()),
         "lat": round(random.uniform(LAT_MIN, LAT_MAX), 6),
         "lon": round(random.uniform(LON_MIN, LON_MAX), 6)}
        for _ in range(NUM_SENSORS)
    ]

    print(f"Simulating {NUM_SENSORS} sensors → {COLLECTOR_URL}")

    while True:
        for s in sensors:
            reading = generate_reading(s["id"])
            payload = {"meta": {"lat": s["lat"], "lon": s["lon"]}, "reading": reading}
            try:
                requests.post(COLLECTOR_URL, json=payload, timeout=2)
            except Exception as e:
                print("Error posting:", e)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
