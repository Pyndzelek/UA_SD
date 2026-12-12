import sqlite3
import time

DB_FILE = "../wm.db"


def init_db(db_file):
    global DB_FILE
    DB_FILE = db_file
    try:
        with sqlite3.connect(DB_FILE) as db:
            db.execute("CREATE TABLE IF NOT EXISTS registry (ws_id TEXT PRIMARY KEY, location TEXT, token TEXT, expires REAL)")
            db.execute("CREATE TABLE IF NOT EXISTS audit (time TEXT, who TEXT, ip TEXT, action TEXT, detail TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS operators (op_id TEXT PRIMARY KEY, ip TEXT, last_request TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS stations (ws_id TEXT PRIMARY KEY, location TEXT, state TEXT, flow TEXT, "
                       "volume TEXT, operator TEXT, error TEXT, key_active INTEGER, ip TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS central (updated REAL)")  # heartbeat, one row
            db.execute("CREATE TABLE IF NOT EXISTS fo_online (op_id TEXT PRIMARY KEY, ip TEXT, since TEXT)")
            db.execute("DELETE FROM fo_online") 
            print("Database initialized")
    except:
        print("Error initializing database")


def find_registered(ws_id):
    # (location, token, expires) or None
    try:
        with sqlite3.connect(DB_FILE) as db:
            return db.execute("SELECT location, token, expires FROM registry WHERE ws_id = ?", (ws_id,)).fetchone()
    except:
        print("Error reading registry")
        return None


def audit(who, ip, action, detail):
    try:
        with sqlite3.connect(DB_FILE) as db:
            db.execute("INSERT INTO audit VALUES (?, ?, ?, ?, ?)",
                       (time.strftime("%Y-%m-%d %H:%M:%S"), who, ip, action, detail))
    except:
        print("couldn't write to the audit table")


def save_operator(op_id, ip):
    try:
        with sqlite3.connect(DB_FILE) as db:
            db.execute("INSERT OR REPLACE INTO operators VALUES (?, ?, ?)",
                       (op_id, ip, time.strftime("%Y-%m-%d %H:%M:%S")))
    except:
        print("Error saving operator")


def set_operator_online(op_id, ip, online):
    try:
        with sqlite3.connect(DB_FILE) as db:
            if online:
                db.execute("INSERT OR REPLACE INTO fo_online VALUES (?, ?, ?)",
                           (op_id, ip, time.strftime("%Y-%m-%d %H:%M:%S")))
            else:
                db.execute("DELETE FROM fo_online WHERE op_id = ?", (op_id,))
    except:
        print("Error saving operator status")


def load_stations():
    try:
        with sqlite3.connect(DB_FILE) as db:
            return db.execute("SELECT ws_id, location FROM registry").fetchall()
    except:
        print("Error loading stations")
        return []


def load_operators():
    try:
        with sqlite3.connect(DB_FILE) as db:
            return [row[0] for row in db.execute("SELECT op_id FROM operators").fetchall()]
    except:
        print("Error loading operators")
        return []


def save_snapshot(stations, keys):
    rows = []
    for ws_id, info in list(stations.items()):  # the dict can change while we copy it
        rows.append((ws_id, info.get("location"), info.get("state"), info.get("flow"), info.get("volume"),
                     info.get("operator"), info.get("error", ""), 1 if ws_id in keys else 0, info.get("ip")))
    try:
        with sqlite3.connect(DB_FILE) as db:  
            db.execute("DELETE FROM stations")
            db.executemany("INSERT INTO stations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
            db.execute("DELETE FROM central")
            db.execute("INSERT INTO central VALUES (?)", (time.time(),))
        return True
    except:
        return False


def load_weather():
    try:
        with sqlite3.connect(DB_FILE) as db:
            rows = db.execute("SELECT ws_id, city, alert, error, ip FROM weather").fetchall()
        return {ws_id: {"city": city, "alert": bool(alert), "error": error, "ip": ip}
                for ws_id, city, alert, error, ip in rows}
    except:
        return None  # couldn't read it, keep things as they are
