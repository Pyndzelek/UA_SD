import argparse
import json
import queue
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from cryptography.fernet import Fernet
from protocol import send_message, recv_message

parser = argparse.ArgumentParser(description="WM_WS_M")
parser.add_argument("engine_port", type=int)  # 6001
parser.add_argument("central_ip") # 127.0.0.1
parser.add_argument("central_port", type=int) # 5000
parser.add_argument("ws_id") # id of this watering station
parser.add_argument("location", nargs="?", default="Park")
parser.add_argument("--registry", default="https://127.0.0.1:8443")  # WM_Registry address
args = parser.parse_args()

# each socket belongs to one thread, the threads only talk through these
to_central = queue.Queue()  # LEAK, LEAK_CLEARED, DONE ... for central
to_engine = queue.Queue()   # START, BLOCK, ACTIVATE ... from central
state = {"leak": False, "progress": "", "last_progress": "", "token": "", "key": "", "last_answer": "",
         "wrong_key": False, "garbled": False, "revoked": False}
bad_key = Fernet.generate_key().decode()  # used by menu option 4 to test what a wrong key does
want_central = threading.Event()  # set by menu option 2, cleared when central refuses us
tls = ssl._create_unverified_context()  # central and registry use self signed certificates


def every_second(function, *function_args):
    timer = threading.Timer(1, function, args=function_args)
    timer.daemon = True
    timer.start()


# ---------- engine side ----------

def report_leak(reason):
    if not state["leak"]:
        state["leak"] = True
        message = f"LEAK#{args.ws_id}"
        if state["last_progress"]:  # it was watering, keep what was already watered
            fields = state["last_progress"].split("#")  # WATERING#flow#volume#seconds
            message += f"#{fields[2]}#{fields[3]}"
            print(f"Watering got cut short: {fields[2]} l in {fields[3]} s")
            state["last_progress"] = ""
        to_central.put(message)
        print(f"Uh oh, {reason.lower()}. Telling Central there's a leak")


def health_check(conn, engine_lost):
    try:
        send_message(conn, "HEALTH_CHECK")
        answer = recv_message(conn)
        if answer is None:  # bad LRC, try again next second
            every_second(health_check, conn, engine_lost)
            return

        if answer == "KO":
            state["progress"] = ""
            report_leak("Engine reported KO")
        else:
            if state["leak"]:
                state["leak"] = False
                to_central.put(f"LEAK_CLEARED#{args.ws_id}")
                print("Engine is fine again, letting Central know the leak is gone")
            if answer != state["last_answer"]:  # only print when something changes
                print(f"Engine says: {answer}")
                state["last_answer"] = answer

            state["progress"] = ""
            state["last_progress"] = ""
            if answer.startswith("WATERING"):
                state["progress"] = answer
                state["last_progress"] = answer
            elif answer.startswith("DONE"):
                # queued, so the summary is not lost if central is down
                fields = answer.split("#")
                to_central.put(f"DONE#{args.ws_id}#{fields[1]}#{fields[2]}")
            elif answer.startswith("REQUEST"):  # watering asked from the station menu
                if not state["key"]:  # not authenticated, a queued request would start much later out of nowhere
                    print("Someone asked for watering on the station menu, but we're not connected to WM_Central")
                    to_engine.put("INFO#Unable to connect to WM_Central.")
                else:
                    to_central.put(f"REQUEST#{args.ws_id}#{answer.split('#')[1]}")
                    print("Someone asked for watering on the station menu, passing it on to Central")

        while not to_engine.empty():
            command = to_engine.get()
            send_message(conn, command)
            reply = recv_message(conn)
            if not command.startswith("INFO"):
                print(f"Told the engine {command}, it said {reply}")

    except OSError:  # timeout or engine closed the connection
        state["progress"] = ""
        report_leak("Engine not responding")
        engine_lost.set()
        return

    every_second(health_check, conn, engine_lost)


def engine_side():
    engine_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    engine_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    engine_server.bind(("0.0.0.0", args.engine_port))
    engine_server.listen()

    while True:
        report_leak("Engine not connected")  # no engine = no answer, central must not send it waterings
        print(f"Waiting for the engine to show up on port {args.engine_port}...")
        conn, addr = engine_server.accept()
        conn.settimeout(2)
        print(f"Engine connected from {addr[0]}, checking on it every second")
        state["last_answer"] = ""

        engine_lost = threading.Event()
        health_check(conn, engine_lost)
        engine_lost.wait()
        conn.close()
        print("Lost the engine")


# ---------- central side ----------

def unintelligible(bad):
    # only say it when it changes, the engine gets told too
    if bad == state["garbled"]:
        return
    state["garbled"] = bad
    text = "Unintelligible messages with WM_Central." if bad else "messages with WM_Central are readable again"
    print(text)
    to_engine.put(f"INFO#{text}")


def revoked(central_lost):
    # central dropped our key: no auto reconnect, the user has to authenticate again from the menu
    print("WM_Central revoked our key, station is out of service. authenticate again (2) to get a new one")
    state["revoked"] = True
    state["key"] = ""
    want_central.clear()
    to_engine.put("BLOCK")
    to_engine.put("INFO#key revoked by WM_Central, waiting for a new authentication")
    central_lost.set()


def report(sock, central_lost):
    key = bad_key if state["wrong_key"] else state["key"]
    try:
        ok = True
        while ok and not to_central.empty():
            message = to_central.queue[0]  # only removed once central ACKs it
            ok = send_message(sock, message, key)
            if ok:
                to_central.get()

        if ok:
            poll = f"POLL#{args.ws_id}"
            if state["progress"]:
                poll += f"#{state['progress']}"
            ok = send_message(sock, poll, key)  # NACK = central couldn't read it, so no answer is coming
        if ok:
            command = recv_message(sock, key)
            ok = command is not None
            if command == "REVOKED":
                revoked(central_lost)
                return
            if command and command != "NONE":
                print(f"Central wants us to {command}")
                to_engine.put(command)
        unintelligible(not ok)

    except OSError:
        print("Unable to connect to WM_Central, connection lost")
        to_engine.put("INFO#Unable to connect to WM_Central.")
        central_lost.set()
        return

    every_second(report, sock, central_lost)


def central_side():
    while True:
        want_central.wait()
        try:
            sock = tls.wrap_socket(socket.create_connection((args.central_ip, args.central_port), timeout=5))
            send_message(sock, f"AUTH#{args.ws_id}#{state['token']}")
            reply = recv_message(sock)
        except OSError:
            print("Unable to connect to WM_Central, retrying in 3 s")
            time.sleep(3)
            continue

        if reply is None or not reply.startswith("AUTH_OK"):
            sock.close()
            reason = reply.split("#")[1] if reply and "#" in reply else "no answer"
            if reason == "already connected":  # central hasn't noticed our old connection died yet
                print("central still thinks we're connected, trying again in 3 s")
                time.sleep(3)
                continue
            want_central.clear()
            if reason == "token expired":
                print("token expired, register again (1) and then authenticate (2)")
            else:
                print(f"central said no: {reason}")
            continue

        state["key"] = reply.split("#")[1]
        state["garbled"] = False
        print(f"authenticated with WM_Central at {args.central_ip}:{args.central_port}, got key {state['key'][:6]}...")
        to_engine.put("INFO#connected to WM_Central")
        if state["revoked"]:  # new key, the engine can work again
            state["revoked"] = False
            to_engine.put("ACTIVATE")

        if state["leak"]:  # after auth central thinks we are AVAILABLE, tell it about the leak again
            to_central.put(f"LEAK#{args.ws_id}")

        central_lost = threading.Event()
        report(sock, central_lost)
        central_lost.wait()
        sock.close()
        state["key"] = ""  # central forgets it too, next auth gives a new one


# ---------- registry side ----------

def registry_call(method, body=None):
    # returns (status, json) or None if the registry can not be reached
    url = f"{args.registry}/stations/{args.ws_id}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if state["token"]:
        request.add_header("Authorization", f"Bearer {state['token']}")
    try:
        with urllib.request.urlopen(request, context=tls, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:  # the registry answered with 4xx
        return error.code, json.loads(error.read() or b"{}")
    except (OSError, ValueError):
        print("WM_Registry is not responding.")
        return None


def register():
    print(f"asking the registry to sign up {args.ws_id} at {args.location}...")
    answer = registry_call("PUT", {"location": args.location})
    if answer is None:
        return
    status, data = answer
    if status == 200:
        state["token"] = data["token"]
        print(f"{args.ws_id} is registered. Got token {data['token'][:6]}..., until {data['expires']}")
    else:
        print(f"registry didn't take it: {data.get('error', status)}")


def deregister():
    if not state["token"]:
        print("not registered yet, nothing to remove")
        return
    print(f"asking the registry to forget {args.ws_id}...")
    answer = registry_call("DELETE")
    if answer is None:
        return
    status, data = answer
    if status == 200:
        state["token"] = ""
        print(f"{args.ws_id} is off the registry")
    else:
        print(f"registry didn't remove: {data.get('error', status)}")


def authenticate():
    if not state["token"]:
        print("no token yet, register first (1)")
        return
    if want_central.is_set():
        print("already authenticated (or trying to)")
        return
    print(f"authenticating {args.ws_id} with WM_Central...")
    want_central.set()


def toggle_wrong_key():
    state["wrong_key"] = not state["wrong_key"]
    print("now using a wrong key (test)" if state["wrong_key"] else "back to the real key")
    real = state["key"] or "none yet, authenticate first (2)"
    print(f"  real key from central: {real}{'' if state['wrong_key'] else '   <- in use'}")
    print(f"  wrong test key:        {bad_key}{'   <- in use' if state['wrong_key'] else ''}")


def menu():
    while True:
        print("\n1 register   2 authenticate   3 deregister   4 toggle wrong key (test)")
        try:
            option = input().strip()
        except EOFError:
            return
        if option == "1":
            register()
        elif option == "2":
            authenticate()
        elif option == "3":
            deregister()
        elif option == "4":
            toggle_wrong_key()


print(f"Monitor for {args.ws_id} starting up. Engine port {args.engine_port}, "
      f"Central at {args.central_ip}:{args.central_port}, Registry at {args.registry}")
engine_thread = threading.Thread(target=engine_side, daemon=True)
central_thread = threading.Thread(target=central_side, daemon=True)
engine_thread.start()
central_thread.start()
menu()
engine_thread.join()
