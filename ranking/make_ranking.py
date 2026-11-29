"""Ranking ("Top N") shorts maker.

Usage: python ranking/make_ranking.py ranking/episodes/<name>.json <clips_dir> <out.mp4>

Each item: a CC BY clip segment + narration lines. Layout (1080x1920):
  top band 0-360 (title), video 360-1560 (cropped to fill), bottom band 1560-1920 (subtitle + credit).
A ranking list on the left fills in as each rank is revealed (counting down).
"""
import json, os, subprocess, sys, asyncio, ssl, tempfile
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
TOP, VID_H = 360, 1200
BOT = TOP + VID_H
FONT_BLACK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
CA = "/root/.ccr/ca-bundle.crt"


def run(cmd):
    subprocess.run(cmd, check=True)


def probe_dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).decode())


# ---------- TTS ----------
def tts(text, out, voice, rate):
    import certifi
    if os.path.exists(CA):
        certifi.where = lambda: CA
        import edge_tts.communicate as c
        if hasattr(c, "SSL_CTX"):
            c.SSL_CTX = ssl.create_default_context(cafile=CA)
    import edge_tts
    raw = out + ".raw.mp3"
    import time
    for attempt in range(6):
        try:
            asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(raw))
            break
        except Exception as e:  # service hiccups / rate limits
            if attempt == 5:
                raise
            print("tts retry", attempt + 1, e.__class__.__name__, file=sys.stderr)
            time.sleep(3 * (attempt + 1))
    # trim leading/trailing silence so lines run back to back
    run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
         "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
         "-ar", "48000", "-ac", "2", out])
    os.remove(raw)
    return probe_dur(out)


# ---------- drawing ----------
def text_w(d, t, f):
    b = d.textbbox((0, 0), t, font=f)
    return b[2] - b[0]


def wrap(d, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if text_w(d, t, font) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def frame_png(ep, idx, path):
    """Static overlay for item idx (0-based in play order): bands, title, list, credit."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, TOP], fill=(0, 0, 0, 255))
    d.rectangle([0, BOT, W, H], fill=(0, 0, 0, 255))
    # title
    f1 = ImageFont.truetype(FONT_BLACK, 76)
    f2 = ImageFont.truetype(FONT_BLACK, 92)
    t1, t2 = ep["title_top"], ep["title_main"]
    d.text(((W - text_w(d, t1, f1)) / 2, 70), t1, font=f1, fill="white")
    d.text(((W - text_w(d, t2, f2)) / 2, 170), t2, font=f2, fill=(255, 214, 0), stroke_width=3, stroke_fill=(200, 40, 40))
    # ranking list (rank N at top ... 1 at bottom? example: 1..N top-down)
    items = ep["items"]  # play order: N .. 1
    n = len(items)
    fl = ImageFont.truetype(FONT_BLACK, 58)
    revealed = {it["rank"]: it["label"] for it in items[: idx + 1]}
    cur_rank = items[idx]["rank"]
    y0 = TOP + 40
    for r in range(1, n + 1):
        y = y0 + (r - 1) * 84
        label = revealed.get(r, "")
        txt = f"{r}. {label}"
        col = (255, 214, 0) if r == cur_rank else (255, 255, 255)
        d.text((36, y), txt, font=fl, fill=col, stroke_width=6, stroke_fill=(0, 0, 0))
    # credit
    fc = ImageFont.truetype(FONT_BOLD, 30)
    cr = f"Clip: {items[idx]['credit']} (CC BY)"
    d.text(((W - text_w(d, cr, fc)) / 2, H - 70), cr, font=fc, fill=(170, 170, 170))
    im.save(path)


def sub_png(text, path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT_BLACK, 60)
    lines = wrap(d, text, f, W - 100)
    y = BOT + 40
    for ln in lines[:3]:
        d.text(((W - text_w(d, ln, f)) / 2, y), ln, font=f, fill="white", stroke_width=5, stroke_fill=(0, 0, 0))
        y += 78
    im.save(path)


# ---------- segment ----------
def render_item(ep, idx, clips_dir, work):
    it = ep["items"][idx]
    src = os.path.join(clips_dir, it["file"])
    seg_len = it["end"] - it["start"]
    # narration chunks back to back starting at it.get("vo_at", 0.15)
    t = it.get("vo_at", 0.15)
    chunks = []
    narrate = ep.get("narration", True)
    for k, line in enumerate(it["lines"]):
        if narrate:
            a = os.path.join(work, f"vo_{idx}_{k}.wav")
            dur = tts(line, a, ep["voice"], ep["rate"])
        else:  # caption only: reading time
            a, dur = None, max(1.8, 0.36 * len(line.split()) + 0.6)
        chunks.append((line, a, t, dur))
        t += dur + 0.05
    vo_end = t if narrate else 0
    assert vo_end < seg_len, f"narration {vo_end:.1f}s longer than clip {seg_len:.1f}s for rank {it['rank']}"
    ov = os.path.join(work, f"ov_{idx}.png")
    frame_png(ep, idx, ov)
    subs = []
    for k, (line, a, st, dur) in enumerate(chunks):
        p = os.path.join(work, f"sub_{idx}_{k}.png")
        sub_png(line, p)
        subs.append((p, st, st + dur))

    cx = it.get("crop_x", 0.5)  # 0..1 horizontal focus
    inputs = ["-ss", str(it["start"]), "-t", f"{seg_len:.3f}", "-i", src, "-loop", "1", "-t", f"{seg_len:.3f}", "-i", ov]
    for p, _, _ in subs:
        inputs += ["-loop", "1", "-t", f"{seg_len:.3f}", "-i", p]
    for _, a, _, _ in chunks:
        if a:
            inputs += ["-i", a]
    fc = []
    fc.append(f"color=black:s={W}x{H}:r=30:d={seg_len:.3f}[bg]")
    fc.append(f"[0:v]scale={W}:{VID_H}:force_original_aspect_ratio=increase,"
              f"crop={W}:{VID_H}:(iw-{W})*{cx}:(ih-{VID_H})/2,setsar=1,fps=30[v]")
    fc.append(f"[bg][v]overlay=0:{TOP}[b0]")
    fc.append("[b0][1:v]overlay=0:0[b1]")
    last = "b1"
    for k, (p, st, en) in enumerate(subs):
        fc.append(f"[{last}][{2+k}:v]overlay=0:0:enable='between(t,{st:.2f},{en:.2f})'[s{k}]")
        last = f"s{k}"
    # audio: duck original under narration
    duck = it.get("duck", 0.25)
    fc.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo,"
              f"volume='if(lt(t,{vo_end:.2f}),{duck},1)':eval=frame,"
              f"apad,atrim=0:{seg_len:.3f}[orig]")
    base = 2 + len(subs)
    mix = ["[orig]"]
    for k, (_, a, st, _) in enumerate(chunks):
        if not a:
            continue
        ms = int(st * 1000)
        fc.append(f"[{base+k}:a]adelay={ms}|{ms},volume=1.6[n{k}]")
        mix.append(f"[n{k}]")
    if len(mix) > 1:
        fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first[a]")
    else:
        fc.append("[orig]anull[a]")
    out = os.path.join(work, f"seg_{idx}.mp4")
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc),
         "-map", f"[{last}]", "-map", "[a]", "-t", f"{seg_len:.3f}",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", out])
    return out


def main():
    ep = json.load(open(sys.argv[1], encoding="utf-8"))
    clips_dir, out = sys.argv[2], sys.argv[3]
    work = tempfile.mkdtemp(prefix="rank_")
    segs = [render_item(ep, i, clips_dir, work) for i in range(len(ep["items"]))]
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    bgm = ep.get("bgm")
    if bgm:
        # background music looped under the clips' own sound, faded out at the end
        total = sum(probe_dur(x) for x in segs)
        vol = bgm.get("volume", 0.3)
        af = (f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},"
              f"atrim=0:{total:.3f},afade=t=out:st={total-1.5:.3f}:d=1.5[m];"
              f"[0:a][m]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
             "-stream_loop", "-1", "-ss", str(bgm.get("start", 0)), "-i", bgm["file"],
             "-filter_complex", af, "-map", "0:v", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", out])
    else:
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
             "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out])
    print(out, probe_dur(out))


if __name__ == "__main__":
    main()
