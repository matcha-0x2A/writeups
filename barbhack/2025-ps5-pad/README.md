[← Back to index](../../README.md)

# ⭐ 2025 - PS5 Pad (DualSense Touchpad)

- **Event**: [Barb'hack](https://www.barbhack.fr/) (2025)
- **Category**: USB / Bluetooth HID Data Analysis
- **Challenge Author**: [JacksonKyosh](https://gitlab.com/JacksonKyosh)

## Overview

Only `wireless_shark.pcap` was provided (no challenge description, hints, or extra files). The goal is to analyze the raw capture from a **Sony DualSense (PS5)** controller and recover the `bRb{...}` flag.

## Analysis & Approach

Inspecting the capture reveals Bluetooth HCI H4 frames with PHDR (`DLT=201`) carrying HID reports from the DualSense controller.

Using `dualsense_touch_replay.py`:
1. **Parse `pcapng` & HCI/L2CAP**: Read the `pcapng` blocks, strip the 4-byte PHDR, and reassemble L2CAP packets from HCI ACL frames.
2. **Filter DualSense HID Input**: Extract frames on the HID interrupt channel (`CID 0x0042`), HID Input (`0xA1`), report ID `0x31`.
3. **Decode Touchpad Coordinates**: Unpack finger #1 12-bit coordinates (`X` in `0..1919`, `Y` in `0..1079`) and touch-down state (`down`).
4. **Replay & Visualize**: Export the touch events to CSV (`touch.csv`) and render both the full trail and a per-stroke montage (`touch_trail.png`, `strokes_montage.png`).

## Usage

```bash
python3 dualsense_touch_replay.py wireless_shark.pcap --animate
# Or export CSV + PNGs directly:
python3 dualsense_touch_replay.py wireless_shark.pcap --csv touch.csv
```

## Solution

Replaying the touchpad strokes separates each drawn character cleanly, revealing the `bRb{...}` flag written on the DualSense touchpad:

![Strokes montage](strokes_montage.png)

<details>
<summary>Full raw touch trail</summary>

![DualSense touch trail](touch_trail.png)

</details>

## Related Tool

- **[hid-waterfall](https://gitlab.com/ma-tcha/hid-waterfall)** - Real-time visual oscilloscope / waterfall for USB HID reports (includes DualSense IN/OUT profiles and Cynthion/Packetry support) to quickly spot changing bytes, counters, IMU noise, and touchpad/input offsets without knowing the protocol beforehand.
