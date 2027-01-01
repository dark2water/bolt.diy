"""Make the sound from timing.json: out/score.wav, 48 kHz stereo.

Every sound starts on the "t" of its event. Tails that run past the end wrap around to the
start, so the sound loops as cleanly as the picture. Same input, same file: the noise is seeded.
"""
import json, pathlib, re, subprocess, wave
import imageio_ffmpeg
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'out'
SR = 48000
TARGET_LUFS, PEAK_DB = -16.0, -2.0


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)        # MIDI note number to frequency


def seconds(x):
    return np.arange(int(round(x * SR))) / SR


def pad(e, rng):
    """Soft chord. Fades in over 0.25 s, holds for "len", fades out over 0.6 s."""
    attack, release = .25, .6
    t, out = seconds(e['len'] + release), 0
    for note in np.atleast_1d(e['note']):
        for cents in (-5, 5):                   # two voices, slightly apart: wider and warmer
            f = hz(note) * 2 ** (cents / 1200)
            for k in range(1, 7):
                out = out + np.sin(2 * np.pi * f * k * t + rng.uniform(0, 2 * np.pi)) / k ** 2.2
    env = np.clip(t / attack, 0, 1) * np.clip((e['len'] + release - t) / release, 0, 1)
    return .16 * out * np.sin(env * np.pi / 2) ** 2


def impact(e, rng):
    """A round thump: the pitch falls onto the note, with a short click on the very first sample."""
    t = seconds(.7)
    f = hz(e['note'])
    phase = 2 * np.pi * (f * t + 1.6 * f * .035 * (1 - np.exp(-t / .035)))
    body = np.sin(phase) * np.exp(-t / .13) + .3 * np.sin(2 * phase) * np.exp(-t / .06)
    click = rng.normal(0, 1, len(t)) * np.exp(-t / .004)
    fade = np.clip((t[-1] - t) / .05, 0, 1)
    return (body + .35 * click) * fade


KINDS = {'pad': pad, 'impact': impact}


def loudness(x):
    """Integrated loudness in LUFS, measured by ffmpeg on two passes of the loop."""
    pcm = np.tile(x, (2, 1)).astype('<f4').tobytes()
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-f', 'f32le', '-ar', str(SR),
                        '-ac', '2', '-i', '-', '-af', 'ebur128', '-f', 'null', '-'],
                       input=pcm, capture_output=True, check=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr.decode())[-1])


def main():
    timing = json.loads((ROOT / 'timing.json').read_text())
    n = int(round(timing['duration'] * SR))
    mix = np.zeros((n, 2))
    for i, e in enumerate(timing['events']):
        if e['kind'] not in KINDS:
            raise SystemExit(f"event {i}: unknown kind {e['kind']!r}, use one of {sorted(KINDS)}")
        mono = KINDS[e['kind']](e, np.random.default_rng(i)) * e.get('gain', 1)
        a = (e.get('pan', 0) + 1) * np.pi / 4   # -1 left, 1 right, same power everywhere
        at = (int(round(e['t'] * SR)) + np.arange(len(mono))) % n
        np.add.at(mix, at, np.column_stack([mono * np.cos(a), mono * np.sin(a)]))

    ceiling = 10 ** (PEAK_DB / 20)
    for _ in range(4):                          # raise to the target, round off the peaks, again
        mix *= 10 ** ((TARGET_LUFS - loudness(mix)) / 20)
        mix = ceiling * np.tanh(mix / ceiling)
    OUT.mkdir(exist_ok=True)
    with wave.open(str(OUT / 'score.wav'), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.round(mix * 32767).astype('<i2').tobytes())
    print(f"wrote out/score.wav: {len(timing['events'])} events, {loudness(mix):.1f} LUFS, "
          f"peak {20 * np.log10(np.abs(mix).max()):.1f} dBFS")


if __name__ == '__main__':
    main()
