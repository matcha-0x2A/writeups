[← Back to index](../../README.md)

# ⭐ La boîte de Biot [1/2] - 404CTF 2026

- **Event**: 404CTF 2026
- **Category**: Hardware (Side-Channel / CPA)
- **Authors**: Triw & Saywess (with v1t0)
- **Flag**: `404CTF{OhWoah_Thls-1s-Ju57_S1Mp1e_CpA_ChaI1eNg3}`

---

## Overview

An acquisition setup captures electromagnetic (EM) traces from an Arduino running AES-128. The goal is to recover the secret key `K0` and decrypt the provided ciphertext.

**Provided files** (large trace/plaintext datasets omitted from git):
- `la-boite-de-biot-1/traces.npy` - 2,000 EM traces, shape `(2000, 25002)`, `int16`
- `la-boite-de-biot-1/plaintexts.txt` - 2,000 plaintexts in hex (16 bytes each)
- `la-boite-de-biot-1/message_chiffré.txt` - 64-byte AES-128-ECB ciphertext

## Analysis & Approach: First-Round CPA

The attack targets the **first round** of AES-128: after initial `AddRoundKey` and `SubBytes`, power/EM leakage correlates with the **Hamming Weight** of `SBOX[plaintext[b] XOR key[b]]`.

For each key byte `b` in `0..15`:
1. For each key guess `kg` in `0..255`, compute `HW(SBOX[pt[i][b] XOR kg])` across all 2,000 traces.
2. Compute the Pearson correlation between this Hamming Weight vector and every time sample.
3. Select the guess with the highest absolute correlation peak.

To keep it fast, trace mean and standard deviation are precomputed once, reducing each hypothesis to a vectorized matrix dot product (`h_c @ traces_centered`).

## Solution

- **Recovered Key (`K0`)**: `5673316275d95f8d2d1c7b5e2f6047ee` (correlation peaks between `0.34` and `0.50`)
- **Decryption**: AES-128-ECB (PKCS#7 padded)
- **Flag**: `404CTF{OhWoah_Thls-1s-Ju57_S1Mp1e_CpA_ChaI1eNg3}`

## Usage

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 cpa.py
```
