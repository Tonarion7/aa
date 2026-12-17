import json, subprocess, sys, re, os
from PIL import Image, ImageDraw, ImageFont

FPS = 30; W, H = 1080, 1920
TL = json.load(open("/tmp/work/timeline.json"))
FONT = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", 74)
FONTS = {k: ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", k) for k in range(40, 80)}
LABEL_FONT = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", 64)
RED = (232, 60, 52); HILITE = {"mistake.": RED, "mistake": RED, "lime.": (125, 196, 46), "lamp": (255, 200, 40)}

# caption chunks: short, 1-3 words like the reference
chunks = []
for seg in TL:
    toks = seg["text"].split()
    words = [(a, b, toks[k] if k < len(toks) else w) for k, (a, b, w) in enumerate(seg["words"])]
    cur = []
    for i, w in enumerate(words):
        cur.append(w)
        txt = " ".join(x[2] for x in cur)
        rest = words[i + 1:]
        # remaining words up to next punctuation
        nrest = 0
        for r in rest:
            nrest += 1
            if re.search(r"[.,?!]$", r[2]): break
        end_punct = re.search(r"[.,?!]$", w[2])
        if end_punct or not rest or (len(txt) >= 10 and nrest >= 2):
            chunks.append([cur[0][0], None, cur]); cur = []
for i, c in enumerate(chunks):
    c[1] = chunks[i + 1][0] if i + 1 < len(chunks) else TL[-1]["end"] + 1.1

def draw_caption(d, words, t_rel):
    parts = [(w[2], HILITE.get(w[2].lower(), (255, 255, 255))) for w in words]
    FONT = FONTS[74]
    tot = sum(d.textlength(p, font=FONT) for p, _ in parts) + d.textlength(" ", font=FONT) * (len(parts) - 1)
    if tot > 940:
        FONT = FONTS[max(44, int(74 * 940 / tot))]
    space = d.textlength(" ", font=FONT)
    widths = [d.textlength(p, font=FONT) for p, _ in parts]
    total = sum(widths) + space * (len(parts) - 1)
    x = (W - total) / 2; y = int(H * 0.70)
    for (p, col), wdt in zip(parts, widths):
        d.text((x, y), p, font=FONT, fill=col, stroke_width=max(6, FONT.size // 9), stroke_fill=(20, 20, 20), anchor="lm")
        x += wdt + space

def wrong_overlay(img, f_rel):
    d = ImageDraw.Draw(img)
    s = min(1.0, f_rel / 4)  # pop in
    # red label top
    label = "WRONG!!"
    tw = d.textlength(label, font=LABEL_FONT)
    bw, bh = tw + 70, 110
    cx, cy = W / 2, 330
    d.rounded_rectangle([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], 22, fill=RED)
    d.text((cx, cy), label, font=LABEL_FONT, fill="white", anchor="mm")
    if f_rel >= 5:
        # big red X over the face area
        L = 230 * min(1.0, (f_rel - 5) / 3 + 0.4); cx2, cy2 = W / 2, 720
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.line([cx2 - L, cy2 - L, cx2 + L, cy2 + L], fill=RED + (215,), width=58)
        ld.line([cx2 - L, cy2 + L, cx2 + L, cy2 - L], fill=RED + (215,), width=58)
        img.alpha_composite(lay)

frames = sorted(os.listdir("/tmp/work/frames"))
N = len(frames)
out = sys.argv[1]
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                      "-r", str(FPS), "-i", "-", "-i", "/tmp/work/voice.wav",
                      "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                      "-c:a", "aac", "-b:a", "192k", "-af", "apad", "-shortest", "-movflags", "+faststart", out],
                     stdin=subprocess.PIPE)
L2s = int(round(TL[2]["start"] * FPS)); L2e = int(round(TL[3]["start"] * FPS))
for i, fn in enumerate(frames):
    t = i / FPS
    img = Image.open("/tmp/work/frames/" + fn).convert("RGBA").resize((W, H), Image.LANCZOS)
    if L2s <= i < L2e:
        wrong_overlay(img, i - L2s)
    d = ImageDraw.Draw(img)
    for a, b, ws in chunks:
        if a <= t < b:
            draw_caption(d, ws, t - a)
            break
    p.stdin.write(img.convert("RGB").tobytes())
p.stdin.close(); p.wait()
print("frames", N, "chunks", [" ".join(w[2] for w in c[2]) for c in chunks])
