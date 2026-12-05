import argparse
import json
import os
import queue
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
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
state = {"leak": False, "progress": "", "last_progress": "", "token": "", "last_answer": ""}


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
                to_central.put(f"REQUEST#{args.ws_id}#{answer.split('#')[1]}")
                print("Someone asked for watering on the station menu, passing it on to Central")

        while not to_engine.empty():
            command = to_engine.get()
            send_message(conn, command)
            print(f"Told the engine {command}, it said {recv_message(conn)}")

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

def report(sock, central_lost):
    try:
        while not to_central.empty():
            message = to_central.queue[0]  # only removed once central ACKs it
            if not send_message(sock, message):
                break
            to_central.get()

        poll = f"POLL#{args.ws_id}"
        if state["progress"]:
            poll += f"#{state['progress']}"
        send_message(sock, poll)
        command = recv_message(sock)
        if command and command != "NONE":
            print(f"Central wants us to {command}")
            to_engine.put(command)

    except OSError:
        print("Unable to connect to WM_Central, connection lost")
        central_lost.set()
        return

    every_second(report, sock, central_lost)


def central_side():
    while True:
        try:
            sock = socket.create_connection((args.central_ip, args.central_port), timeout=5)
            send_message(sock, f"REGISTER#{args.ws_id}#{args.location}")
            reply = recv_message(sock)
        except OSError:
            print("Unable to connect to WM_Central, retrying in 3 s")
            time.sleep(3)
            continue

        if reply is None or reply.startswith("REGISTER_DENIED"):
            print(f"Central said no: {reply}")
            os._exit(1)
        print(f"Hooked up to WM_Central at {args.central_ip}:{args.central_port}, it said {reply}")

        if state["leak"]:  # always after connecting to central, it thinks we are REGISTER
            to_central.put(f"LEAK#{args.ws_id}")

        central_lost = threading.Event()
        report(sock, central_lost)
        central_lost.wait()
        sock.close()


# ---------- registry side ----------

def registry_call(method, body=None):
    # returns (status, json) or None if the registry can not be reached
    url = f"{args.registry}/stations/{args.ws_id}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if state["token"]:
        request.add_header("Authorization", f"Bearer {state['token']}")
    context = ssl._create_unverified_context()  # self signed certificate
    try:
        with urllib.request.urlopen(request, context=context, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:  # the registry answered with 4xx
        return error.code, json.loads(error.read() or b"{}")
    except (OSError, ValueError):
        print("WM_Registry is not responding.")
        return None


def register():
    print(f"Asking the Registry to sign up {args.ws_id} at {args.location}...")
    answer = registry_call("PUT", {"location": args.location})
    if answer is None:
        return
    status, data = answer
    if status == 200:
        state["token"] = data["token"]
        print(f"Done, {args.ws_id} is registered. Got token {data['token'][:6]}..., good until {data['expires']}")
    else:
        print(f"Registry didn't take it: {data.get('error', status)}")


def deregister():
    if not state["token"]:
        print("We're not registered yet, so there's nothing to remove")
        return
    print(f"Asking the Registry to forget {args.ws_id}...")
    answer = registry_call("DELETE")
    if answer is None:
        return
    status, data = answer
    if status == 200:
        state["token"] = ""
        print(f"Done, {args.ws_id} is off the Registry")
    else:
        print(f"Registry wouldn't remove us: {data.get('error', status)}")


def menu():
    while True:
        print("\n1 register   3 deregister")
        try:
            option = input().strip()
        except EOFError:  # no terminal attached (docker compose up), keep running without menu
            return
        if option == "1":
            register()
        elif option == "3":
            deregister()


print(f"Monitor for {args.ws_id} starting up. Engine port {args.engine_port}, "
      f"Central at {args.central_ip}:{args.central_port}, Registry at {args.registry}")
engine_thread = threading.Thread(target=engine_side, daemon=True)
central_thread = threading.Thread(target=central_side, daemon=True)
engine_thread.start()
central_thread.start()
menu()
engine_thread.join()
