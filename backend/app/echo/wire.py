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
