[← Back to index](../../README.md)

# ⭐ La boîte de Biot [2/2] - 404CTF 2026

- **Event**: 404CTF 2026
- **Category**: Hardware (Side-Channel / Desynchronized CPA)
- **Authors**: Triw & Saywess (with v1t0)
- **Flag**: `404CTF{MaIs_C3sT_tr0p_Cr2sy_lt5_soO00Oo_fUn_Br3v0!}`

---

## Overview

After recovering the first key, the Arduino starts malfunctioning: the encryption key changed, and the EM traces are no longer synchronized. The goal is to realign the traces, recover the new key, and decrypt the ciphertext.

**Provided files** (large trace/plaintext datasets omitted from git):
- `la-boite-de-biot-2/404_EM.npz` - 9,000 EM traces, shape `(9000, 25002)`, `int16`
- `la-boite-de-biot-2/plaintexts.txt` - 1,000,000 plaintexts in hex (only the first 9,000 match the 9,000 traces)
- `la-boite-de-biot-2/message_chiffré.txt` - 64-byte AES-128-ECB ciphertext

**Prerequisite**: Part 1 traces in `../2026-la-boite-de-biot-part1-2/la-boite-de-biot-1/traces.npy` (used to build the reference alignment template).

## Root Cause & Alignment

### Symptom
Running CPA directly on the raw traces yields correlations around `0.048` (indistinguishable from noise) and pairwise trace correlation around `-0.03`, compared to `0.96` in Part 1.

### Cause: Trigger Jitter / Desynchronization
The acquisition trigger shifted randomly on each capture, so each trace starts at a different time offset within the AES execution.

### Fix: FFT Cross-Correlation Alignment
Using the **mean trace from Part 1** as a synchronous reference template, each trace in Part 2 is aligned via FFT cross-correlation:

```text
xcorr = IFFT(conj(FFT(template)) * FFT(trace))
offset = argmax(|xcorr|)
aligned_trace = roll(trace, -offset)
```

After alignment, pairwise trace correlation rises back to `0.967` and per-sample standard deviation jumps from `2.5` to `83`.

## CPA Attack (Vectorized CPU / GPU)

With aligned traces, standard first-round CPA (`HW(SBOX[pt[b] XOR kg])`) is executed via a vectorized SGEMM `(256, 9000) @ (9000, 25002)` per key byte:
- **GPU (PyTorch CUDA)**: ~1 ms per byte
- **CPU (NumPy/BLAS + `multiprocessing.Pool`)**: parallelized across bytes using fork-shared globals (Linux copy-on-write, zero array copies)

## Solution

- **Recovered Key (`K0`)**: `54656c65636f6d2d5375645061726973` (`Telecom-SudParis` in ASCII, correlation peaks between `0.35` and `0.47`)
- **Decryption**: AES-128-ECB
- **Flag**: `404CTF{MaIs_C3sT_tr0p_Cr2sy_lt5_soO00Oo_fUn_Br3v0!}`

## Usage

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Optional (recommended): install PyTorch with CUDA for GPU acceleration
pip install torch --index-url https://download.pytorch.org/whl/cu128

python3 cpa.py
```
