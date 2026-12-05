import argparse
import json
import secrets
import sqlite3
import ssl
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

parser = argparse.ArgumentParser(description="WM_Registry")
parser.add_argument("port", type=int)  # 8443
parser.add_argument("--db", default="../wm.db")  # shared with WM_Central
parser.add_argument("--token-minutes", type=int, default=60)
parser.add_argument("--cert", default="cert.pem")
parser.add_argument("--key", default="key.pem")
args = parser.parse_args()


def init_db():
    with sqlite3.connect(args.db) as db:
        db.execute("CREATE TABLE IF NOT EXISTS registry (ws_id TEXT PRIMARY KEY, location TEXT, token TEXT, expires REAL)")
        db.execute("CREATE TABLE IF NOT EXISTS audit (time TEXT, who TEXT, ip TEXT, action TEXT, detail TEXT)")


def audit(who, ip, action, detail):
    try:
        with sqlite3.connect(args.db) as db:
            db.execute("INSERT INTO audit VALUES (?, ?, ?, ?, ?)",
                       (time.strftime("%Y-%m-%d %H:%M:%S"), who, ip, action, detail))
    except:
        print("Couldn't write to the audit table, carrying on anyway")


def find_station(ws_id):
    with sqlite3.connect(args.db) as db:
        return db.execute("SELECT location, token, expires FROM registry WHERE ws_id = ?", (ws_id,)).fetchone()


class Registry(BaseHTTPRequestHandler):
    def log_message(self, format, *log_args):
        pass  # the default apache style line is noise, each handler prints its own line

    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def station_id(self):
        # /stations/WS1 -> WS1
        parts = self.path.strip("/").split("/")
        if len(parts) == 2 and parts[0] == "stations" and parts[1]:
            return parts[1]
        return None

    def check_token(self, ws_id):
        # returns the row if the bearer token matches, otherwise replies 404/401 and returns None
        row = find_station(ws_id)
        if row is None:
            print(f"{self.client_address[0]} asked about {ws_id}, but it isn't registered")
            self.reply(404, {"error": f"WS {ws_id} not registered"})
            return None
        if self.headers.get("Authorization", "") != f"Bearer {row[1]}":
            print(f"{self.client_address[0]} tried {self.command} on {ws_id} with a bad token, nope")
            audit(ws_id, self.client_address[0], "REGISTRY_DENIED", f"{self.command} with wrong token")
            self.reply(401, {"error": "wrong or missing token"})
            return None
        return row

    def do_PUT(self):
        ws_id = self.station_id()
        if ws_id is None:
            self.reply(404, {"error": "use /stations/{id}"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            location = json.loads(self.rfile.read(length))["location"]
        except:
            print(f"{self.client_address[0]} sent a PUT without a proper location, rejected")
            self.reply(400, {"error": 'body must be {"location": "..."}'})
            return
        token = secrets.token_hex(16)
        expires = time.time() + args.token_minutes * 60
        with sqlite3.connect(args.db) as db:
            db.execute("INSERT OR REPLACE INTO registry VALUES (?, ?, ?, ?)", (ws_id, location, token, expires))
        print(f"Registered {ws_id} at {location} (from {self.client_address[0]}), "
              f"token {token[:6]}... good for {args.token_minutes} min")
        audit(ws_id, self.client_address[0], "REGISTER", f"location {location}")
        self.reply(200, {"ws_id": ws_id, "location": location, "token": token,
                         "expires": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(expires))})

    def do_GET(self):
        ws_id = self.station_id()
        if ws_id is None:
            self.reply(404, {"error": "use /stations/{id}"})
            return
        row = self.check_token(ws_id)
        if row is None:
            return
        location, token, expires = row
        print(f"{self.client_address[0]} looked up {ws_id}, all good")
        self.reply(200, {"ws_id": ws_id, "location": location,
                         "expires": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(expires)),
                         "expired": time.time() > expires})

    def do_DELETE(self):
        ws_id = self.station_id()
        if ws_id is None:
            self.reply(404, {"error": "use /stations/{id}"})
            return
        if self.check_token(ws_id) is None:
            return
        with sqlite3.connect(args.db) as db:
            db.execute("DELETE FROM registry WHERE ws_id = ?", (ws_id,))
        print(f"{ws_id} is gone from the registry (asked by {self.client_address[0]})")
        audit(ws_id, self.client_address[0], "DEREGISTER", "")
        self.reply(200, {"ws_id": ws_id, "deregistered": True})


init_db()
server = ThreadingHTTPServer(("0.0.0.0", args.port), Registry)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(args.cert, args.key)
server.socket = context.wrap_socket(server.socket, server_side=True)
print(f"WM_Registry is up on https port {args.port}, tokens last {args.token_minutes} min. Waiting for stations...")
server.serve_forever()
