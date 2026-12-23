#!/usr/bin/python3
"""NBA E-Paper Display: draw time, weather and NBA scores on a Waveshare 7.5" e-paper.

    ./run.sh             fetch everything and update the screen
    ./run.sh --preview   only write screen.png, don't touch the screen
"""
import datetime
import json
import logging
import os
import random
import signal
import sys
import textwrap
import time
from pathlib import Path
from xml.sax.saxutils import escape

import cairosvg
import requests

HERE = Path(__file__).resolve().parent
WEATHER_CACHE = HERE / "cache_weather.json"
WEATHER_TTL = 60 * 60  # seconds
SCREEN_PNG = HERE / "screen.png"
MAX_GAMES = 4          # the template has room for four
SCREEN_TIMEOUT = 60    # seconds; a healthy refresh takes well under this
MAX_MATCHUP_CHARS = 35  # longer than this runs off the right edge

NBA_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"

SHORT_CITIES = {"San Antonio": "SA", "Golden State": "GS", "Oklahoma City": "OKC"}

# OpenWeatherMap icon code -> file in icons/
ICONS = {
    "01d": "clear_sky_day", "01n": "clearnight",
    "02d": "few_clouds", "02n": "partlycloudynight",
    "03d": "scattered_clouds", "03n": "partlycloudynight",
    "04d": "mostly_cloudy", "04n": "mostly_cloudy_night",
    "09d": "climacell_rain_heavy", "09n": "rain_night_heavy",
    "10d": "climacell_drizzle", "10n": "rain_night_light",
    "11d": "thundershower_rain", "11n": "thundershower_rain",
    "13d": "snow", "13n": "snow",
    "50d": "climacell_fog", "50n": "climacell_fog",
}


def why(error):
    """Describe an error without its URL, which contains the weather API key."""
    response = getattr(error, "response", None)
    status = f" (HTTP {response.status_code})" if response is not None else ""
    return type(error).__name__ + status


# ---------- NBA ----------

def matchup(home, away):
    def full(team):
        city = team.get("location", "")
        return f"{SHORT_CITIES.get(city, city)} {team['name']}".strip()
    text = f"{full(home)} vs {full(away)}"
    if len(text) > MAX_MATCHUP_CHARS:
        text = f"{home['name']} vs {away['name']}"
    return text


def game_lines(event):
    game = event["competitions"][0]
    sides = {c["homeAway"]: c for c in game["competitors"]}
    home, away = sides["home"], sides["away"]
    status = event["status"]["type"]
    if status["state"] == "pre" and status.get("name") == "STATUS_SCHEDULED":
        tipoff = datetime.datetime.strptime(event["date"], "%Y-%m-%dT%H:%MZ")
        tipoff = tipoff.replace(tzinfo=datetime.timezone.utc).astimezone()
        when = tipoff.strftime("%-I:%M %p")
    else:
        when = status["shortDetail"]
    score = f"{home.get('score', 0)} - {away.get('score', 0)}"
    return matchup(home["team"], away["team"]), f"{when} | {score}"


def get_games():
    """Up to four of today's games, picked at random so they all get a turn."""
    try:
        response = requests.get(NBA_URL, timeout=15)
        response.raise_for_status()
        events = response.json()["events"]
        if not events:
            return [("", "NO GAMES TODAY GOOD SIR")]
        return [game_lines(e) for e in random.sample(events, min(MAX_GAMES, len(events)))]
    except (requests.RequestException, ValueError, KeyError, IndexError) as error:
        logging.error("NBA scores failed: %s", why(error))
        return [("", "Scores unavailable")]


# ---------- Weather ----------

def get_weather():
    """Current weather, fetched at most hourly. Falls back to the last good copy."""
    cached = None
    try:
        cached = json.loads(WEATHER_CACHE.read_text())
        if time.time() - WEATHER_CACHE.stat().st_mtime < WEATHER_TTL:
            return cached
    except (OSError, ValueError):
        pass
    try:
        response = requests.get(WEATHER_URL, timeout=15, params={
            "q": os.environ.get("WEATHER_CITY", ""),
            "units": os.environ.get("WEATHER_UNITS", "imperial"),
            "appid": os.environ.get("OPENWEATHERMAP_APIKEY", ""),
        })
        response.raise_for_status()
        fresh = response.json()
        WEATHER_CACHE.write_text(json.dumps(fresh))
        return fresh
    except (requests.RequestException, ValueError) as error:
        logging.error("Weather failed: %s", why(error))
        return cached


def weather_values():
    data = get_weather()
    if not data:
        return {"HIGH_ONE/LOW_ONE": "", "ICON_ONE": "few_clouds",
                "WEATHER_DESC_1": "Weather unavailable", "WEATHER_DESC_2": ""}
    degrees = "°C" if os.environ.get("WEATHER_UNITS") == "metric" else "°F"
    high, low = round(data["main"]["temp_max"]), round(data["main"]["temp_min"])
    lines = textwrap.wrap(data["weather"][0]["description"].title(), 20,
                          max_lines=2, placeholder="...") + ["", ""]
    return {
        "HIGH_ONE/LOW_ONE": f"{high}{degrees}/{low}{degrees}",
        "ICON_ONE": ICONS.get(data["weather"][0]["icon"], "few_clouds"),
        "WEATHER_DESC_1": lines[0], "WEATHER_DESC_2": lines[1],
    }


# ---------- Drawing ----------

def render():
    now = datetime.datetime.now()
    clock = now.strftime("%-I:%M %p")
    values = {
        "TIME_NOW_FONT_SIZE": f"{100 - (len(clock) - 5) * 5}px",  # must precede TIME_NOW
        "TIME_NOW": clock,
        "DAY_NAME": now.strftime("%A"),
        "DAY_ONE": now.strftime("%b %-d, %Y"),
        "ALERT_MESSAGE": "",
        **weather_values(),
    }
    games = get_games() + [("", "")] * MAX_GAMES
    for i in range(MAX_GAMES):
        values[f"CAL_DATETIME_{i + 1}"], values[f"CAL_DESC_{i + 1}"] = games[i]

    svg = (HERE / "template.svg").read_text(encoding="utf-8")
    for key, value in values.items():
        svg = svg.replace(key, escape(value))

    # unsafe=True only lets CairoSVG load our own files from icons/
    cairosvg.svg2png(bytestring=svg.encode(), url=str(HERE / "template.svg"),
                     write_to=str(SCREEN_PNG), dpi=300, unsafe=True,
                     output_width=800, output_height=480)


class ScreenNotResponding(Exception):
    pass


def give_up(signum, frame):
    raise ScreenNotResponding


def show():
    from PIL import Image
    from waveshare_epd import epd7in5_V2 as driver

    # The Waveshare driver waits forever if the panel never answers.
    signal.signal(signal.SIGALRM, give_up)
    signal.alarm(SCREEN_TIMEOUT)
    try:
        epd = driver.EPD()
        if epd.init() == -1:
            raise ScreenNotResponding
        now = datetime.datetime.now()
        if now.hour == 2 and now.minute == 0:
            epd.Clear()  # nightly wipe to prevent ghosting
        image = Image.open(SCREEN_PNG)
        epd.display(epd.getbuffer(image))
        epd.sleep()
    except ScreenNotResponding:
        driver.epdconfig.module_exit()  # cut power to the panel
        sys.exit("The e-paper screen is not responding. Check the ribbon cable, the HAT "
                 "and the power supply.")
    finally:
        signal.alarm(0)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    render()
    logging.info("Drew %s", SCREEN_PNG.name)
    if "--preview" not in sys.argv[1:]:
        show()
        logging.info("Screen updated")


if __name__ == "__main__":
    main()
