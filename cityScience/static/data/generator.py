import pandas as pd
import requests
import json
import os
from tqdm import tqdm

API_KEY = "0c08db66c2f348e69c9143232250806"

CSV_FILE = "municipios.csv"
OUTPUT_FILE = "regions.json"


def clamp(value, min_value=0, max_value=10):
    return max(min_value, min(max_value, value))


def score_heat(temp):
    return round(clamp((temp / 40) * 10), 1)


def score_humidity(humidity):
    return round(clamp((humidity / 100) * 10), 1)


def score_wind(kph):
    return round(clamp((kph / 60) * 10), 1)


def score_uv(uv):
    return round(clamp((uv / 12) * 10), 1)


def score_air(pm25):
    return round(clamp(10 - (pm25 / 12)), 1)


def score_comfort(temp, humidity):
    comfort = 10
    comfort -= abs(temp - 24) * 0.25
    comfort -= abs(humidity - 60) * 0.05
    return round(clamp(comfort), 1)


def get_city_weather(city, uf):

    query = f"{city},{uf},Brazil"

    url = (
        "https://api.weatherapi.com/v1/forecast.json"
        f"?key={API_KEY}"
        f"&q={query}"
        "&days=14"
        "&aqi=yes"
        "&alerts=no"
    )

    response = requests.get(url, timeout=30)

    if response.status_code != 200:
        print(f"Erro HTTP {response.status_code}: {city}/{uf}")
        return None

    data = response.json()

    if "location" not in data:
        return None

    location = data["location"]
    forecast_days = data["forecast"]["forecastday"]

    avg_temp = (
        sum(day["day"]["avgtemp_c"] for day in forecast_days)
        / len(forecast_days)
    )

    avg_humidity = (
        sum(day["day"]["avghumidity"] for day in forecast_days)
        / len(forecast_days)
    )

    avg_wind = (
        sum(day["day"]["maxwind_kph"] for day in forecast_days)
        / len(forecast_days)
    )

    avg_uv = (
        sum(day["day"]["uv"] for day in forecast_days)
        / len(forecast_days)
    )

    pm25 = (
        data["current"]
        .get("air_quality", {})
        .get("pm2_5", 0)
    )

    values = {
        "heat": score_heat(avg_temp),
        "humidity": score_humidity(avg_humidity),
        "wind": score_wind(avg_wind),
        "uv": score_uv(avg_uv),
        "air": score_air(pm25),
        "comfort": score_comfort(
            avg_temp,
            avg_humidity
        )
    }

    summary = (
        f"{location['name']}, {location['region']} "
        f"weekly outlook: mean {avg_temp:.1f}°C, "
        f"humidity {avg_humidity:.0f}%, "
        f"air quality {values['air']}/10, "
        f"UV {avg_uv:.1f}, "
        f"comfort {values['comfort']}/10."
    )

    return {
        "lat": location["lat"],
        "lon": location["lon"],
        "region": f"{location['name']}, {location['region']}",
        "summary": summary,
        "values": values
    }


# ==========================
# CARREGA CSV
# ==========================

df = pd.read_csv(
    CSV_FILE,
    sep=";",
    encoding="latin1"
)

# ==========================
# RECUPERA DADOS EXISTENTES
# ==========================

existing_data = []
processed = set()

if os.path.exists(OUTPUT_FILE):

    try:

        with open(
            OUTPUT_FILE,
            "r",
            encoding="utf-8"
        ) as f:

            existing_data = json.load(f)

        for item in existing_data:
            processed.add(
                item["region"].upper()
            )

        print(
            f"Recuperadas {len(existing_data)} cidades."
        )

    except Exception:
        existing_data = []

# ==========================
# PROCESSAMENTO
# ==========================

for _, row in tqdm(
    df.iterrows(),
    total=len(df),
    desc="Processando cidades"
):

    city = str(
        row["MUNICÍPIO - IBGE"]
    ).strip()

    uf = str(
        row["UF"]
    ).strip()

    region_key = f"{city}, {uf}".upper()

    if region_key in processed:
        continue

    try:

        result = get_city_weather(
            city,
            uf
        )

        if result:

            existing_data.append(result)

            processed.add(
                result["region"].upper()
            )

            with open(
                OUTPUT_FILE,
                "w",
                encoding="utf-8"
            ) as f:

                json.dump(
                    existing_data,
                    f,
                    ensure_ascii=False,
                    indent=4
                )

    except Exception as e:

        print(
            f"\nErro em {city}/{uf}: {e}"
        )

print(
    f"\nFinalizado: {len(existing_data)} cidades."
)