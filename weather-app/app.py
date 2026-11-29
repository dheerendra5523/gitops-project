import os
from flask import Flask, render_template_string, request
import requests

app = Flask(__name__)
LAMBDA_URL = os.environ.get("LAMBDA_URL", "")

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>K8s Weather Forecast</title>
    <style>
        body { font-family: system-ui, sans-serif; max-width: 600px; margin: 40px auto; padding: 20px; background: #0f172a; color: #f8fafc; }
        .card { background: #1e293b; padding: 20px; border-radius: 12px; margin-top: 20px; }
        input { padding: 10px; border-radius: 6px; border: none; width: 70%; font-size: 16px; }
        button { padding: 10px 16px; border-radius: 6px; border: none; background: #38bdf8; color: #0f172a; font-weight: bold; cursor: pointer; }
        .day { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #334155; }
    </style>
</head>
<body>
    <h2>Weather Forecast (Running on k3s)</h2>
    <form method="GET">
        <input type="text" name="city" placeholder="Enter city (e.g., Kareli, Delhi)" value="{{ city }}" required>
        <button type="submit">Check</button>
    </form>

    {% if error %}
        <div class="card" style="color: #f87171;">{{ error }}</div>
    {% elif weather %}
        <div class="card">
            <h3>{{ weather.location }}</h3>
            <p style="font-size: 28px; margin: 10px 0;">{{ weather.temp }}°C <span style="font-size: 16px; color: #94a3b8;">(Wind: {{ weather.wind }} km/h)</span></p>
            <h4>5-Day Forecast</h4>
            {% for day in weather.daily %}
                <div class="day">
                    <span>{{ day.date }}</span>
                    <span>Min: {{ day.min }}°C / Max: {{ day.max }}°C</span>
                </div>
            {% endfor %}
        </div>
    {% endif %}
</body>
</html>
"""

@app.route("/")
def index():
    city = request.args.get("city", "Kareli")
    weather_data, error = None, None

    try:
        geo_url = "https://" + "geocoding-api." + "open-meteo.com" + "/v1/search"
        geo_resp = requests.get(
            geo_url,
            params={"name": city, "count": 1, "countryCode": "IN"},
            timeout=5
        )
        geo_resp.raise_for_status()
        results = geo_resp.json().get("results")

        if not results:
            geo_resp = requests.get(
                geo_url,
                params={"name": city, "count": 1},
                timeout=5
            )
            geo_resp.raise_for_status()
            results = geo_resp.json().get("results")

        if not results:
            error = f"Could not find location: {city}"
        else:
            loc = next(iter(results))
            forecast_url = "https://" + "api." + "open-meteo.com" + "/v1/forecast"
            w_resp = requests.get(
                forecast_url,
                params={
                    "latitude": loc["latitude"],
                    "longitude": loc["longitude"],
                    "current_weather": "true",
                    "daily": "temperature_2m_max,temperature_2m_min",
                    "forecast_days": 5,
                    "timezone": "auto"
                },
                timeout=5
            )
            w_resp.raise_for_status()
            w_res = w_resp.json()

            daily = [
                {"date": d, "min": mn, "max": mx}
                for d, mn, mx in zip(
                    w_res["daily"]["time"],
                    w_res["daily"]["temperature_2m_min"],
                    w_res["daily"]["temperature_2m_max"],
                )
            ]
            weather_data = {
                "location": f"{loc['name']}, {loc.get('country', '')}",
                "temp": w_res["current_weather"]["temperature"],
                "wind": w_res["current_weather"]["windspeed"],
                "daily": daily,
            }

            if LAMBDA_URL:
                try:
                    requests.post(
                        LAMBDA_URL,
                        json={
                            "city": weather_data["location"],
                            "temp": weather_data["temp"],
                            "wind": weather_data["wind"],
                        },
                        timeout=3,
                    )
                except Exception:
                    pass
    except Exception as e:
        error = f"Error fetching weather data: {str(e)}"

    return render_template_string(HTML_TEMPLATE, city=city, weather=weather_data, error=error)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
