import argparse
import secrets
import sqlite3
import time
import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

parser = argparse.ArgumentParser(description="WM_Registry")
parser.add_argument("port", type=int)  # 8443
parser.add_argument("--db", default="../wm.db")  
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


app = FastAPI(title="WM_Registry")
bearer = HTTPBearer(auto_error=False)  


class Station(BaseModel):
    location: str


@app.exception_handler(StarletteHTTPException)  # catches unknown paths
def http_error(request, error):
    return JSONResponse({"error": error.detail}, status_code=error.status_code)


@app.exception_handler(RequestValidationError)
def bad_body(request, error):
    print(f"{request.client.host} sent a PUT without a proper location, rejected")
    return JSONResponse({"error": 'body must be {"location": "..."}'}, status_code=400)


def check_token(ws_id, request, credentials):
    # returns the row if the bearer token matches, otherwise  401
    ip = request.client.host
    row = find_station(ws_id)
    if row is None:
        print(f"{ip} asked about {ws_id}, but it isn't registered")
        raise HTTPException(404, f"WS {ws_id} not registered")
    if credentials is None or credentials.credentials != row[1]:
        print(f"{ip} tried {request.method} on {ws_id} with a bad token, nope")
        audit(ws_id, ip, "REGISTRY_DENIED", f"{request.method} with wrong token")
        raise HTTPException(401, "wrong or missing token")
    return row


def readable(expires):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(expires))


@app.put("/stations/{ws_id}")
def register(ws_id: str, station: Station, request: Request):
    token = secrets.token_hex(16)
    expires = time.time() + args.token_minutes * 60
    with sqlite3.connect(args.db) as db:
        db.execute("INSERT OR REPLACE INTO registry VALUES (?, ?, ?, ?)", (ws_id, station.location, token, expires))
    print(f"Registered {ws_id} at {station.location} (from {request.client.host}), "
          f"token {token[:6]}... good for {args.token_minutes} min")
    audit(ws_id, request.client.host, "REGISTER", f"location {station.location}")
    return {"ws_id": ws_id, "location": station.location, "token": token, "expires": readable(expires)}


@app.get("/stations/{ws_id}")
def look_up(ws_id: str, request: Request, credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    location, token, expires = check_token(ws_id, request, credentials)
    print(f"{request.client.host} looked up {ws_id}, all good")
    return {"ws_id": ws_id, "location": location, "expires": readable(expires), "expired": time.time() > expires}


@app.delete("/stations/{ws_id}")
def deregister(ws_id: str, request: Request, credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    check_token(ws_id, request, credentials)
    with sqlite3.connect(args.db) as db:
        db.execute("DELETE FROM registry WHERE ws_id = ?", (ws_id,))
    print(f"{ws_id} is gone from the registry (asked by {request.client.host})")
    audit(ws_id, request.client.host, "DEREGISTER", "")
    return {"ws_id": ws_id, "deregistered": True}


init_db()
print(f"WM_Registry is up on https port {args.port}, tokens last {args.token_minutes} min. Waiting for stations...")
# uvicorn does the tls itself with the self-signed cert
uvicorn.run(app, host="0.0.0.0", port=args.port, ssl_certfile=args.cert, ssl_keyfile=args.key, log_level="warning")
