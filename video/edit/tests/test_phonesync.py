"""Phone recording synced onto the laptop take (which carries the teleprompter labels)."""
import json
import wave

import numpy as np
import pytest

from vo.phonesync import SR, estimate, place, sync_files

rng = np.random.default_rng(0)


def speechish(sec, sr=SR, seed=0):
    """Bursts of filtered noise with pauses: enough structure to line up, like speech."""
    r = np.random.default_rng(seed)
    x = np.zeros(int(sec * sr), np.float32)
    t = 0.0
    while t < sec - 1:
        d = r.uniform(0.3, 1.2)
        n = int(d * sr)
        i = int(t * sr)
        burst = np.convolve(r.normal(0, 1, n), np.ones(8) / 8, "same") * np.hanning(n)
        x[i:i + n] += burst[: len(x) - i].astype(np.float32) * r.uniform(0.2, 0.6)
        t += d + r.uniform(0.15, 0.8)
    return x


def phone_version(ref, offset, ppm=0.0, gain=0.5, noise=0.01, seed=1):
    """What the phone would hear: the same sound starting `offset` s later on its own clock (offset < 0: the phone
    started first), a clock running ppm fast, different gain and tone, its own hiss."""
    n = len(ref)
    t_ref = np.arange(int(n * (1 + ppm * 1e-6)) + int(abs(offset) * SR) + SR) / SR
    # phone sample k is at reference time (k / SR) / (1 + ppm) - offset ... built by interpolation
    src_t = t_ref / (1 + ppm * 1e-6) - offset
    y = np.interp(src_t, np.arange(n) / SR, ref, left=0, right=0)
    y = np.convolve(y, [0.6, 0.3, 0.1], "same") * gain
    return (y + np.random.default_rng(seed).normal(0, noise, len(y))).astype(np.float32)


@pytest.mark.parametrize("offset", [0.0, 1.7, -2.3])
def test_offset_found_whichever_device_started_first(offset):
    ref = speechish(60)
    est = estimate(ref, phone_version(ref, offset))
    assert abs(est["offset"] - offset) < 0.005


def test_clock_drift_found():
    ref = speechish(240)
    est = estimate(ref, phone_version(ref, 0.8, ppm=120))
    assert abs(est["ppm"] - 120) < 25


def test_placed_phone_lines_up_with_the_laptop_take_start_to_end():
    ref = speechish(240)
    ph = phone_version(ref, 1.2, ppm=-90, gain=0.3)
    out = place(ph, estimate(ref, ph), len(ref))
    assert len(out) == len(ref)
    for at in (5.0, 120.0, 230.0):   # still in step at the end, after drift correction
        i = int(at * SR)
        a, b = ref[i:i + SR], out[i:i + SR]
        lag = np.argmax(np.correlate(b, a[200:-200], "valid")) - 200
        assert abs(lag) <= int(0.004 * SR), (at, lag)


def test_phone_shorter_than_the_take_is_padded_with_silence():
    ref = speechish(60)
    ph = phone_version(ref, 0.5)[: 40 * SR]
    out = place(ph, estimate(ref, ph), len(ref))
    assert len(out) == len(ref) and np.abs(out[-5 * SR:]).max() == 0


def test_unrelated_recording_is_refused():
    with pytest.raises(ValueError, match="does not match"):
        estimate(speechish(60, seed=3), speechish(60, seed=9))


def write_wav(path, x, sr=SR):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def test_sync_files_writes_a_take_the_pipeline_can_use(tmp_path):
    ref = speechish(60)
    write_wav(tmp_path / "part0.wav", ref)
    json.dump({"labels": [[0.1, "V001"], [20.0, "V002"]]}, open(tmp_path / "part0.labels.json", "w"))
    write_wav(tmp_path / "phone.wav", phone_version(ref, 2.0), sr=44100 if False else SR)
    out, info = sync_files(str(tmp_path / "part0.wav"), str(tmp_path / "phone.wav"))
    assert out.endswith("part0_phone.wav")
    assert json.load(open(tmp_path / "part0_phone.labels.json"))["labels"] == [[0.1, "V001"], [20.0, "V002"]]
    with wave.open(out) as w:
        assert w.getnframes() == len(ref) and w.getframerate() == SR and w.getnchannels() == 1
    assert abs(info["offset"] - 2.0) < 0.005


def test_sync_files_without_labels_says_so(tmp_path):
    ref = speechish(30)
    write_wav(tmp_path / "part0.wav", ref)
    write_wav(tmp_path / "phone.wav", phone_version(ref, 0.3))
    with pytest.raises(FileNotFoundError, match="labels"):
        sync_files(str(tmp_path / "part0.wav"), str(tmp_path / "phone.wav"))
