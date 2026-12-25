#!/usr/bin/env python3
"""Run an original Blender scene script, encode its PNG frames, and validate MP4."""
import argparse, json, os, re, shutil, subprocess, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def command(cmd):
    print("+", " ".join(map(str,cmd)), flush=True)
    subprocess.run(list(map(str,cmd)), check=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--script", default="auto", help="Trusted .py within repo; auto uses generate.py or smoke.py")
    p.add_argument("--out", default="render-output")
    p.add_argument("--seconds", type=int, default=2)
    p.add_argument("--fps", type=int, default=8)
    p.add_argument("--width", type=int, default=270)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    if not (1 <= a.seconds <= 45 and 1 <= a.fps <= 30 and 2 <= a.width <= 1080 and 2 <= a.height <= 1920 and a.width%2 == a.height%2 == 0 and 1 <= a.samples <= 64):
        p.error("Use 1–45 seconds, 1–30 fps, positive even resolution up to 1080x1920, 1–64 samples")
    selected = ("generate.py" if (ROOT/"generate.py").is_file() else "examples/smoke.py") if a.script == "auto" else a.script
    script = (ROOT/selected).resolve()
    if not script.is_relative_to(ROOT) or not script.is_file() or script.suffix != ".py":
        p.error("Script must be an existing .py file within this repository")
    out = Path(a.out).resolve()
    if out.exists() and any(out.iterdir()):
        p.error("Output directory is not empty; use a new --out directory")
    out.mkdir(parents=True, exist_ok=True)
    for tool in ("blender","ffmpeg","ffprobe"):
        if not shutil.which(tool): p.error(f"{tool} is missing from PATH")
    expected = a.seconds*a.fps
    t0 = time.monotonic()
    command(["blender","-b","-t","4","--python-exit-code","1","--python",script,"--",
             "--out",out,"--seconds",a.seconds,"--fps",a.fps,"--width",a.width,
             "--height",a.height,"--samples",a.samples,"--seed",a.seed])
    render_seconds = time.monotonic()-t0
    def natural(file):
        return tuple(int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)",file.name))
    frames = sorted((out/"frames").glob("*.png"),key=natural)
    if len(frames) != expected:
        raise SystemExit(f"Expected {expected} PNG frames; found {len(frames)} in {out/'frames'}")
    normalized = out/"sequence"
    normalized.mkdir()
    for i, file in enumerate(frames):
        target=normalized/f"frame_{i:06d}.png"
        try: os.link(file,target)
        except OSError: shutil.copyfile(file,target)
    video=out/"video.mp4"
    encode=["ffmpeg","-hide_banner","-loglevel","warning","-y","-framerate",str(a.fps),"-i",normalized/"frame_%06d.png"]
    subtitle=out/"dialogue.srt"
    if subtitle.is_file():
        safe_path=str(subtitle).replace("\\","/").replace(":","\\:").replace("'","\\'")
        encode+=["-vf",f"subtitles='{safe_path}':force_style='FontName=Noto Sans Devanagari,FontSize=16,Outline=2,Shadow=0,Alignment=2,MarginV=32'"]
    command(encode+["-frames:v",str(expected),"-c:v","libx264","-pix_fmt","yuv420p","-crf","19","-movflags","+faststart",video])
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(video)],text=True))
    streams = [s for s in probe["streams"] if s["codec_type"]=="video"]
    if len(streams)!=1: raise SystemExit("Expected one video stream")
    s=streams[0]
    if (s["width"],s["height"]) != (a.width,a.height) or int(s.get("nb_read_frames",-1)) != expected:
        raise SystemExit("Rendered video size/frame count mismatch")
    if abs(float(probe["format"]["duration"])-a.seconds)>0.15:
        raise SystemExit("Unexpected video duration")
    # A brief contact sheet with start, middle, ending frames for visual inspection.
    picks=[normalized/f"frame_{i:06d}.png" for i in [0,expected//2,expected-1]]
    command(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",picks[0],"-i",picks[1],"-i",picks[2],
             "-filter_complex","[0:v]scale=180:-2[a];[1:v]scale=180:-2[b];[2:v]scale=180:-2[c];[a][b][c]hstack=inputs=3[v]",
             "-map","[v]","-frames:v","1","-update","1",out/"contact-sheet.png"])
    report={"script":str(script.relative_to(ROOT)),"render_seconds":round(render_seconds,2),
            "total_seconds":round(time.monotonic()-t0,2),"frame_count":expected,"probe":probe}
    (out/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(f"PASS: {video} ({expected} frames, {a.seconds}s), render {render_seconds:.1f}s",flush=True)

if __name__ == "__main__":
    main()
