"""Makes docs/demo.mp4, a short demo with a voice-over, and docs/images/preview.webp, the silent
looping preview the README shows (GitHub plays neither a video file nor sound in a README; the
preview links to docs/index.html, served by GitHub Pages, which plays the video).

    blender -b --factory-startup -P tools/demo_images.py      # the stills it uses
    blender -b --factory-startup -P tools/demo_video.py

Add `-- --assemble WORK` to skip the 3D render and reuse the frames in WORK (only when the voice is
unchanged, since the lines set the shot lengths). Needs ffmpeg, ffprobe, ImageMagick (`magick`) and img2webp.

The voice-over is one line per shot. It comes from, in order:
- `-- --voice FILE --cuts T1,T2,...`: one recording of all the lines, cut at those times (seconds);
- ElevenLabs, when ELEVENLABS_API_KEY is set (ELEVENLABS_VOICE_ID picks the voice);
- macOS's `say`.
docs/voiceover.mp3 is the recording used for docs/demo.mp4 (ElevenLabs, voice "David").
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
IMAGES = os.path.join(ROOT, "docs", "images")
OUT = os.path.join(ROOT, "docs", "demo.mp4")
PREVIEW = os.path.join(IMAGES, "preview.webp")

W, H, FPS = 1920, 1080, 30
FADE = 0.4                      # cross-fade between shots, seconds
VOICE, RATE = "Daniel", 175           # macOS say
ELEVEN_VOICE = os.environ.get("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb")   # "George", a stock voice
ELEVEN_MODEL = "eleven_multilingual_v2"
FONT = "/System/Library/Fonts/Avenir Next.ttc"

# One shot per line; the 3D shot carries the first two.
LINES = [
    "Woodwork for Blender designs cabinets you can actually build.",
    "Add boxes, corners and worktops. Doors swing and drawers slide on real hinges.",
    "Pick any cabinet and edit it live. The rest of the run follows.",
    "Get A3 shop drawings, and drilling sheets with every hole placed.",
    "Plus a cut list with nested sheets, edge banding and a cost estimate.",
]
CAPTIONS = [
    "Parametric cabinets, corners and worktops",
    "Doors and drawers open on real hinges and slides",
    "Edit any cabinet live from the sidebar",
    "A3 shop drawings and drilling sheets",
    "Cut list, nested sheets and a cost estimate",
]


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         check=True, capture_output=True, text=True).stdout
    return float(out)


def _eleven(text, path, key, prev=None, nxt=None):
    body = {"text": text, "model_id": ELEVEN_MODEL,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.15, "use_speaker_boost": True}}
    if prev:
        body["previous_text"] = prev                     # keeps the delivery even from line to line
    if nxt:
        body["next_text"] = nxt
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE}?output_format=mp3_44100_128",
        data=json.dumps(body).encode(), method="POST",
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        f.write(r.read())


def split_voice(src, cuts, work):
    """Cut one recording of every line into a clip per line."""
    edges = [0.0, *cuts, duration(src)]
    clips = []
    for i in range(len(LINES)):
        p = os.path.join(work, f"line{i}.wav")
        run("ffmpeg", "-y", "-i", src, "-ss", f"{edges[i]:.3f}", "-to", f"{edges[i + 1]:.3f}", "-ar", 48000, p)
        clips.append((p, duration(p)))
    return clips


def voice(work, argv=()):
    """Read each line aloud; returns the clips and their lengths."""
    if "--voice" in argv:
        cuts = [float(c) for c in argv[argv.index("--cuts") + 1].split(",")]
        assert len(cuts) == len(LINES) - 1, "one cut between each two lines"
        return split_voice(os.path.abspath(argv[argv.index("--voice") + 1]), cuts, work)
    key = os.environ.get("ELEVENLABS_API_KEY")
    clips = []
    for i, line in enumerate(LINES):
        if key:
            p = os.path.join(work, f"line{i}.mp3")
            _eleven(line, p, key, LINES[i - 1] if i else None, LINES[i + 1] if i + 1 < len(LINES) else None)
        else:
            p = os.path.join(work, f"line{i}.aiff")
            run("say", "-v", VOICE, "-r", RATE, "-o", p, line)
        clips.append((p, duration(p)))
    return clips


def timing(clips):
    """Shot lengths and when each line starts, on the final timeline."""
    d = [c[1] for c in clips]
    lead, gap, tail = 0.4, 0.5, 0.6
    t2 = lead + d[0] + gap                               # the second line, still over the 3D shot
    shots = [t2 + d[1] + tail]
    starts = [lead, t2]
    for k in range(2, len(LINES)):
        shots.append(FADE + 0.15 + d[k] + (1.3 if k == len(LINES) - 1 else 0.55))
    t = shots[0]
    for k in range(2, len(LINES)):
        begin = t - FADE                                 # this shot fades in over the previous one
        starts.append(begin + FADE + 0.15)
        t = begin + shots[k - 1]
    return shots, starts, t2


# ------------------------------------------------------------------ the 3D shot (inside Blender)

def render_3d(work, length, t2, line2):
    import bpy
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from demo_scene import stage
    sc, cam = stage(work)
    from woodwork.bl import api as ww
    from woodwork.bl import build

    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, int(round(length * FPS))
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 24
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = os.path.join(work, "frames", "f")

    def frame(t):
        return 1 + t * FPS

    dx = ww.find("Drawers").location.x
    target = bpy.data.objects.new("Target", None)
    sc.collection.objects.link(target)
    con = cam.constraints.new("TRACK_TO")
    con.target, con.track_axis, con.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"
    cam.data.lens = 24
    keys = [  # time, camera, what it looks at
        (0.0, (-1.75, -3.35, 1.85), (0.45, -0.15, 0.95)),
        (t2, (-0.95, -3.75, 1.6), (0.5, -0.15, 0.9)),
        (length, (dx - 0.55, -2.75, 1.5), (dx + 0.15, -0.2, 0.85)),
    ]
    for t, c, g in keys:
        cam.location, target.location = c, g
        cam.keyframe_insert("location", frame=frame(t))
        target.keyframe_insert("location", frame=frame(t))

    t0 = t2 + 0.45 * line2                               # "Doors swing ...", near the middle of the line
    plan = [("Sink", ["Door L"], 0.7, 0.0, 1.0), ("Drawers", ["Drawer 1"], 0.6, 0.3, 1.2),
            ("Drawers", ["Drawer 2"], 0.75, 0.5, 1.4), ("Wall 1", None, 0.6, 0.8, 1.8),
            ("Corner", None, 0.4, 1.0, 2.0)]
    for name, which, frac, a, b in plan:
        for o in build.descendants(ww.find(name)):
            if not o.get("ww_mover"):
                continue
            if which is not None and json.loads(o["ww_mover"])["id"] not in which:
                continue
            path = "rotation_euler" if json.loads(o["ww_mover"])["kind"] == "hinge" else "location"
            build.set_open(o, 0.0)
            o.keyframe_insert(path, frame=frame(t0 + a))
            build.set_open(o, frac)
            o.keyframe_insert(path, frame=frame(t0 + b))
    bpy.ops.render.render(animation=True)


# ------------------------------------------------------------------ the stills and the cut

def caption_png(text, path):
    """A lower-third caption: white text on a dark rounded pill, on a clear full frame."""
    run("magick", "-size", f"{W}x{H}", "xc:none", "-font", FONT, "-pointsize", 46,
        "(", "-background", "none", "-fill", "white", "-font", FONT, "-pointsize", 46,
        f"label:{text}", "-trim", "+repage", "-bordercolor", "none", "-border", "34x20", ")",
        "-gravity", "southwest", "-geometry", "+80+84", "-compose", "over", "-composite", path + ".txt.png")
    run("magick", path + ".txt.png", "-alpha", "extract", "-morphology", "Dilate", "Disk:1", "-blur", "0x1",
        path + ".mask.png")
    # the pill: the caption's box with round ends, under the text
    info = subprocess.run(["magick", path + ".txt.png", "-alpha", "extract", "-trim", "-format", "%w %h %X %Y", "info:"],
                          check=True, capture_output=True, text=True).stdout.split()
    w, h, x, y = (int(v.lstrip("+")) for v in info)
    pad = 26
    run("magick", "-size", f"{W}x{H}", "xc:none", "-fill", "rgba(18,24,30,0.72)", "-draw",
        f"roundrectangle {x - pad - 8},{y - pad},{x + w + pad + 8},{y + h + pad} {(h + 2 * pad) // 2},{(h + 2 * pad) // 2}",
        path + ".txt.png", "-compose", "over", "-composite", path)


def fit_still(src, dst, bg="white", crop=None):
    args = ["magick", src]
    if crop:
        args += ["-crop", crop, "+repage"]
    args += ["-resize", f"{W - 120}x{H - 120}", "-background", bg, "-gravity", "center", "-extent", f"{W}x{H}", dst]
    run(*args)


def zoom_clip(still, length, dst, z1=1.08, cx=0.5, cy=0.5):
    """A still that slowly pushes in towards (cx, cy)."""
    n = int(round(length * FPS))
    zp = (f"zoompan=z='1+({z1}-1)*on/{n}':x='(iw-iw/zoom)*{cx}':y='(ih-ih/zoom)*{cy}'"
          f":d={n}:s={W}x{H}:fps={FPS}")
    run("ffmpeg", "-y", "-loop", 1, "-i", still, "-vf", f"scale={W * 2}:{H * 2},{zp},format=yuv420p",
        "-frames:v", n, "-c:v", "libx264", "-crf", 14, "-preset", "fast", dst)


def with_captions(src, caps, length, dst):
    """Lay captions over a clip: [(png, from, to)], each fading in and out."""
    inputs, chain, last = ["-i", src], [], "0:v"
    for i, (png, a, b) in enumerate(caps, 1):
        inputs += ["-loop", 1, "-t", length, "-i", png]
        chain.append(f"[{i}:v]format=rgba,fade=t=in:st={a}:d=0.35:alpha=1,fade=t=out:st={b - 0.35}:d=0.35:alpha=1[c{i}]")
        chain.append(f"[{last}][c{i}]overlay=0:0:shortest=1[v{i}]")
        last = f"v{i}"
    run("ffmpeg", "-y", *inputs, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-t", length,
        "-c:v", "libx264", "-crf", 14, "-preset", "fast", "-pix_fmt", "yuv420p", dst)


def preview(work):
    """The README's preview: the whole video, silent, 800 px wide, as a looping animated WebP."""
    d = os.path.join(work, "preview")
    os.makedirs(d, exist_ok=True)
    run("ffmpeg", "-y", "-i", OUT, "-vf", "fps=12,scale=800:-1:flags=lanczos", os.path.join(d, "%04d.png"))
    frames = sorted(os.path.join(d, f) for f in os.listdir(d))
    run("img2webp", "-loop", 0, "-lossy", "-q", 82, "-m", 6, "-d", 83, *frames, "-o", PREVIEW)


def assemble(work, clips, shots, starts):
    caps = [os.path.join(work, f"cap{i}.png") for i in range(len(CAPTIONS))]
    for text, p in zip(CAPTIONS, caps):
        caption_png(text, p)
    frames = sorted(f for f in os.listdir(os.path.join(work, "frames")) if f.endswith(".png"))

    parts = []
    # 1: the kitchen, the fronts opening
    raw = os.path.join(work, "s0_raw.mp4")
    run("ffmpeg", "-y", "-framerate", FPS, "-i", os.path.join(work, "frames", "f%04d.png"),
        "-c:v", "libx264", "-crf", 14, "-preset", "fast", "-pix_fmt", "yuv420p", raw)
    t2 = starts[1]
    parts.append(os.path.join(work, "s0.mp4"))
    with_captions(raw, [(caps[0], 0.5, t2 - 0.1), (caps[1], t2 + 0.2, shots[0])], shots[0], parts[-1])

    # 2: the sidebar
    st = os.path.join(work, "sidebar.png")
    run("magick", os.path.join(IMAGES, "sidebar.png"), "-crop", "1600x900+0+30", "+repage", "-resize", f"{W}x{H}!", st)
    raw = os.path.join(work, "s1_raw.mp4")
    zoom_clip(st, shots[1], raw, z1=1.22, cx=0.86, cy=0.35)
    parts.append(os.path.join(work, "s1.mp4"))
    with_captions(raw, [(caps[2], FADE + 0.1, shots[1])], shots[1], parts[-1])

    # 3: a shop drawing, then a drilling sheet
    half = shots[2] / 2
    clips3 = []
    for name, z, cx, cy in (("drawing", 1.10, 0.3, 0.45), ("drilling", 1.12, 0.5, 0.35)):
        st = os.path.join(work, name + ".png")
        fit_still(os.path.join(IMAGES, name + ".png"), st)
        clips3.append(os.path.join(work, name + ".mp4"))
        zoom_clip(st, half + FADE / 2, clips3[-1], z1=z, cx=cx, cy=cy)
    raw = os.path.join(work, "s2_raw.mp4")
    run("ffmpeg", "-y", "-i", clips3[0], "-i", clips3[1], "-filter_complex",
        f"[0:v][1:v]xfade=transition=fade:duration={FADE}:offset={half - FADE / 2}[v]", "-map", "[v]",
        "-c:v", "libx264", "-crf", 14, "-preset", "fast", "-pix_fmt", "yuv420p", raw)
    parts.append(os.path.join(work, "s2.mp4"))
    with_captions(raw, [(caps[3], FADE + 0.1, shots[2])], shots[2], parts[-1])

    # 4: a cutting diagram
    st = os.path.join(work, "cutting.png")
    fit_still(os.path.join(IMAGES, "cutting.png"), st)
    raw = os.path.join(work, "s3_raw.mp4")
    zoom_clip(st, shots[3], raw, z1=1.1, cx=0.45, cy=0.4)
    parts.append(os.path.join(work, "s3.mp4"))
    with_captions(raw, [(caps[4], FADE + 0.1, shots[3])], shots[3], parts[-1])

    # cross-fade the shots, lay the voice over them
    n = len(parts)
    chain, last, t = [], "0:v", 0.0
    for k in range(1, n):
        t += shots[k - 1] - FADE
        chain.append(f"[{last}][{k}:v]xfade=transition=fade:duration={FADE}:offset={t:.3f}[x{k}]")
        last = f"x{k}"
    total = t + shots[-1]
    chain.append(f"[{last}]fade=t=out:st={total - 0.6:.3f}:d=0.6[v]")
    ins = []
    for p in parts:
        ins += ["-i", p]
    for i, (p, _) in enumerate(clips):
        ins += ["-i", p]
        ms = int(starts[i] * 1000)
        chain.append(f"[{n + i}:a]aresample=48000,adelay={ms}|{ms}[a{i}]")
    chain.append("".join(f"[a{i}]" for i in range(len(clips))) +
                 f"amix=inputs={len(clips)}:normalize=0,apad,atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5[a]")
    run("ffmpeg", "-y", *ins, "-filter_complex", ";".join(chain), "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", 23, "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", "-ar", 48000, "-ac", 2, "-t", f"{total:.3f}", OUT)
    preview(work)
    return total


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--assemble" in argv:
        work = argv[argv.index("--assemble") + 1]
    else:
        work = tempfile.mkdtemp(prefix="woodwork-video-")
    clips = voice(work, argv)
    shots, starts, t2 = timing(clips)
    if "--assemble" not in argv:
        render_3d(work, shots[0], t2, clips[1][1])
    total = assemble(work, clips, shots, starts)
    print(f"demo video {total:.1f} s -> {OUT} (work files in {work})")
    if "--keep" not in argv and "--assemble" not in argv:
        shutil.rmtree(os.path.join(work, "frames"), ignore_errors=True)


main()
