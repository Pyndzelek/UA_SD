import argparse
import socket
import ssl
import threading
from cryptography.fernet import Fernet
from protocol import recv_message, send_message
from database import init_db, load_stations, load_operators, save_operator, set_operator_online, find_registered, audit, save_snapshot, load_weather
from kafka import KafkaConsumer, KafkaProducer

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import sys
import time
from collections import deque

logs = deque(maxlen=2000)


class Tee:
    def __init__(self, real):
        self.real = real

    def write(self, text):
        self.real.write(text)
        if text.strip():
            logs.append(time.strftime("%H:%M:%S ") + text.rstrip())

    def flush(self):
        self.real.flush()


sys.stdout = Tee(sys.stdout)

parser = argparse.ArgumentParser(description="WM_Central")
parser.add_argument("port", type=int) 
parser.add_argument("kafka")  # localhost:9092
parser.add_argument("--panel-port", type=int, default=8000)
parser.add_argument("--db", default="../wm.db")  # shared with WM_Registry
parser.add_argument("--cert", default="cert.pem")
parser.add_argument("--key", default="key.pem")
args = parser.parse_args()

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("0.0.0.0", args.port))
server.listen()
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain(args.cert, args.key)
print(f"WM_Central listening on port {args.port} (tls)")

stations = {}
pending = {}
keys = {}  # ws_id token key, only in memory and new on every auth
weather_blocked = set()  # stations we put out of service because of the weather, only these get activated again
weather_errors = {}  # ws_id -> last weather error we printed
operators = {}
producer = KafkaProducer(bootstrap_servers=args.kafka)


def send_to_operator(operator_id, ws_id, status, detail):
    producer.send("fo-replies", f"{operator_id}#{status}#{ws_id}: {detail}".encode())
    producer.flush()


def print_stations():
    print("--- stations ---")
    for ws_id, info in stations.items():
        print(f"{ws_id:6} {info['location']:10} {info['state']}")

init_db(args.db)
for ws_id, location in load_stations():
    stations[ws_id] = {"location": location, "state": "DISCONNECTED"}
registered_operators = load_operators()
print_stations()
print(f"Registered operators: {', '.join(registered_operators)}")


def check_auth(ws_id, token):
    # returns None if ok, otherwise the reason
    row = find_registered(ws_id)
    if row is None:
        return "not registered"
    if token != row[1]:
        return "wrong token"
    if time.time() > row[2]:
        return "token expired"
    if ws_id in keys:  # a live session holds a key, a revoked or lost one doesn't
        return "already connected"
    return None


def unknown(ws_id, ip, bad):
    # only print and audit when it changes, not on every poll
    error = f"Unable to connect to WS {ws_id}. Unintelligible messages." if bad else ""
    if stations[ws_id].get("error", "") == error:
        return
    stations[ws_id]["error"] = error
    if bad:
        print(error)
        audit(ws_id, ip, "ERROR", "unknown messages, wrong key")
    else:
        print(f"{ws_id} messages are readable again")
        audit(ws_id, ip, "RECOVERED", "messages readable again")


def handle_monitor(conn, addr):
    print(f"connection from {addr[0]}")
    ws_id = None
    conn.settimeout(5)  # monitor polls every second, 5 s of silence = disconnected
    try:
        conn = tls.wrap_socket(conn, server_side=True)
        while True:
            message = recv_message(conn, keys.get(ws_id))
            if message is None:
                if ws_id is not None:  # couldn't decrypt it, the monitor uses another key
                    unknown(ws_id, addr[0], True)
                continue
            if ws_id is not None:
                unknown(ws_id, addr[0], False)
            fields = message.split("#")
            if len(fields) < 2:
                print(f"got junk from {addr[0]}: {message}")
                continue
            if fields[0] == "AUTH":
                print(f"{addr[0]} wants to authenticate as {fields[1]}")
            elif message != f"POLL#{ws_id}":  # a bare poll every second is just noise
                print(f"got {message}")

            if fields[0] == "AUTH":  # AUTH#ws#token
                reason = check_auth(fields[1], fields[2] if len(fields) > 2 else "")
                if reason:
                    print(f"{fields[1]} from {addr[0]} denied: {reason}")
                    audit(fields[1], addr[0], "AUTH_FAIL", reason)
                    send_message(conn, f"AUTH_DENIED#{reason}")
                    return
                ws_id = fields[1]
                keys[ws_id] = Fernet.generate_key().decode()
                send_message(conn, f"AUTH_OK#{keys[ws_id]}")
                print(f"{ws_id} authenticated from {addr[0]}, gave it a fresh key")
                audit(ws_id, addr[0], "AUTH_OK", "new key")
                stations[ws_id] = {"location": find_registered(ws_id)[0], "state": "AVAILABLE", "ip": addr[0]}
                print_stations()
            elif ws_id is None or fields[1] != ws_id:  # only trust the station that authenticated here
                print(f"ignoring {fields[0]} from {addr[0]}, not authenticated as {fields[1]}")
                if fields[0] == "POLL":
                    send_message(conn, "NONE", keys.get(ws_id))
            elif fields[0] == "LEAK":
                was_leak = stations[ws_id]["state"] == "LEAK"
                stations[fields[1]]["state"] = "LEAK"
                print_stations()
                detail = "leak detected"
                if len(fields) > 3:  # the leak stopped a watering: LEAK#ws#volume#seconds
                    detail += f", watered {fields[2]} l in {fields[3]} s"
                    print(f"{fields[1]}: watering stopped by leak, {fields[2]} l in {fields[3]} s")
                if not was_leak:  # the monitor repeats it after reconnecting, log it once
                    audit(ws_id, addr[0], "LEAK", detail)
                operator_id = operators.pop(fields[1], None)
                if operator_id:
                    send_to_operator(operator_id, fields[1], "ABORTED", detail)
            elif fields[0] == "LEAK_CLEARED":
                if stations[fields[1]]["state"] == "LEAK":
                    stations[fields[1]]["state"] = "AVAILABLE"
                    audit(ws_id, addr[0], "LEAK_CLEARED", "engine ok again")
                print_stations()
            elif fields[0] == "REQUEST":  # watering asked from the station's own menu
                state = stations[fields[1]]["state"]
                if state == "AVAILABLE":
                    print(f"{fields[1]}: manual watering for {fields[2]} s authorized")
                    start_watering(fields[1], fields[2], "LOCAL", addr[0])
                else:
                    reason = not_available(ws_id)
                    print(f"manual watering denied. {reason}")
                    audit(ws_id, addr[0], "WATERING_DENIED", reason)
                    pending[fields[1]] = f"DENIED#{reason}"
            elif fields[0] == "DONE":
                audit(ws_id, addr[0], "WATERING_DONE", f"{fields[2]} l in {fields[3]} s")
                report_progress(fields[1], ["DONE"] + fields[2:])
            elif fields[0] == "POLL":
                if len(fields) > 2:
                    report_progress(fields[1], fields[2:])
                reply = pending.pop(ws_id, "NONE")
                send_message(conn, reply, keys[ws_id])
                if reply == "REVOKED":  # told it with the old key, now forget the key and hang up
                    del keys[ws_id]
                    print(f"{ws_id} key revoked, connection closed. it has to authenticate again")
                    return

    except OSError:  # closed, crashed or silent for 5 s
        print(f"{ws_id or addr[0]} disconnected")
        if ws_id is not None:
            keys.pop(ws_id, None)
            stations[ws_id]["state"] = "DISCONNECTED"
            audit(ws_id, addr[0], "DISCONNECTED", "monitor lost")
            print_stations()
            operator_id = operators.pop(ws_id, None)
            if operator_id:
                send_to_operator(operator_id, ws_id, "ABORTED", "station monitor lost")
    finally:
        conn.close()


FO_TIMEOUT = 6  
fo_seen = {}  # op_id -> (time of its last message, ip)  and here are only the connected ones


def fo_alive(op_id, ip):
    if op_id not in fo_seen:
        print(f"operator {op_id} connected from {ip}")
        audit(op_id, ip, "FO_CONNECTED", "")
        set_operator_online(op_id, ip, True)
    fo_seen[op_id] = (time.time(), ip)


def fo_gone(op_id, ip, action, detail):
    if fo_seen.pop(op_id, None) is None:
        return
    print(f"operator {op_id} {detail}")
    audit(op_id, ip, action, detail)
    set_operator_online(op_id, ip, False)


def check_operators():
    for op_id, (last, ip) in list(fo_seen.items()):
        if time.time() - last > FO_TIMEOUT:
            fo_gone(op_id, ip, "FO_LOST", f"lost, no heartbeat for {FO_TIMEOUT} s")


def listen_requests():
    consumer = KafkaConsumer(
        "fo-requests",
        bootstrap_servers=args.kafka,
        auto_offset_reset="earliest",
        group_id="central",
    )

    for message in consumer:
        text = message.value.decode()
        fields = text.split("#")
        operator_id = fields[1]
        #  LIST#op#ip, HELLO#op#ip, REQUEST#op#ws#seconds#ip
        ip = fields[2] if fields[0] in ("LIST", "HELLO", "BYE") and len(fields) > 2 else fields[4] if len(fields) > 4 else "unknown"

        if fields[0] == "BYE":
            fo_gone(operator_id, ip, "FO_DISCONNECTED", "disconnected")
            continue
        if fields[0] == "HELLO" and time.time() - message.timestamp / 1000 > FO_TIMEOUT:
            continue  # old heartbeat left in kafka while central was down
        if fields[0] != "HELLO":  # heartbeats every 2 s would flood the console
            print(f"FO request: {text}")

        new = operator_id not in registered_operators
        if new:  # new operators are registered automatically
            registered_operators.append(operator_id)
            print(f"Operator {operator_id} registered from {ip}")
            audit(operator_id, ip, "OPERATOR_NEW", "first message")
        if new or fields[0] != "HELLO":
            save_operator(operator_id, ip)
        fo_alive(operator_id, ip)
        if fields[0] == "HELLO":
            continue

        if fields[0] == "LIST":
            available = [f"{ws} ({info['location']})" for ws, info in stations.items() if info["state"] == "AVAILABLE"]
            reply = f"{operator_id}#LIST#{', '.join(available) or 'none'}"
            audit(operator_id, ip, "FO_LIST", f"{len(available)} available")
        else:
            ws_id = fields[2]
            seconds = fields[3] if len(fields) > 3 else "10"
            audit(operator_id, ip, "FO_REQUEST", f"{ws_id} for {seconds} s")
            if ws_id not in stations or stations[ws_id]["state"] != "AVAILABLE":
                reason = not_available(ws_id)
                print(f"{operator_id} denied. {reason}")
                audit(operator_id, ip, "FO_DENIED", reason)
                reply = f"{operator_id}#DENIED#{ws_id}: {reason}"
            else:
                operators[ws_id] = operator_id
                start_watering(ws_id, seconds, operator_id, ip)
                reply = f"{operator_id}#OK#{ws_id}: irrigation ordered for {seconds} s"

        producer.send("fo-replies", reply.encode())
        producer.flush()


def not_available(ws_id):
    if ws_id not in stations:
        return f"WS {ws_id} not available. WS not registered."
    state = stations[ws_id]["state"]
    if state == "OUT_OF_SERVICE":
        return f"WS {ws_id} not available. WS out of service."
    return f"WS {ws_id} not available. WS is {state}."


def start_watering(ws_id, seconds, who, ip):
    # who = operator id, LOCAL (station menu) or CENTRAL (console / panel)
    stations[ws_id].update({"state": "WATERING", "operator": who, "flow": "0", "volume": "0.0"})
    pending[ws_id] = f"START#{seconds}"
    audit(who, ip, "WATERING_START", f"{ws_id} for {seconds} s")
    print_stations()


def report_progress(ws_id, data):
    operator_id = operators.get(ws_id)
    if data[0] == "WATERING":
        if stations[ws_id]["state"] == "AVAILABLE":  # e.g. central restarted mid-watering
            stations[ws_id]["state"] = "WATERING"
            print_stations()
        stations[ws_id]["flow"] = data[1]
        stations[ws_id]["volume"] = data[2]
        if operator_id:
            send_to_operator(operator_id, ws_id, "WATERING", f"{data[1]} l/min, {data[2]} l")
    elif data[0] == "DONE":
        print(f"{ws_id}: finished, total {data[1]} l in {data[2]} s")
        stations[ws_id]["volume"] = data[1]  # panel keeps showing the last total
        if operator_id:
            send_to_operator(operator_id, ws_id, "DONE", f"total {data[1]} l in {data[2]} s")
            del operators[ws_id]
        if stations[ws_id]["state"] == "WATERING":
            stations[ws_id]["state"] = "AVAILABLE"
            if weather_alert(ws_id):  # the watering was let finish, now it stops
                weather_block(ws_id, "after its watering")
            print_stations()


def apply_command(action, ws_id, seconds="10", ip="console"):
    # ip = where the admin typed it: "console" or the ip of the panel's browser
    state = stations[ws_id]["state"]
    if action == "start":
        if state != "AVAILABLE":
            print(f"{ws_id} cannot start: it is {state}")
            return
        start_watering(ws_id, seconds, "CENTRAL", ip)
        print(f"{ws_id}: watering for {seconds} s ordered by CENTRAL")
        return
    elif action == "block":
        if state == "DISCONNECTED":
            print(f"{ws_id} cannot be blocked: it is DISCONNECTED")
            return
        stations[ws_id]["state"] = "OUT_OF_SERVICE"
        pending[ws_id] = "BLOCK"
        audit("CENTRAL", ip, "BLOCK", f"{ws_id} out of service")
        operator_id = operators.pop(ws_id, None)
        if operator_id:
            send_to_operator(operator_id, ws_id, "ABORTED", "station out of service")
    elif action == "revoke":
        if ws_id not in keys:
            print(f"{ws_id} has no key to revoke, it is {state}")
            return
        stations[ws_id]["state"] = "OUT_OF_SERVICE"
        pending[ws_id] = "REVOKED"  # goes out as the answer to its next poll
        print(f"revoking {ws_id}'s key, it's out of service until it authenticates again")
        audit("CENTRAL", ip, "KEY_REVOKED", f"{ws_id} out of service until it authenticates again")
        operator_id = operators.pop(ws_id, None)
        if operator_id:
            send_to_operator(operator_id, ws_id, "ABORTED", "station out of service")
    elif action == "activate":
        if state != "OUT_OF_SERVICE":
            print(f"{ws_id} cannot be activated: it is {state}")
            return
        stations[ws_id]["state"] = "AVAILABLE"
        pending[ws_id] = "ACTIVATE"
        audit("CENTRAL", ip, "ACTIVATE", f"{ws_id} available")
    print_stations()


def admin_console():
    while True:
        try:
            parts = input().split()
        except EOFError:  # no keyboard (e.g. on Railway), use the web panel instead
            return
        if len(parts) not in (2, 3) or parts[0] not in ("start", "block", "activate", "revoke"):
            print("usage: start <ws_id|all> [seconds] | block <ws_id|all> | activate <ws_id|all> | revoke <ws_id|all>")
            continue
        action, target = parts[0], parts[1]
        seconds = parts[2] if len(parts) == 3 and parts[2].isdigit() else "10"
        targets = list(stations) if target == "all" else [target]
        for ws_id in targets:
            if ws_id in stations:
                apply_command(action, ws_id, seconds)
            else:
                print(f"unknown station {ws_id}")


weather = {}

def weather_alert(ws_id):
    return weather.get(ws_id, {}).get("alert", False)


def weather_block(ws_id, when):
    info = weather[ws_id]
    stations[ws_id]["state"] = "OUT_OF_SERVICE"
    pending[ws_id] = "BLOCK"
    weather_blocked.add(ws_id)
    print(f"weather alert in {info['city']}, {ws_id} out of service {when}")
    audit("WM_W", info["ip"], "WEATHER_ALERT", f"{ws_id} ({info['city']}) out of service {when}")
    operator_id = operators.pop(ws_id, None)
    if operator_id:
        send_to_operator(operator_id, ws_id, "ABORTED", "station out of service, weather alert")


def check_weather():
    global weather
    rows = load_weather()
    if rows is None:
        return
    weather = rows
    for ws_id, info in rows.items():
        if ws_id not in stations:
            continue
        if weather_errors.get(ws_id, "") != info["error"]:  # only when it changes
            if info["error"]:
                print(f"{ws_id} weather: {info['error']}")
                audit("WM_W", info["ip"], "WEATHER_ERROR", f"{ws_id} ({info['city']}): {info['error']}")
            else:
                print(f"{ws_id} weather is readable again")
            weather_errors[ws_id] = info["error"]
        state = stations[ws_id]["state"]
        if info["alert"] and state == "AVAILABLE":
            weather_block(ws_id, "now")
        elif info["alert"] and state == "WATERING" and ws_id not in weather_blocked:
            print(f"weather alert in {info['city']}, {ws_id} finishes its watering first")
            audit("WM_W", info["ip"], "WEATHER_ALERT", f"{ws_id} ({info['city']}) blocked after its watering")
            weather_blocked.add(ws_id)  # so we don't say it every second
    for ws_id in list(weather_blocked):
        if weather_alert(ws_id):
            continue
        weather_blocked.discard(ws_id)  # alert over (or the station left WM_W)
        info = weather.get(ws_id)
        if stations[ws_id]["state"] == "OUT_OF_SERVICE" and ws_id in keys:  # not if revoked meanwhile
            stations[ws_id]["state"] = "AVAILABLE"
            pending[ws_id] = "ACTIVATE"
            if info:
                print(f"weather is fine again in {info['city']}, {ws_id} available")
                audit("WM_W", info["ip"], "WEATHER_CLEARED", f"{ws_id} ({info['city']}) available again")
            else:  # removed from WM_W's list, no weather means no alert
                print(f"WM_W isn't watching {ws_id} anymore, it's available")
                audit("WM_W", "unknown", "WEATHER_CLEARED", f"{ws_id} no longer watched, available again")
            print_stations()


snapshot_ok = True


def write_snapshot():
    global snapshot_ok
    check_weather()
    check_operators()
    ok = save_snapshot(stations, keys)
    if ok != snapshot_ok:  # only say it when it changes
        print("writing the state to the db again" if ok else "couldn't write the state to the db, api will show old data")
        snapshot_ok = ok
    timer = threading.Timer(1, write_snapshot)
    timer.daemon = True
    timer.start()


write_snapshot()
threading.Thread(target=admin_console, daemon=True).start()
threading.Thread(target=listen_requests, daemon=True).start()

class Panel(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path) 
        if url.path == "/state":
            body = json.dumps(stations).encode()
            content_type = "application/json"
        elif url.path == "/logs":
            body = json.dumps(list(logs)).encode()
            content_type = "application/json"
        elif url.path == "/do":
            query = parse_qs(url.query) # {"action": ["block"], "ws": ["WS1"]}
            action = query["action"][0]
            target = query["ws"][0]
            targets = list(stations) if target == "all" else [target]
            for ws_id in targets:
                if ws_id in stations and action in ("start", "block", "activate", "revoke"):
                    apply_command(action, ws_id, ip=self.client_address[0])
            body = b"ok"
            content_type = "text/plain"
        else:
            body = open("index.html", "rb").read()
            content_type = "text/html"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


threading.Thread(target=HTTPServer(("0.0.0.0", args.panel_port), Panel).serve_forever, daemon=True).start()


while True:
    conn, addr = server.accept()
    thread = threading.Thread(target=handle_monitor, args=(conn, addr), daemon=True)
    thread.start()