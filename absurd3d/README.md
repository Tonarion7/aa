# Absurd 3D talk shorts (아무말 3D 쇼츠)

Pastel low-poly 3D character + deadpan "life tip" narration that escalates into nonsense.
Everything is generated from scratch (Blender procedural scene, edge-tts voice), no third-party footage.

Pipeline (paths currently /tmp/work, adjust as needed):

1. `pip install bpy==5.3.1 edge-tts pillow` (Python 3.13 venv), FFmpeg on PATH
2. `python tts.py en-US-AndrewNeural` → per-line mp3 + word timings (rate +50%)
3. `python timeline.py` → trims silences, concatenates `voice.wav`, writes `timeline.json`
4. `python scene.py --range 0 481 --samples 12 --pct 75` → PNG frames (Cycles CPU, ~3 s/frame)
   - quick check: `python scene.py --stills 20,110,300 --samples 12 --pct 50`
5. `python compose.py out.mp4` → 1080x1920 with captions, WRONG!! overlay, voice

Episode 001: "Can't fall asleep? Common mistake" (sheep → lemon → fountain → fridge escalator → lamp).
