#!/usr/bin/env python3
"""
DualSense (PS5) touchpad replay from a pcapng containing Bluetooth HCI H4 with PHDR (DLT=201).

What it does:
- Parses pcapng (no tshark needed)
- Reassembles L2CAP packets from HCI ACL
- Extracts HID interrupt channel frames (CID 0x0042), HID Input (0xA1), report id 0x31
- Decodes touch #1 using DS4/DualSense 12-bit packing (X 0..1919, Y 0..1079) at the correct offset found in this capture
- Writes a CSV (t,x,y,down,finger_id)
- Optionally shows an animation and exports helpful PNGs (full trail + per-stroke montage)

Usage:
  python3 dualsense_touch_replay.py wireless_shark.pcap --animate
  python3 dualsense_touch_replay.py wireless_shark.pcap --csv out.csv
"""
import argparse
import math
import struct
from collections import defaultdict
from dataclasses import dataclass

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

try:
    from PIL import Image, ImageDraw
except Exception:
    Image = None

# ---------------- pcapng reader ----------------

def read_pcapng_packets(path):
    with open(path, "rb") as f:
        endian = "<"
        linktypes = []
        packets = []  # (ts_raw, bytes)

        while True:
            hdr = f.read(8)
            if len(hdr) < 8:
                break
            btype, blen = struct.unpack("<II", hdr)
            body = f.read(blen - 12)
            f.read(4)  # trailer

            if btype == 0x0A0D0D0A:  # SHB
                bom = body[0:4]
                # 0x1A2B3C4D stored little-endian => bytes 4d 3c 2b 1a
                if bom == b"\x4d\x3c\x2b\x1a":
                    endian = "<"
                elif bom == b"\x1a\x2b\x3c\x4d":
                    endian = ">"
                else:
                    endian = "<"
            elif btype == 1:  # IDB
                linktype, _reserved, _snaplen = struct.unpack(endian + "HHI", body[:8])
                linktypes.append(linktype)
            elif btype == 6:  # EPB
                iface_id, ts_high, ts_low, caplen, _pktlen = struct.unpack(endian + "IIIII", body[:20])
                pkt = body[20 : 20 + caplen]
                ts = (ts_high << 32) | ts_low
                packets.append((ts, pkt))
        return linktypes, packets

# ---------------- Bluetooth HCI/L2CAP ----------------

def iter_hci_h4_with_phdr(packets):
    # PHDR is 4 bytes, then H4 packet
    for ts, raw in packets:
        if len(raw) < 5:
            continue
        yield ts, raw[4:]  # drop PHDR

def parse_acl(h4):
    if not h4 or h4[0] != 0x02 or len(h4) < 5:
        return None
    handle_pb_bc = h4[1] | (h4[2] << 8)
    handle = handle_pb_bc & 0x0FFF
    pb = (handle_pb_bc >> 12) & 0x3
    dlen = h4[3] | (h4[4] << 8)
    payload = h4[5 : 5 + dlen]
    return handle, pb, payload

def reassemble_l2cap(ts_h4_iter):
    bufs = defaultdict(bytearray)
    expected = defaultdict(lambda: None)

    for ts, h4 in ts_h4_iter:
        acl = parse_acl(h4)
        if not acl:
            continue
        handle, pb, payload = acl

        if pb == 2:  # start of L2CAP packet
            if len(payload) < 4:
                continue
            l2len = payload[0] | (payload[1] << 8)
            cid = payload[2] | (payload[3] << 8)
            total = 4 + l2len
            bufs[handle] = bytearray(payload)
            expected[handle] = total
            if len(bufs[handle]) >= total:
                pkt = bytes(bufs[handle][:total])
                bufs[handle].clear()
                expected[handle] = None
                yield ts, cid, pkt[4:total]
        else:  # continuation
            if expected[handle] is None:
                continue
            bufs[handle].extend(payload)
            total = expected[handle]
            if len(bufs[handle]) >= total:
                pkt = bytes(bufs[handle][:total])
                bufs[handle].clear()
                expected[handle] = None
                cid = pkt[2] | (pkt[3] << 8)
                yield ts, cid, pkt[4:total]

# ---------------- DualSense touch decode ----------------

@dataclass
class TouchPt:
    t: float
    x: int
    y: int
    down: int
    fid: int

def decode_ds_touch(four_bytes):
    """DS4/DualSense 12-bit packing: [b0,b1,b2,b3] => active, finger_id, x, y"""
    b0, b1, b2, b3 = four_bytes
    active = (b0 & 0x80) == 0  # bit7 set => not touching
    fid = b0 & 0x7F
    x = b1 | ((b2 & 0x0F) << 8)
    y = (b2 >> 4) | (b3 << 4)
    return active, fid, x, y

def extract_touch_points(pcap_path, touch_offset=34, cid_interrupt=0x0042):
    linktypes, packets = read_pcapng_packets(pcap_path)
    if not linktypes or linktypes[0] != 201:
        raise RuntimeError(f"Unexpected linktype(s) {linktypes}. Expected 201 (Bluetooth HCI H4 with PHDR).")

    # HID interrupt frames: L2CAP CID 0x0042, payload starts with 0xA1 0x31 ...
    pts = []
    t0 = None

    for ts_raw, cid, payload in reassemble_l2cap(iter_hci_h4_with_phdr(packets)):
        if cid != cid_interrupt:
            continue
        if len(payload) != 79:
            continue
        if payload[0] != 0xA1 or payload[1] != 0x31:
            continue

        if t0 is None:
            t0 = ts_raw
        t = (ts_raw - t0) / 1e6  # capture uses microsecond-ish ticks in this file

        # touch packet at (touch_offset): counter (1) + touch1 (4) + touch2 (4)
        o = touch_offset
        if o + 1 + 4 > len(payload):
            continue
        active, fid, x, y = decode_ds_touch(payload[o + 1 : o + 5])
        down = 1 if active else 0
        if down:
            pts.append(TouchPt(t=t, x=x, y=y, down=down, fid=fid))

    if not pts:
        raise RuntimeError("No touch points extracted. If your capture differs, you may need a different offset/CID/report.")
    return pts

# ---------------- outputs ----------------

def write_csv(pts, out_path):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("t,x,y,down,fid\n")
        for p in pts:
            f.write(f"{p.t:.6f},{p.x},{p.y},{p.down},{p.fid}\n")

def save_full_trail_png(pts, out_path):
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    plt.figure(figsize=(10, 6))
    plt.plot(xs, ys, ".", markersize=1)
    plt.gca().invert_yaxis()
    plt.title("DualSense touch trail")
    plt.xlabel("X")
    plt.ylabel("Y")
    plt.savefig(out_path, dpi=200)
    plt.close()

def save_stroke_montage_png(pts, out_path, cols=7):
    if Image is None:
        return

    # segment strokes: break when finger id changes or time gap is large
    strokes = []
    cur = []
    last = None
    for p in pts:
        if last is None:
            cur = [p]
        else:
            if p.fid != last.fid or (p.t - last.t) > 0.05:
                if len(cur) > 10:
                    strokes.append(cur)
                cur = [p]
            else:
                cur.append(p)
        last = p
    if cur and len(cur) > 10:
        strokes.append(cur)

    def stroke_to_img(stroke, size=(256, 256), pad=10):
        xs = [q.x for q in stroke]
        ys = [q.y for q in stroke]
        xmin, xmax = min(xs), max(xs)
        ymin, ymax = min(ys), max(ys)
        w = max(xmax - xmin, 1)
        h = max(ymax - ymin, 1)
        scale = min((size[0] - 2 * pad) / w, (size[1] - 2 * pad) / h)
        img = Image.new("L", size, 255)
        draw = ImageDraw.Draw(img)
        pts2 = [(pad + (q.x - xmin) * scale, pad + (q.y - ymin) * scale) for q in stroke]
        for i in range(1, len(pts2)):
            draw.line([pts2[i - 1], pts2[i]], fill=0, width=2)
        return img

    imgs = [stroke_to_img(s) for s in strokes]
    if not imgs:
        return
    rows = math.ceil(len(imgs) / cols)
    tw, th = imgs[0].size
    mont = Image.new("L", (cols * tw, rows * th), 255)
    for i, img in enumerate(imgs):
        r, c = divmod(i, cols)
        mont.paste(img, (c * tw, r * th))
    mont.save(out_path)

def animate(pts):
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]

    fig, ax = plt.subplots()
    ax.set_title("DualSense touch replay")
    ax.set_xlabel("X")
    ax.set_ylabel("Y")
    ax.set_xlim(min(xs), max(xs))
    ax.set_ylim(max(ys), min(ys))  # invert Y
    line, = ax.plot([], [], marker=".", linestyle="-")
    time_text = ax.text(0.02, 0.98, "", transform=ax.transAxes, va="top")

    # timeline: ~100 fps
    dt = 0.01
    tmax = pts[-1].t
    timeline = [i * dt for i in range(int(tmax / dt) + 1)]
    i_pt = 0
    trail_x, trail_y = [], []

    def init():
        line.set_data([], [])
        time_text.set_text("")
        return line, time_text

    def update(frame_t):
        nonlocal i_pt
        while i_pt < len(pts) and pts[i_pt].t <= frame_t:
            trail_x.append(pts[i_pt].x)
            trail_y.append(pts[i_pt].y)
            i_pt += 1
        line.set_data(trail_x, trail_y)
        time_text.set_text(f"t={frame_t:0.2f}s  points={i_pt}/{len(pts)}")
        return line, time_text

    FuncAnimation(fig, update, frames=timeline, init_func=init, interval=int(dt * 1000), blit=True, repeat=False)
    plt.show()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pcap", help="pcapng/pcap containing DLT=201 Bluetooth HCI H4 with PHDR")
    ap.add_argument("--touch-offset", type=int, default=34, help="touch packet start offset inside report payload (default: 34 for this capture)")
    ap.add_argument("--csv", default="touch_points.csv", help="output CSV path")
    ap.add_argument("--trail-png", default="touch_trail.png", help="output full-trail PNG path")
    ap.add_argument("--montage-png", default="strokes_montage.png", help="output strokes montage PNG path")
    ap.add_argument("--animate", action="store_true", help="show matplotlib animation")
    args = ap.parse_args()

    pts = extract_touch_points(args.pcap, touch_offset=args.touch_offset)
    print(f"[OK] extracted {len(pts)} touch points; t in [0, {pts[-1].t:0.3f}] s")

    write_csv(pts, args.csv)
    save_full_trail_png(pts, args.trail_png)
    save_stroke_montage_png(pts, args.montage_png)

    print(f"[OK] wrote: {args.csv}")
    print(f"[OK] wrote: {args.trail_png}")
    if Image is not None:
        print(f"[OK] wrote: {args.montage_png}")

    if args.animate:
        animate(pts)

if __name__ == "__main__":
    main()
