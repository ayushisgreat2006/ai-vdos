# AI video generation — Blender render CI

This is a **development/test renderer** for your own trusted procedural Blender Python scripts. The repo runs a small smoke test on the pull request; it does not publish any video or run a daily cron.

## Your script goes here

Add your original Blender script as **generate.py** in the repository root on the feature branch. The renderer automatically switches from the bundled demo to your script.

Your script runs inside Blender, not ordinary Python. It must parse arguments after `--`:

```text
--out <directory> --seconds 12 --fps 12 --width 360 --height 640 --samples 6 --seed 42
```

Write exactly seconds × fps numbered PNG frames into `<out>/frames/` (e.g. frame_0001.png onwards). Use Cycles CPU with denoising or any headless-compatible renderer. Set matching width/height, FPS and frame range. No external assets or GPU assumed. See examples/smoke.py for the actual CLI.

## How to test on GitHub Actions

1. The PR starts the **Blender render benchmark** automatically (first test is 2 seconds, 8 fps, 270×480).
2. Commit your `generate.py` on the same PR branch. A new test starts automatically, 12 seconds / 12 fps / 360×640 by default.
3. Open the Actions run, wait for green, download **rendered-video** from Artifacts. ZIP includes video.mp4, contact-sheet.png, report.json and render.log. Inspect the video and contact sheet before increasing quality.
4. Once the workflow is installed on the default branch, use Actions → Blender render benchmark → Run workflow to supply custom script path, duration, FPS, dimensions, samples. A 30-minute timeout prevents runaway test renders. Use the report to estimate runtime.

## Command

```bash
python3 render.py --script generate.py --out render-output --seconds 12 --fps 12 --width 360 --height 640 --samples 6
```

Requirements: Blender, FFmpeg, FFprobe, Python 3.10+. All installed or present on the Actions runner. No paid API, GitHub token, audio, YouTube credentials, or external media required. Never commit credentials; the public repository is visible to others. The default smoke test is only a bouncing sphere to verify the exact renderer, not an example of village-cartoon quality. Generated frames never need to be committed.
