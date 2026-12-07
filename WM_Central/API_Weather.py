import sqlite3
import time
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter(prefix="/weather", tags=["weather"])
db_file = "../wm.db"


def init(db):
    global db_file
    db_file = db
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS weather (ws_id TEXT PRIMARY KEY, city TEXT, temp REAL, "
                     "description TEXT, alert INTEGER, error TEXT, updated TEXT, ip TEXT)")


def run(sql, params=()):
    try:
        with sqlite3.connect(db_file) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(row) for row in conn.execute(sql, params).fetchall()]
    except sqlite3.Error as e:
        print(f"couldn't use the weather table: {e}")
        raise HTTPException(500, "database not available")


class Weather(BaseModel):
    city: str
    temp: float | None = None  # none when openweather couldn't be reached
    description: str = ""
    alert: bool = False  # below 0 degrees or rain/snow
    error: str = ""


@router.get("")
def get_weather():
    rows = run("SELECT * FROM weather ORDER BY ws_id")
    for row in rows:
        row["alert"] = bool(row["alert"])
    return rows


@router.put("/{ws_id}")
def put_weather(ws_id: str, weather: Weather, request: Request):
    run("INSERT OR REPLACE INTO weather VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (ws_id, weather.city, weather.temp, weather.description, int(weather.alert), weather.error,
         time.strftime("%Y-%m-%d %H:%M:%S"), request.client.host)) 
    return {"ws_id": ws_id, "saved": True}


@router.delete("/{ws_id}")
def delete_weather(ws_id: str):
    run("DELETE FROM weather WHERE ws_id = ?", (ws_id,))
    print(f"WM_W stopped watching the weather for {ws_id}")
    return {"ws_id": ws_id, "deleted": True}
