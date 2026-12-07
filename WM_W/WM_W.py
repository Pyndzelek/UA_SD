import argparse
import json
import os
import threading
import urllib.error
import urllib.parse
import urllib.request

parser = argparse.ArgumentParser(description="WM_W - weather control office")
parser.add_argument("api_central")  
parser.add_argument("--key", default=os.environ.get("OPENWEATHER_KEY", ""))  
parser.add_argument("--cities", default="cities.txt")  # one "WS1 Alicante" per line
parser.add_argument("--openweather", default="https://api.openweathermap.org")
args = parser.parse_args()

BAD_WEATHER = ("Rain", "Drizzle", "Thunderstorm", "Snow")
NO_CONNECTION = "Unable to access the weather. Connection to OpenWeather not available."

cities = {}  # ws_id -> city
last = {}  # ws_id -> what we printed last time, so we only print changes
alerts = {}  # ws_id -> last known alert, kept while openweather can't be asked
api_ok = True
lock = threading.Lock()


def load_cities():
    try:
        with open(args.cities) as f:
            for line in f:
                parts = line.split(maxsplit=1)  # the city can have spaces eg WS3 Nowy Targ
                if len(parts) == 2:
                    cities[parts[0]] = parts[1].strip()
    except FileNotFoundError:
        print(f"no {args.cities} yet, add stations from the menu")


def save_cities():
    with open(args.cities, "w") as f:
        for ws_id, city in cities.items():
            f.write(f"{ws_id} {city}\n")


def ask_openweather(city):
    query = urllib.parse.urlencode({"q": city, "appid": args.key, "units": "metric"})
    try:
        with urllib.request.urlopen(f"{args.openweather}/data/2.5/weather?{query}", timeout=3) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as error:  # openweather answered, but with an error
        if error.code == 401:
            return None, "", None, "invalid API key"
        if error.code == 404:
            return None, "", None, f"city {city} not found"
        return None, "", None, f"OpenWeather error {error.code}"
    except (OSError, ValueError):
        return None, "", None, NO_CONNECTION
    temp = data["main"]["temp"]
    main = data["weather"][0]["main"]
    alert = temp < 0 or main in BAD_WEATHER  # freezing or wet, no watering
    return temp, data["weather"][0]["description"], alert, ""     # returns (temp, description, alert, error)


def call_api(method, ws_id, body=None):
    global api_ok
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(f"{args.api_central}/weather/{ws_id}", data=data, method=method)
    request.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(request, timeout=3).close()
        ok = True
    except (OSError, ValueError):
        ok = False
    if ok != api_ok:  # only say it when it changes
        print("API_Central is back, weather is getting through again" if ok else "API_Central not reachable")
        api_ok = ok


def check_weather():
    with lock:
        stations = list(cities.items())
    for ws_id, city in stations:
        temp, description, alert, error = ask_openweather(city)
        if alert is None:  # we don't know the weather, so don't change the alert
            alert = alerts.get(ws_id, False)
        alerts[ws_id] = alert
        call_api("PUT", ws_id, {"city": city, "temp": temp, "description": description, "alert": alert, "error": error})

        now = (city, alert, error)
        if last.get(ws_id) != now:
            if error:
                print(f"{ws_id} ({city}): {error}")
            elif alert:
                print(f"{ws_id} ({city}): {temp:.1f} C, {description}. ALERT, no watering there")
            else:
                print(f"{ws_id} ({city}): {temp:.1f} C, {description}. fine for watering")
            last[ws_id] = now
    timer = threading.Timer(4, check_weather) # every 4 seconds refresh
    timer.daemon = True
    timer.start()


def menu():
    while True:
        print("\n1 show cities   2 set the city of a WS   3 remove a WS   4 change API key")
        try:
            choice = input().strip()
        except EOFError:  
            return
        if choice == "1":
            for ws_id, city in cities.items():
                print(f"{ws_id:6} {city}")
        elif choice == "2":
            ws_id = input("WS id: ").strip()
            city = input("city: ").strip()
            if ws_id and city:
                with lock:
                    cities[ws_id] = city
                    save_cities()
                print(f"{ws_id} is now in {city}, you'll see it on the next check")
        elif choice == "3":
            ws_id = input("WS id: ").strip()
            with lock:
                removed = cities.pop(ws_id, None)
                save_cities()
            if removed:
                last.pop(ws_id, None)
                alerts.pop(ws_id, None)
                call_api("DELETE", ws_id)
                print(f"not watching {ws_id} anymore")
            else:
                print(f"{ws_id} isn't in the list")
        elif choice == "4":
            args.key = input("new API key: ").strip()
            print("using the new key from the next check")


load_cities()
if not args.key:
    print("no OpenWeather key, set OPENWEATHER_KEY in .env or use option 4")
print(f"WM_W watching {len(cities)} stations, sending to {args.api_central}")
check_weather()
menu()
threading.Event().wait()  # keep checking even without a menu
