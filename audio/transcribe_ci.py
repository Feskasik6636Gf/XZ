import sys, json
from faster_whisper import WhisperModel
src, out = sys.argv[1], sys.argv[2]
m = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
import soundfile as sf
audio, sr = sf.read(src, dtype="float32")
segs, info = m.transcribe(audio, word_timestamps=True, vad_filter=True, beam_size=5)
res = {"language": info.language, "duration": info.duration, "segments": []}
lines = []
for s in segs:
    res["segments"].append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
        "words": [{"w": w.word, "s": round(w.start, 2), "e": round(w.end, 2)} for w in (s.words or [])]})
    lines.append(f"[{s.start:7.2f}-{s.end:7.2f}] {s.text.strip()}")
    print(lines[-1], flush=True)
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
open(out.replace(".json", ".txt"), "w").write("\n".join(lines) + "\n")
print("lang", info.language, "dur", info.duration)
