"""Join out/video.mp4 and out/score.wav into out/film.mp4. The picture is copied, not encoded again."""
import json, pathlib, subprocess
import imageio_ffmpeg

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / 'out'


def main():
    for name, maker in (('video.mp4', 'render.py'), ('score.wav', 'score.py')):
        if not (OUT / name).exists():
            raise SystemExit(f'out/{name} is missing: run {maker} first')
    duration = json.loads((ROOT / 'timing.json').read_text())['duration']
    subprocess.run([
        imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-y',
        '-i', str(OUT / 'video.mp4'), '-i', str(OUT / 'score.wav'), '-map', '0:v', '-map', '1:a',
        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-t', str(duration),
        '-movflags', '+faststart', str(OUT / 'film.mp4')], check=True)
    print(f"wrote out/film.mp4: {(OUT / 'film.mp4').stat().st_size / 1e6:.2f} MB")


if __name__ == '__main__':
    main()
