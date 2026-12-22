[← Back to index](../../README.md)

# ⭐ Chifoumi - 404CTF 2026

- **Event**: 404CTF 2026
- **Category**: Audio Steganography
- **Flag**: `404CTF{V!v3_F0ur!3r}`

> *Il paraît que Fourier nous a laissé un message, mais on ne parvient pas à comprendre ce qu'il raconte !*

---

## Provided Files

- `message_secret.wav` - Audio signal encoding the hidden message

## Analysis & Approach

### 1. Spectrogram Inspection

We start by visualizing `message_secret.wav` with `bd-like.py` (interactive spectrogram) and `fourrier.py` (multi-resolution comparison):

```bash
source venv/bin/activate
python3 fourrier.py
```

With `nperseg = 1024`, **20 distinct time blocks** (~100 ms each) stand out, each containing multiple simultaneous tones between 1500 Hz and 4500 Hz.

![Multi-resolution analysis](screen2.png)

### 2. Identifying the Encoding

The active frequencies in each block are multiples of 500 Hz (7 tones = 7-bit ASCII):

| Frequency | Bit |
| :---: | :---: |
| 1500 Hz | bit 0 |
| 2000 Hz | bit 1 |
| 2500 Hz | bit 2 |
| 3000 Hz | bit 3 |
| 3500 Hz | bit 4 |
| 4000 Hz | bit 5 |
| 4500 Hz | bit 6 |

### 3. Bit-Order Trap

Naive mapping (lowest frequency = LSB) produces gibberish. Testing all 4 bit/time orientations in `subtil.py` reveals that **the highest frequency (4500 Hz) is the LSB**:

```text
TEST 1 : Temps Normal / Bits Normaux   -> ...a.1.o5B7f}1.W'Bf'
TEST 2 : Temps Normal / Bits Inversés  -> 404CTF{V!v3_F0ur!3r   <-- FLAG
TEST 3 : Temps Inversé / Bits Normaux  -> 'fB'W.1}f7B5o.1.a...
TEST 4 : Temps Inversé / Bits Inversés -> r3!ru0F_3v!V{.FTC404
```

## Solution

```bash
python3 subtil.py
```

Output flag: `404CTF{V!v3_F0ur!3r}`

![Flag](flag.png)

## Scripts

| File | Role |
| :--- | :--- |
| `fourrier.py` | 6-resolution spectrogram comparison to inspect the signal |
| `bd-like.py` | Interactive spectrogram with `nperseg` slider |
| `decode-audio.py` | Initial energy-based frequency detection experiment |
| `subtil.py` | **Final solver**: tests all 4 bit/time combinations |
| `final-decode.py` | Earlier attempt with hardcoded timings |

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```
