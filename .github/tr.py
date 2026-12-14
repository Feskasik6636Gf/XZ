import sys, json
from faster_whisper import WhisperModel
m = WhisperModel(sys.argv[3] if len(sys.argv)>3 else "medium", device="cpu", compute_type="int8")
import numpy as np, wave
w=wave.open(sys.argv[1]); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
segs,_ = m.transcribe(a, language="ru", word_timestamps=True, beam_size=5)
out=[]
for s in segs:
    print(f"[{s.start:6.2f}-{s.end:6.2f}] {s.text}", flush=True)
    for w in s.words: out.append([round(w.start,3), round(w.end,3), w.word.strip()])
json.dump(out, open(sys.argv[2],"w"), ensure_ascii=False)
