"""Strict one-shot HTTP reader. No general URL resolver or connection pool."""
import asyncio
import ctypes
from functools import lru_cache
import re
import socket
import struct
import sys

from backend.app.echo.contracts import require


HOST = "127.0.0.1"
HEAD = 8192
BODY = 65536


@lru_cache(maxsize=1)
def _owner_api():
    require(sys.platform == "win32")
    return ctypes.WinDLL("iphlpapi.dll", winmode=0x800).GetExtendedTcpTable


def verify_owner(grant, local_port=None):
    """Reuse only the system API. Take a fresh TCP snapshot on every call."""
    table = _owner_api()
    size = ctypes.c_ulong(65536)
    args = ctypes.byref(size), False, socket.AF_INET, 5, 0
    buf = ctypes.create_string_buffer(size.value)
    result = table(buf, *args)
    if result == 122:
        require(4 <= size.value <= 4_194_304)
        buf = ctypes.create_string_buffer(size.value)
        result = table(buf, *args)
    require(result == 0)
    count, = struct.unpack_from("<I", buf)
    require(count <= (len(buf)-4)//24)
    pairs = []
    for i in range(count):
        state, ip, port, peer, remote, pid = struct.unpack_from("<I4s4s4s4sI", buf, 4+i*24)
        if int.from_bytes(port[:2], "big") != grant.port:
            continue
        if state == 2 and ip in (socket.inet_aton(HOST), bytes(4)):
            require(ip == socket.inet_aton(HOST) and pid == grant.pid)
            pairs.append(None)
        if state == 5 and local_port and int.from_bytes(remote[:2], "big") == local_port:
            require(ip == peer == socket.inet_aton(HOST) and pid == grant.pid)
            pairs.append(local_port)
    require(pairs.count(None) == 1 and (not local_port or local_port in pairs))


def request_bytes(grant, uid, replay):
    return (f"GET {grant.path} HTTP/1.1\r\nHost: {HOST}:{grant.port}\r\n"
            f"Accept: application/json\r\nAccept-Encoding: identity\r\n"
            f"X-Correlation-ID: {uid}\r\nX-Replay-ID: {replay}\r\nConnection: close\r\n\r\n"
            ).encode("ascii")


def parse_head(data):
    require(len(data) + 4 <= HEAD and data.count(b"\r\n") <= 32)
    status, *lines = data.split(b"\r\n")
    require(re.fullmatch(rb"HTTP/1\.1 [2-5][0-9]{2} [ -~]*", status))
    code = int(status[9:12])
    require(not 300 <= code < 400)
    seen = set()
    length = None
    for line in lines:
        key, sep, value = line.partition(b":")
        key = key.lower()
        require(sep and re.fullmatch(rb"[a-z0-9-]+", key) and key not in seen)
        seen.add(key)
        require(re.fullmatch(rb"[\t -~]*", value))
        value = value.strip()
        require(key not in (b"transfer-encoding", b"upgrade", b"trailer", b"location"))
        if key == b"content-encoding":
            require(value.lower() == b"identity")
        if key == b"content-length":
            require(re.fullmatch(rb"0|[1-9][0-9]{0,4}", value))
            length = int(value)
    require(length is not None and length <= BODY and (code not in (204, 205) or not length))
    return code, length


async def receive(read, step):
    data = bytearray()
    while True:
        chunk = await read(min(1024, HEAD-len(data)))
        require(chunk)
        data.extend(chunk)
        end = data.find(b"\r\n\r\n")
        if end >= 0:
            break
        require(len(data) < HEAD)
    code, length = step(parse_head, bytes(data[:end]))
    remaining = length - (len(data)-end-4)
    del data, chunk
    require(remaining >= 0)
    while remaining:
        chunk = await read(min(4096, remaining))
        require(chunk)
        remaining -= len(chunk)
    require(not await read(1))
    return code


async def dispatch(grant, ledger, uid, rid, authorize, step):
    loop = asyncio.get_running_loop()
    destination = (HOST, grant.port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setblocking(False)
        async with asyncio.timeout(.2):
            await loop.sock_connect(sock, destination)
        require(sock.getpeername() == destination)
        if not await ledger.call(ledger.confirm, uid, rid, sock.getsockname()[1]):
            return None
        payload = step(request_bytes, grant, uid, rid)
        # Final authorization and one nonblocking write in a single loop turn.
        # A partial send is uncertain. Never retry, redirect or reconnect.
        if not step(authorize):
            return None
        require(step(sock.send, payload) == len(payload))
        async with asyncio.timeout(.5):
            return await receive(lambda n: loop.sock_recv(sock, n), step)
