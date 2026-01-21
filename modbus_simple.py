import socket
import struct
import random

PORT = 502
UNIT_ID = 1
TIMEOUT = 2.0


def read_mw(ip, register, tipo="INT", bit=None):
    tid = random.randint(0, 65535)
    count = 2 if tipo.upper() == "REAL" else 1

    pdu = struct.pack(">BHH", 3, register, count)
    mbap = struct.pack(">HHHB", tid, 0, len(pdu) + 1, UNIT_ID)

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(TIMEOUT)

    try:
        sock.connect((ip, PORT))
        sock.sendall(mbap + pdu)
        resp = sock.recv(256)

        word = struct.unpack(">H", resp[9:11])[0]

        if tipo.upper() == "BOOL":
            return bool((word >> bit) & 1)

        if tipo.upper() == "REAL":
            return struct.unpack(">f", resp[9:13])[0]

        return struct.unpack(">h", resp[9:11])[0]

    finally:
        sock.close()
