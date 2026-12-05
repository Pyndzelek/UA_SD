from cryptography.fernet import Fernet, InvalidToken

STX = b'\x02'
ETX = b'\x03'
ACK = b'\x06'
NACK = b'\x15'


def lrc(data):
    result = 0
    for byte in data:       # iterating over bytes gives integers 0-255
        result ^= byte      # XOR the running result with each byte
    return result


def build_frame(text, key=None):
    data = text.encode()
    if key:  # fernet output is base64, so it never contains STX or ETX
        data = Fernet(key).encrypt(data)
    return STX + data + ETX + bytes([lrc(data)])


def recv_byte(sock):
    byte = sock.recv(1)
    if byte == b"":
        raise ConnectionError("peer closed the connection")
    return byte


def recv_message(sock, key=None):
    # 1. skip bytes until STX
    byte = recv_byte(sock)
    while byte != STX:
        byte = recv_byte(sock)

    # 2. collect DATA until ETX
    data = b""
    byte = recv_byte(sock)
    while byte != ETX:
        data += byte
        byte = recv_byte(sock)

    # 3. read the LRC and compare
    received_lrc = recv_byte(sock)[0]
    if received_lrc != lrc(data):
        sock.sendall(NACK)
        return None

    # 4. decrypt, a wrong key or a changed message fails here
    if key:
        try:
            data = Fernet(key).decrypt(data)
        except (InvalidToken, ValueError):
            sock.sendall(NACK)
            return None
    sock.sendall(ACK)
    return data.decode()


def send_message(sock, text, key=None):
    sock.sendall(build_frame(text, key))
    answer = recv_byte(sock)
    return answer == ACK
