import argparse
import socket
import threading
import time
from kafka import KafkaConsumer, KafkaProducer

parser = argparse.ArgumentParser(description="WM_FO")
parser.add_argument("kafka")  # localhost:9092
parser.add_argument("operator_id")  # OP1
parser.add_argument("ws_id", nargs="?")  # WS1 (optional, without it the menu is shown)
parser.add_argument("seconds", nargs="?", type=int, default=10)
parser.add_argument("--file")  # requests.txt (optional)
parser.add_argument("--list", action="store_true")
parser.add_argument("--ip", default="")  # this FO's ip for central's audit log, MY_IP in .env
args = parser.parse_args()


def my_ip():
    # the address this machine uses to reach kafka, no packet is actually sent
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((args.kafka.split(":")[0], 9))
            return s.getsockname()[0]
    except OSError:
        return "unknown"


if not args.ip:
    args.ip = my_ip()
print(f"{args.operator_id} reporting ip {args.ip} to WM_Central")

try:
    consumer = KafkaConsumer(
        "fo-replies",
        bootstrap_servers=args.kafka,
        group_id=f"fo-{args.operator_id}",  # kafka remembers what this operator already read
        auto_commit_interval_ms=1000,
        session_timeout_ms=6000,  # a crashed FO is forgotten quickly, so a restart rejoins fast
        heartbeat_interval_ms=2000,
    )
    producer = KafkaProducer(bootstrap_servers=args.kafka)
except Exception as error:
    print(f"Unable to connect to Kafka at {args.kafka}: {error}")
    raise SystemExit(1)


stop = threading.Event()  # set on quit, ends the heartbeat and the listener
send_lock = threading.Lock()  # so no HELLO can be sent after the BYE


def heartbeat():
    # central shows this operator as connected while these keep coming
    while True:
        with send_lock:
            if stop.is_set():
                return
            try:
                producer.send("fo-requests", f"HELLO#{args.operator_id}#{args.ip}".encode())
            except Exception:
                pass  # kafka down, central see it as lost
        time.sleep(2)


def show(message):
    # prints one reply, returns its status or None if it's for another operator
    operator_id, status, detail = message.value.decode().split("#", 2)
    if operator_id != args.operator_id:
        return None
    if status == "LIST":
        print(f"Available stations: {detail}")
    else:
        print(f"Central: {status} ({detail})")
    return status


# only the listener reads kafka, the rest of the program only sends
waiting_since = None  # when we last heard about our request, None = not waiting
done = threading.Event()  # set when the request is over: DONE, ABORTED, DENIED, LIST or no answer


def listen():
    global waiting_since
    while not stop.is_set():
        try:
            records = consumer.poll(timeout_ms=1000)
        except Exception:
            time.sleep(1)  # kafka down, keep trying
            continue
        for messages in records.values():
            for message in messages:
                status = show(message)
                if status in ("DONE", "ABORTED", "DENIED", "LIST"):
                    waiting_since = None
                    done.set()
                elif status and waiting_since:
                    waiting_since = time.time()  # OK / WATERING, central is still there
        if waiting_since and time.time() - waiting_since > 10:
            print("Unable to connect to WM_Central (no answer)")
            waiting_since = None
            done.set()


def send(text):
    global waiting_since
    done.clear()
    waiting_since = time.time()  # start the 10 s clock
    producer.send("fo-requests", text.encode())
    producer.flush()


def request(ws_id, seconds):
    send(f"REQUEST#{args.operator_id}#{ws_id}#{seconds}#{args.ip}")
    print(f"{args.operator_id} asked for {ws_id} for {seconds} s")


def list_available():
    send(f"LIST#{args.operator_id}#{args.ip}")
    done.wait()  # show the list before the menu comes back


def run_file(path):
    # one watering per line: <station> [seconds], lines starting with # are skipped
    try:
        with open(path) as f:
            lines = [line.split() for line in f if line.strip() and not line.startswith("#")]
    except OSError:
        print(f"Cannot read {path}")
        return
    for i, fields in enumerate(lines):
        if i > 0:
            time.sleep(4)
        seconds = int(fields[1]) if len(fields) > 1 else 10
        request(fields[0], seconds)
        done.wait() 


def menu():
    while True:
        print("1 - list available stations   2 - request watering   3 - run requests from file   0 - quit")
        choice = input().strip()
        if choice == "1":
            list_available()
        elif choice == "2":
            ws_id = input("Station: ").strip()
            seconds = input("How many seconds? [10] ").strip() or "10"
            if not seconds.isdigit():
                print("Please type a number of seconds")
                continue
            request(ws_id, int(seconds))  # the answer and the progress show up after that
        elif choice == "3":
            run_file(input("File: [requests.txt] ").strip() or "requests.txt")
        elif choice == "0":
            break


threading.Thread(target=heartbeat, daemon=True).start()
try:
    print("Connecting to Kafka...")
    while True:
        records = consumer.poll(timeout_ms=2000)
        for messages in records.values():
            for message in messages:
                show(message)
        if consumer.assignment() and not records:
            break

    listener = threading.Thread(target=listen, daemon=True)
    listener.start()
    if args.list:
        list_available()
    elif args.file:
        run_file(args.file)
    elif args.ws_id:
        request(args.ws_id, args.seconds)
        done.wait()  # stay until the watering is over
    else:
        menu()
except KeyboardInterrupt:
    pass
finally:
    with send_lock:
        stop.set()
        try:  # tell central we left on purpose, a crash is noticed by the missing heartbeats
            producer.send("fo-requests", f"BYE#{args.operator_id}#{args.ip}".encode())
            producer.flush(timeout=3)
        except Exception:
            pass
    print(f"{args.operator_id} disconnected")
    if "listener" in globals():
        listener.join(3)  # let it finish its poll before the consumer is closed
    consumer.close()  # also saves what we read nothing is shown twice next time
