import json, subprocess
segs=[]; t=0.0; parts=[]
for i in range(11):
    d=json.load(open(f"/tmp/work/l{i:02d}.json"))
    w=d["words"]; s=max(0,w[0][0]-0.04); e=w[-1][1]+0.15
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",f"/tmp/work/l{i:02d}.mp3","-ss",str(s),"-to",str(e),"-ar","48000","-ac","2",f"/tmp/work/c{i:02d}.wav"],check=True)
    segs.append({"i":i,"start":t,"end":t+(e-s),"text":d["text"],"words":[(a-s+t,b-s+t,x) for a,b,x in w]})
    t+=e-s
open("/tmp/work/list.txt","w").write("".join(f"file 'c{i:02d}.wav'\n" for i in range(11)))
subprocess.run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i","/tmp/work/list.txt","/tmp/work/voice.wav"],check=True)
json.dump(segs,open("/tmp/work/timeline.json","w"),indent=1)
for s in segs: print(round(s["start"],2),round(s["end"],2),s["text"])
