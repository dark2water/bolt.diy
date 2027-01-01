"""Check the finished out/film.mp4 against timing.json. Exit code 1 if anything fails.

It measures the file people will watch, not the parts it was made from.
"""
import json, pathlib, re, subprocess, sys
import imageio_ffmpeg
import numpy as np
sys.dont_write_bytecode = True                  # no __pycache__ in the repository
from render import OUT, ROOT, film

SR = 48000
W, H = 1920, 1080
SW, SH = 320, 180                               # small copy for comparing frames
failed = 0


def check(name, ok, detail):
    global failed
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name:<22}{detail}")


def ffmpeg(*args):
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', *args], capture_output=True)
    return r.stdout, r.stderr.decode(errors='replace')


def main():
    path = OUT / 'film.mp4'
    if not path.exists():
        raise SystemExit('out/film.mp4 is missing: run render.py, score.py and mux.py first')
    stale = [s for s in ('film.html', 'timing.json') if (ROOT / s).stat().st_mtime > path.stat().st_mtime]
    check('up to date', not stale, 'newer than its sources' if not stale else f'older than {stale}: render again')
    timing = json.loads((ROOT / 'timing.json').read_text())
    fps, duration = timing['fps'], timing['duration']
    n, loop = round(fps * duration), timing.get('loop', True)   # "loop": false = plays once

    # --- the contract in film.html
    code = re.sub(r'(?<!:)//.*', '', (ROOT / 'film.html').read_text())
    bad = re.findall(r'Math\.random|\bDate\b|performance\.now|@keyframes|animation\s*:', code)
    check('no hidden clock', not bad, 'nothing random or real-time' if not bad else f'found {sorted(set(bad))}')
    with film() as grab:
        spots = [duration * k / 7 for k in range(7)]
        one, two = [grab(t) for t in spots], [grab(t) for t in reversed(spots)][::-1]
        check('same t, same picture', one == two, f'{len(spots)} times, drawn forwards and backwards')
        if loop:
            check('picture loops', grab(0) == grab(duration), f'frame {n} equals frame 0, pixel for pixel')

    # --- the picture in the file
    _, info = ffmpeg('-i', str(path))
    video = next((l for l in info.splitlines() if 'Video:' in l), '')
    ok = all(s in video for s in ('h264', 'yuv420p', 'bt709', f'{W}x{H}', f'{fps} fps'))
    check('video format', ok, f'h264 yuv420p bt709 {W}x{H} {fps} fps' if ok else video.strip())
    raw, _ = ffmpeg('-v', 'error', '-i', str(path), '-vf', f'scale={SW}:{SH}', '-fps_mode', 'passthrough',
                    '-f', 'rawvideo', '-pix_fmt', 'gray', '-')
    fr = np.frombuffer(raw, np.uint8).reshape(-1, SH, SW).astype(float)
    check('frame count', len(fr) == n, f'{len(fr)} of {n}')
    step = np.abs(np.roll(fr, -1, 0) - fr).mean((1, 2))     # the last one is the seam
    if loop:
        check('seam', step[-1] <= 1.1 * step[:-1].max(), f'change {step[-1]:.2f}, biggest elsewhere {step[:-1].max():.2f}')
    flat = int((fr.std((1, 2)) < 2).sum())
    check('no empty frames', flat == 0, f'{flat} empty')
    print(f'      {"note":<22}{int((step < .02).sum())} frames nearly equal to the next one')

    # --- the sound in the file
    # first_pts=0 keeps any silence before the track starts, so a late track is heard as late
    raw, _ = ffmpeg('-v', 'error', '-i', str(path), '-vn', '-af', 'aresample=async=1:first_pts=0', '-ar', str(SR), '-ac', '2', '-f', 'f32le', '-')
    au = np.frombuffer(raw, '<f4').reshape(-1, 2).astype(float)
    check('sound length', abs(len(au) / SR - duration) < .025, f'{len(au) / SR:.3f} s of {duration} s')
    au = au[:round(duration * SR)]
    peak = 20 * np.log10(np.abs(au).max() + 1e-12)
    check('peak', peak <= -1, f'{peak:.1f} dBFS, limit -1')
    if not loop:
        tail = 20 * np.log10(np.sqrt((au[-SR // 50:] ** 2).mean()) + 1e-12)
        check('ends in silence', tail < -45, f'last 20 ms at {tail:.0f} dBFS, limit -45')
    _, log = ffmpeg('-stream_loop', '1', '-i', str(OUT / 'film.mp4'), '-vn', '-af', 'ebur128', '-f', 'null', '-')
    lufs = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', log)[-1])
    check('loudness', -18 <= lufs <= -14, f'{lufs:.1f} LUFS, wanted -18 to -14')

    # --- sync: find every hit by ear (its click is the only fast, bright sound)
    spec = np.fft.rfft(au.sum(1))
    spec[np.fft.rfftfreq(len(au), 1 / SR) < 3000] = 0
    win = SR // 1000                            # 1 ms steps
    bright = np.fft.irfft(spec, len(au)) ** 2
    env = bright[:len(au) // win * win].reshape(-1, win).mean(1)
    for e in (e for e in timing['events'] if e['kind'] == 'impact'):
        at = np.arange(-60, 61)
        local = env[(round(e['t'] * 1000) + at) % len(env)]
        off = at[np.argmax(local > local.max() * .3)]
        clear = local.max() > 20 * np.median(env)
        check(f"sync {e.get('name', 'impact')} {e['t']:g} s", clear and abs(off) <= 1000 / fps,
              f'{off:+d} ms, limit one frame ({1000 / fps:.0f} ms)' if clear else 'no hit heard')

    print('\nALL CHECKS PASSED' if not failed else f'\n{failed} CHECKS FAILED')
    sys.exit(bool(failed))


if __name__ == '__main__':
    main()
