"""Draw film.html frame by frame and encode out/video.mp4 (no sound).

python render.py              the whole film
python render.py --still 1.5  one frame, out/still_1.500.png

film.html owns the picture: render.py only calls window.renderAt(t) and saves the canvas.
"""
import argparse, base64, contextlib, functools, http.server, json, multiprocessing as mp
import pathlib, subprocess, sys, tempfile, threading, time
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'out'
WORKERS = min(4, mp.cpu_count())
CRF = '14'


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextlib.contextmanager
def film():
    """Open film.html and give back grab(t), which returns the frame at second t as PNG bytes."""
    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/film.html?render')
            try:
                page.wait_for_function('window.READY === true', timeout=15000)
            except Exception:
                sys.exit('film.html never became READY. ' + ' | '.join(errors))

            def grab(t):
                url = page.evaluate(
                    "t => { renderAt(t); return document.getElementById('film').toDataURL('image/png') }", t)
                return base64.b64decode(url.split(',', 1)[1])
            yield grab
            browser.close()
    finally:
        server.shutdown()


def draw(job):
    frames, fps, folder = job
    with film() as grab:
        for i in frames:
            (pathlib.Path(folder) / f'{i:05d}.png').write_bytes(grab(i / fps))


def out_folder():
    OUT.mkdir(exist_ok=True)
    (OUT / '.gitignore').write_text('*\n')      # everything in out/ can be made again


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--still', type=float, metavar='T', help='save only the frame at second T')
    args = ap.parse_args()
    out_folder()
    if args.still is not None:
        path = OUT / f'still_{args.still:.3f}.png'
        with film() as grab:
            path.write_bytes(grab(args.still))
        print('wrote', path.relative_to(ROOT))
        return

    timing = json.loads((ROOT / 'timing.json').read_text())
    fps, n, start = timing['fps'], round(timing['fps'] * timing['duration']), time.time()
    with tempfile.TemporaryDirectory() as folder:
        # frame i depends on i alone, so the workers can share them out in any order
        with mp.get_context('spawn').Pool(WORKERS) as pool:
            pool.map(draw, [(range(k, n, WORKERS), fps, folder) for k in range(WORKERS)])
        subprocess.run([
            imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y',
            '-framerate', str(fps), '-i', f'{folder}/%05d.png',
            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
            '-c:v', 'libx264', '-preset', 'medium', '-crf', CRF,
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-color_range', 'tv', str(OUT / 'video.mp4')], check=True)
    print(f'wrote out/video.mp4: {n} frames at {fps} fps in {time.time() - start:.1f} s')


if __name__ == '__main__':
    main()
