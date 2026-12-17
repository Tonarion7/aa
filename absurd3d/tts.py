import asyncio, json, sys, certifi
certifi.where = lambda: "/root/.ccr/ca-bundle.crt"
import edge_tts
LINES = [
 "Can't fall asleep at night?",
 "Most people count sheep.",
 "This is a mistake.",
 "Instead, hand the sheep a lemon.",
 "Not a lime. Limes are for professionals.",
 "The sheep will turn into a fountain.",
 "Politely ask the fountain where the fridge is.",
 "Open the fridge. There is an escalator.",
 "Ride it all the way up.",
 "At the top, you are already asleep.",
 "Congratulations. You are a lamp now.",
]
VOICE = sys.argv[1] if len(sys.argv) > 1 else "en-US-AndrewMultilingualNeural"
async def main():
    for i, t in enumerate(LINES):
        c = edge_tts.Communicate(t, VOICE, rate="+50%", boundary="WordBoundary")
        words = []
        with open(f"/tmp/work/l{i:02d}.mp3", "wb") as f:
            async for ch in c.stream():
                if ch["type"] == "audio": f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append((ch["offset"]/1e7, (ch["offset"]+ch["duration"])/1e7, ch["text"]))
        json.dump({"text": t, "words": words}, open(f"/tmp/work/l{i:02d}.json", "w"))
        print(i, words[:2])
asyncio.run(main())
