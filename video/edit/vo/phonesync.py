"""Use a phone recording as the voice, with the laptop take (which has the teleprompter labels) as the timing reference.

Record both at once: Audacity + teleprompter on the laptop as usual, the phone's voice recorder running alongside.
Then, from video/edit:

    .venv\\Scripts\\python -m vo.phonesync rec\\part0.wav rec\\part0_phone.m4a
    .venv\\Scripts\\python -m vo.run all rec\\part0_phone.wav

It finds where the phone recording sits against the laptop one by matching their sound (several windows across the
take, so the two devices' slightly different clocks get corrected too), and writes rec/part0_phone.wav on the laptop
take's timeline plus a copy of its labels. The phone can start before or after Audacity; a clap at the start helps
but isn't needed."""
import json, os, shutil, subprocess, sys, wave

import numpy as np

SR = 48000      # output sample rate (and what the files are decoded to)
AN = 8000       # analysis rate
WIN = 12.0      # seconds per matching window
MIN_SHARP = 15.0 # correlation peak height over its spread; below this the two recordings are not the same take


def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def _down(x, sr):
    k = max(1, sr // AN)
    n = len(x) // k
    return x[: n * k].reshape(n, k).mean(1)


def _gcc_phat(ref, sig):
    """-> (position of ref inside sig in samples, peak sharpness), by phase-only cross-correlation (ignores loudness
    and tone differences; the peak stays sharp under clock drift, unlike a sample-by-sample comparison)."""
    n = 1 << int(np.ceil(np.log2(len(ref) + len(sig))))
    R = np.fft.rfft(sig, n) * np.conj(np.fft.rfft(ref, n))
    R /= np.abs(R) + 1e-12
    cc = np.fft.irfft(R, n)
    k = int(np.argmax(cc))
    lag = k if k < n // 2 else k - n
    # sub-sample peak by parabola
    y0, y1, y2 = cc[(k - 1) % n], cc[k], cc[(k + 1) % n]
    den = y0 - 2 * y1 + y2
    return lag + (0.5 * (y0 - y2) / den if den else 0.0), float(y1 / (np.std(cc) + 1e-12))


def estimate(ref, phone, sr=SR):
    """-> {"offset": s, "ppm": clock difference, "confidence": correlation peak sharpness (over 15 = same take), "points": [(t_ref, t_phone)]}.
    Phone time = (reference time + offset) * (1 + ppm/1e6). Raises ValueError if they aren't the same take."""
    r, p = _down(ref, sr), _down(phone, sr)
    dur = len(r) / AN
    win = min(WIN, dur * 0.5)
    count = int(min(12, max(2, dur // 30)))
    centers = np.linspace(0.12, 0.88, count) * dur if count > 1 else [dur / 2]
    pts, confs = [], []
    for c in centers:
        a = int(max(0, (c - win / 2)) * AN)
        seg = r[a: a + int(win * AN)]
        if np.abs(seg).max() < 1e-4:
            continue
        pos, sharp = _gcc_phat(seg, p)   # where this window of the laptop take sits in the phone recording
        if pos < 0 or pos + len(seg) > len(p) or sharp < MIN_SHARP:
            continue
        half = len(seg) / 2 / AN             # pair the windows' middles: drift makes the match fit best there
        pts.append((a / AN + half, pos / AN + half)); confs.append(sharp)
    if not pts:
        raise ValueError("the phone recording does not match the laptop take (no part of it lines up)")
    t = np.array([q[0] for q in pts]); tp = np.array([q[1] for q in pts])
    if len(pts) >= 2 and t.max() - t.min() > 20:
        slope, icpt = np.polyfit(t, tp, 1)
        # one bad window shouldn't steer the fit: refit without points far off the line
        res = np.abs(tp - (slope * t + icpt))
        keep = res < max(0.01, 3 * np.median(res))
        if keep.sum() >= 2:
            slope, icpt = np.polyfit(t[keep], tp[keep], 1)
    else:
        slope, icpt = 1.0, float(np.median(tp - t))
    return {"offset": float(icpt / slope), "ppm": float((slope - 1) * 1e6), "confidence": float(np.median(confs)),
            "points": [(float(a), float(b)) for a, b in pts]}


def place(phone, est, n, sr=SR):
    """The phone audio resampled onto the reference timeline: n samples, silence where the phone has nothing."""
    t = np.arange(n, dtype=np.float64) / sr
    tau = (t + est["offset"]) * (1 + est["ppm"] * 1e-6)
    return np.interp(tau * sr, np.arange(len(phone)), phone, left=0.0, right=0.0).astype(np.float32)


def sync_files(ref_path, phone_path):
    """-> (path of <ref>_phone.wav, estimate). Copies <ref>.labels.json to <ref>_phone.labels.json."""
    stem = os.path.splitext(ref_path)[0]
    labels = stem + ".labels.json"
    if not os.path.exists(labels):
        raise FileNotFoundError(f"{labels}: no teleprompter labels for this take (record it with the teleprompter)")
    ref, phone = decode(ref_path), decode(phone_path)
    est = estimate(ref, phone)
    out = place(phone, est, len(ref))
    path = stem + "_phone.wav"
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
    shutil.copyfile(labels, stem + "_phone.labels.json")
    return path, est


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    path, est = sync_files(sys.argv[1], sys.argv[2])
    late = "after" if est["offset"] > 0 else "before"
    print(f"phone started {abs(est['offset']):.2f} s {late} the laptop take, clocks differ by {est['ppm']:+.0f} ppm, "
          f"match {est['confidence']:.2f} over {len(est['points'])} windows")
    print(f"wrote {path}  ->  now run: .venv\\Scripts\\python -m vo.run all {path}")


if __name__ == "__main__":
    main()
