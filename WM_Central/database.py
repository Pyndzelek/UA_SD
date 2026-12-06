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
