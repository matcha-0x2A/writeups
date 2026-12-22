"""
CPA attack on AES-128 with desynchronized traces.
1. Align traces via FFT cross-correlation with part1 average template
2. CPA (GPU via CuPy if available, else parallel CPU via fork-shared globals)
"""
import numpy as np
from Crypto.Cipher import AES
from multiprocessing import Pool
import time
import os

try:
    import torch
    HAS_GPU = torch.cuda.is_available()
except ImportError:
    HAS_GPU = False

SBOX = np.array([
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
], dtype=np.uint8)
HW = np.array([bin(i).count('1') for i in range(256)], dtype=np.float32)

DATA_DIR = os.path.join(os.path.dirname(__file__), 'la-boite-de-biot-2')
PART1_TRACES = os.path.join(os.path.dirname(__file__), '..', '2026-la-boite-de-biot-part1-2',
                            'la-boite-de-biot-1', 'traces.npy')


def align_traces(traces2, template):
    """Align each trace in traces2 to template via FFT cross-correlation."""
    n, s = traces2.shape
    F_tmpl = np.fft.rfft(template)
    aligned = np.empty_like(traces2)
    for i in range(0, n, 500):
        batch = traces2[i:i+500]
        F_batch = np.fft.rfft(batch, axis=1)
        xcorr = np.abs(np.fft.irfft(np.conj(F_tmpl)[None, :] * F_batch, n=s, axis=1))
        offsets = np.argmax(xcorr, axis=1)
        for j, off in enumerate(offsets):
            aligned[i+j] = np.roll(batch[j], -int(off))
    return aligned


def cpa_byte_gpu(b, tc_gpu, ts_gpu, pt_col, n):
    """CPA for one key byte on GPU (PyTorch)."""
    all_kg = np.arange(256, dtype=np.uint16)
    hw_all = HW[SBOX[pt_col[:, None] ^ all_kg[None, :]]].astype(np.float32)  # (n, 256)
    hw_t = torch.from_numpy(hw_all).cuda()
    hw_c = hw_t - hw_t.mean(dim=0)
    hw_std = hw_t.std(dim=0, unbiased=False)
    valid = hw_std > 0
    cov_all = (hw_c[:, valid].T @ tc_gpu) / n      # (n_valid, s) GPU matmul
    corr_all = cov_all.abs() / (hw_std[valid, None] * ts_gpu[None, :] + 1e-10)
    best_in_valid = int(corr_all.max(dim=1).values.argmax())
    best_kg = int(torch.where(valid)[0][best_in_valid])
    best_corr = float(corr_all[best_in_valid].max())
    return best_kg, best_corr


# Fork-shared globals for multiprocessing (no pickling of large arrays)
_tc_shared = None
_ts_shared = None
_pt_shared = None
_n_shared = None


def _worker_init(tc, ts, pt, n):
    global _tc_shared, _ts_shared, _pt_shared, _n_shared
    _tc_shared, _ts_shared, _pt_shared, _n_shared = tc, ts, pt, n


def _cpa_worker(b):
    pt_col = _pt_shared[:, b].astype(np.uint16)
    all_kg = np.arange(256, dtype=np.uint16)
    hw_all = HW[SBOX[pt_col[:, None] ^ all_kg[None, :]]].astype(np.float32)
    hw_c = hw_all - hw_all.mean(axis=0)
    hw_std = hw_all.std(axis=0)
    valid = hw_std > 0
    cov_all = (hw_c[:, valid].T @ _tc_shared) / _n_shared
    corr_all = np.abs(cov_all) / (hw_std[valid, None] * _ts_shared[None, :] + 1e-10)
    best_in_valid = int(corr_all.max(axis=1).argmax())
    best_kg = int(np.where(valid)[0][best_in_valid])
    return b, best_kg, float(corr_all[best_in_valid].max())


def main():
    if HAS_GPU:
        print(f"GPU mode: {torch.cuda.get_device_name(0)}")
    else:
        print("CPU mode: no CUDA GPU, using numpy/BLAS + multiprocessing")

    print("Loading part1 traces (template)...")
    t1 = np.load(PART1_TRACES).astype(np.float32)
    template = t1.mean(axis=0)

    print("Loading part2 traces...")
    traces2 = np.load(os.path.join(DATA_DIR, '404_EM.npz'))['traces'].astype(np.float32)
    print(f"  {traces2.shape}")

    t0 = time.perf_counter()
    print("Aligning traces via FFT template matching...")
    aligned = align_traces(traces2, template)
    tc = aligned - aligned.mean(axis=0)
    ts = aligned.std(axis=0); ts[ts == 0] = 1e-10
    print(f"  alignment: {time.perf_counter() - t0:.2f}s")

    print("Loading plaintexts...")
    with open(os.path.join(DATA_DIR, 'plaintexts.txt')) as f:
        lines = f.read().splitlines()
    n = traces2.shape[0]
    pt = np.array([list(bytes.fromhex(l)) for l in lines[:n]], dtype=np.uint8)

    print(f"CPA on {n} traces, 16 bytes...")
    t1 = time.perf_counter()
    key = []

    if HAS_GPU:
        tc_gpu = torch.from_numpy(tc).cuda()
        ts_gpu = torch.from_numpy(ts).cuda()
        for b in range(16):
            kg, corr = cpa_byte_gpu(b, tc_gpu, ts_gpu, pt[:, b].astype(np.uint16), n)
            key.append(kg)
            print(f"  byte {b:2d}: 0x{kg:02x}  (corr={corr:.4f})", flush=True)
    else:
        # 16 bytes in parallel, fork shares tc/ts/pt without copying
        ncpus = min(16, os.cpu_count() or 4)
        with Pool(ncpus, initializer=_worker_init, initargs=(tc, ts, pt, n)) as pool:
            results = sorted(pool.map(_cpa_worker, range(16)))
        for b, kg, corr in results:
            key.append(kg)
            print(f"  byte {b:2d}: 0x{kg:02x}  (corr={corr:.4f})", flush=True)
    print(f"  CPA: {time.perf_counter() - t1:.2f}s  |  total: {time.perf_counter() - t0:.2f}s")

    key_bytes = bytes(key)
    print(f"\nK0: {key_bytes.hex()}")

    with open(os.path.join(DATA_DIR, 'message_chiffré.txt')) as f:
        ct_hex = f.read().strip()
    ct = bytes.fromhex(ct_hex)
    cipher = AES.new(key_bytes, AES.MODE_ECB)
    pt_msg = cipher.decrypt(ct)
    print(f"Ciphertext: {ct_hex[:32]}...")
    print(f"Plaintext (hex): {pt_msg.hex()}")
    try:
        print(f"Plaintext (utf8): {pt_msg.decode()}")
    except Exception:
        print(f"Plaintext (latin1): {pt_msg.decode('latin1')}")


if __name__ == "__main__":
    main()
