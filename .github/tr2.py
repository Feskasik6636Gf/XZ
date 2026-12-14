import sys, json, wave, numpy as np
from faster_whisper import WhisperModel
# usage: tr2.py full.wav out.json model start end
w=wave.open(sys.argv[1]); sr=w.getframerate(); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
S,E=float(sys.argv[4]),float(sys.argv[5]); a0=max(0.0,S-3); seg=a[int(a0*sr):int((E+3)*sr)]
m = WhisperModel(sys.argv[3], device="cpu", compute_type="int8")
segs,info = m.transcribe(seg, language="en", word_timestamps=True, beam_size=5, vad_filter=False,
    condition_on_previous_text=True, initial_prompt="A narrated story about a young fighter, Marcus Vale and a time machine.")
out=[]
for s in segs:
    print(f"[{s.start+a0:7.2f}-{s.end+a0:7.2f}] {s.text}", flush=True)
    for x in s.words:
        st=x.start+a0
        if S<=st<E: out.append([round(st,3), round(x.end+a0,3), x.word.strip()])
json.dump(out, open(sys.argv[2],"w"), ensure_ascii=False)
