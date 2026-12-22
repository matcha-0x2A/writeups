"""Tiny BER/ASN.1 helper shared by the WAIS server and client.

Just enough of BER for a Z39.50-flavoured request/response: definite-length
TLVs, context tags (all < 31 so single-byte), INTEGER and GeneralString
primitives. This is a deliberately minimal subset of Z39.50-1988 (WAIS) —
faithful in spirit (Init / Search / Present on port 210, SUTRS text records)
without dragging in the full ASN.1 stack, so the challenge stays playable.

APDU tags (context-constructed, authentic Z39.50 numbers):
    Init 20, InitResp 21, Search 22, SearchResp 23, Present 24, PresentResp 25
Inner field tags are local small numbers (1,2,3).
"""

CONSTRUCTED = 0x20
CONTEXT = 0x80


def ctx(tag: int, constructed: bool = False) -> int:
    return CONTEXT | (CONSTRUCTED if constructed else 0) | tag


def enc_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def tlv(tag: int, content: bytes) -> bytes:
    return bytes([tag]) + enc_len(len(content)) + content


def enc_int(n: int) -> bytes:
    if n == 0:
        body = b"\x00"
    else:
        out = []
        x = n
        while x > 0:
            out.insert(0, x & 0xFF)
            x >>= 8
        if out[0] & 0x80:
            out.insert(0, 0)
        body = bytes(out)
    return body


def field_int(tag: int, n: int) -> bytes:
    return tlv(ctx(tag), enc_int(n))


def field_str(tag: int, s: str) -> bytes:
    return tlv(ctx(tag), s.encode("utf-8"))


def apdu(tag: int, *fields: bytes) -> bytes:
    return tlv(ctx(tag, constructed=True), b"".join(fields))


def read_len(data: bytes, off: int):
    first = data[off]
    off += 1
    if first < 0x80:
        return first, off
    num = first & 0x7F
    val = int.from_bytes(data[off:off + num], "big")
    return val, off + num


def parse(data: bytes, off: int = 0):
    """Parse one TLV at off -> (tag, value_bytes, new_off)."""
    tag = data[off]
    length, off = read_len(data, off + 1)
    value = data[off:off + length]
    return tag, value, off + length


def parse_all(data: bytes):
    """Parse a sequence of TLVs -> list of (tag, value_bytes)."""
    out, off = [], 0
    while off < len(data):
        tag, value, off = parse(data, off)
        out.append((tag & 0x1F, value))
    return out


def dec_int(b: bytes) -> int:
    return int.from_bytes(b, "big") if b else 0


def recv_apdu(sock) -> bytes:
    """Read exactly one outer TLV (tag + definite length + value) from sock."""
    head = _recv_n(sock, 2)
    if not head:
        return b""
    tag = head[0:1]
    first = head[1]
    if first < 0x80:
        length = first
        length_bytes = b""
    else:
        num = first & 0x7F
        length_bytes = _recv_n(sock, num)
        length = int.from_bytes(length_bytes, "big")
    body = _recv_n(sock, length)
    return tag + bytes([first]) + length_bytes + body


def _recv_n(sock, n: int) -> bytes:
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            break
        buf += chunk
    return buf
