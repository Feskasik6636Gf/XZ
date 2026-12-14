import sys, json, wave, numpy as np
from faster_whisper import WhisperModel
w=wave.open(sys.argv[1]); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
m = WhisperModel(sys.argv[3], device="cpu", compute_type="int8")
lang = None if sys.argv[4]=="auto" else sys.argv[4]
segs,info = m.transcribe(a, language=lang, word_timestamps=True, beam_size=5, vad_filter=False,
    no_speech_threshold=None, log_prob_threshold=None, condition_on_previous_text=False,
    initial_prompt="Озвучка ролика на русском языке.")
print("LANG", info.language, round(info.language_probability,3), flush=True)
out=[]
for s in segs:
    print(f"[{s.start:6.2f}-{s.end:6.2f}] nsp={s.no_speech_prob:.2f} lp={s.avg_logprob:.2f} {s.text}", flush=True)
    for x in s.words: out.append([round(x.start,3), round(x.end,3), x.word.strip()])
json.dump(out, open(sys.argv[2],"w"), ensure_ascii=False)
