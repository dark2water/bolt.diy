# Motion studio

These rules cover the motion studio only: `film.html`, `timing.json`, `render.py`, `score.py`,
`mux.py`, `check.py`, `models/` and `out/`. The rest of this repository is the bolt.diy app.
Studio work never touches app files, and app work does not follow these rules.

`film.html` and `timing.json` started from a published guide. The scripts, this file and the
agents were written for this project to fit them.

## How it fits together

| File | Job |
|---|---|
| `timing.json` | The master clock: fps, bpm, duration, and every event with its time |
| `film.html` | The picture. `window.renderAt(t)` draws second `t` on `<canvas id="film">` |
| `render.py` | Calls `renderAt` for each frame, writes `out/video.mp4` |
| `score.py` | Makes the sound from the same events, writes `out/score.wav` |
| `mux.py` | Joins both into `out/film.mp4` |
| `check.py` | Measures `out/film.mp4`. Exit code 1 if anything fails |
| `models/mascot.py` | 3D version of the hero: `blender -b -P models/mascot.py` |

Everything in `out/` can be made again and stays out of git.

    python render.py && python score.py && python mux.py && python check.py
    python render.py --still 1.5        # one frame, for looking

Needs: `pip install numpy playwright imageio-ffmpeg` with a Chromium for Playwright, and Blender
with numpy for the models.

## Rules

1. Same `t`, same picture, in any order. No `Math.random`, `Date`, CSS animation or kept state.
   Use `rnd(i)` for anything that should look random.
2. Event times live in `timing.json` only. In `film.html` read them with `times(name)` and
   `since(name, t)`. Express short durations as a share of the gap between events.
3. Keep the helper functions, the boot code and `window.READY` in `film.html`.
4. 1920x1080, 60 fps. A loop of `duration` seconds has frames 0 to `fps * duration - 1`, and
   `renderAt(duration)` equals `renderAt(0)`. A film that plays once has `"loop": false` in
   `timing.json`; then the sound must end in silence instead.
5. Squash and stretch keep the volume: height `s` means width `1 / sqrt(s)`.
   Normal range 0.6 to 1.16.
6. Sound: loudness -18 to -14 LUFS, peak at most -1 dBFS, every hit within one frame of its event.
7. Event kinds are `pad`, `impact`, `tick`, `step`, `heart`, `bell` and `chime`. A new kind needs a function in `score.py`.
8. Look before you say it is good: make stills of the key poses and open them. Passing checks
   prove that the file is correct, not that the film is good.
9. Never loosen a limit in `check.py` to make a film pass.

## The team

`director` > `storyboard` > `animator` > `composer` > `producer` > `critic`.
`modeler` joins when a film needs 3D. Each agent's file says what it may change.
The user approves the director's brief before anyone builds.
