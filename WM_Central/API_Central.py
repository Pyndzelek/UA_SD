import argparse
import sqlite3
import time
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import API_Weather

parser = argparse.ArgumentParser(description="API_Central")
parser.add_argument("port", type=int)  # 8080
parser.add_argument("--db", default="../wm.db")  
args = parser.parse_args()

CENTRAL_TIMEOUT = 3 


def query(sql, params=()):
    # rows as dicts and missing table just means no rows
    try:
        with sqlite3.connect(args.db) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(sql, params).fetchall()]
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return []
        raise


def read(sql, params=()):
    try:
        return query(sql, params)
    except sqlite3.Error as e:
        print(f"couldn't read the db: {e}")
        raise HTTPException(500, "database not available")



app = FastAPI(title="API_Central")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])



@app.get("/stations")
def get_stations():
    # every registered station, with what central last saw of it
    rows = read("SELECT r.ws_id, r.location, r.token, r.expires, s.state, s.flow, s.volume, s.operator, "
                "s.error, s.key_active, s.ip FROM registry r LEFT JOIN stations s ON r.ws_id = s.ws_id "
                "ORDER BY r.ws_id")
    for row in rows:
        row["token"] = row["token"]
        row["expired"] = row["expires"] is not None and time.time() > row["expires"]
        row["expires"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(row["expires"])) if row["expires"] else ""
        row["state"] = row["state"] or "DISCONNECTED"  # registered but central hasn't seen it yet
        row["key_active"] = bool(row["key_active"])
    return rows


@app.get("/waterings")
def get_waterings():
    active = read("SELECT ws_id, location, operator, flow, volume FROM stations WHERE state = 'WATERING'")
    history = read("SELECT * FROM audit WHERE action IN ('WATERING_START', 'WATERING_DONE', 'WATERING_DENIED', "
                   "'FO_DENIED', 'LEAK') ORDER BY rowid DESC LIMIT 50")
    return {"active": active, "history": history}


@app.get("/operators")
def get_operators():
    return read("SELECT o.op_id, COALESCE(f.ip, o.ip) AS ip, o.last_request, f.op_id IS NOT NULL AS connected, f.since "
                "FROM operators o LEFT JOIN fo_online f ON f.op_id = o.op_id "
                "ORDER BY connected DESC, o.last_request DESC")


@app.get("/audit")
def get_audit(limit: int = 100):
    return read("SELECT * FROM audit ORDER BY rowid DESC LIMIT ?", (limit,))


@app.get("/central")
def get_central():
    rows = read("SELECT updated FROM central")
    if not rows:
        return {"alive": False, "age": None, "message": "WM_Central not responding"}
    age = round(time.time() - rows[0]["updated"], 1)
    alive = age < CENTRAL_TIMEOUT
    return {"alive": alive, "age": age, "message": "" if alive else "WM_Central not responding"}


API_Weather.init(args.db)
app.include_router(API_Weather.router)  

print(f"API_Central on port {args.port}, reading {args.db}, try it at /docs")
uvicorn.run(app, host="0.0.0.0", port=args.port, log_level="warning")
