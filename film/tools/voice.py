#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Голос: строки из voice/lines.json -> voice/<id>.wav -> дорожка фильма voice/narr.wav + слова src/film/words.json.

  python tools/voice.py draft          # черновые тайминги БЕЗ голоса (2,45 слова/с): ставить склейки до озвучки
  python tools/voice.py text [--from l01 --to l20]       # текст строк рассказчика одной строкой — вставить в AI Studio
  python tools/voice.py split take.wav [--from l01 --to l20]  # нарезать ОДИН дубль из браузера на строки по распознанным словам
                                       # (длинный ролик: дубль на акт, --from/--to — первая и последняя строка дубля)
  python tools/voice.py tts [--who hero]  # ИЛИ озвучить строки edge-tts (запасной путь; --who — строки другого голоса,
                                       # голос задать WI_VOICE=ru-RU-SvetlanaNeural и т.п.)
  python tools/voice.py build [--tempo=1.12]  # расставить строки по времени фильма, распознать слова -> words.json
  python tools/voice.py grab [voice/take.wav]  # забрать дубль из буфера обмена (VOICE.md: префикс WIWAV:, base64 wav)
  python tools/voice.py latest [минут=15]      # ИЛИ взять самый свежий звук из папки «Загрузки» -> voice/take.<ext>

lines.json: [{"id":"l01","text":"...","at":0.15}, {"id":"l02","text":"...","rel":"l01.e","plus":0.25}, ...]
  at — секунда фильма; rel/plus — через plus секунд после начала (.s) или конца (.e) другой строки.
  Немая пауза под действие = большой plus (например 2.4). Реплика персонажа другим голосом: "who":"hero" —
  её файл voice/<id>.wav кладётся отдельно (split/tts его не трогают, если "who" не "narr").
words.json: [[начало, конец, "слово"], ...] в секундах ФИЛЬМА — его читает src/kit/words.ts (at/cut).
"""
import asyncio, json, os, re, shutil, subprocess, sys, time, wave
import numpy as np

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VDIR = os.path.join(ROOT, "voice")
SCRIPT = os.path.join(VDIR, "lines.json")
WORDS = os.path.join(ROOT, "src", "film", "words.json")
LINES_OUT = os.path.join(VDIR, "lines_timed.json")
SR = 48000
VOICE = os.environ.get("WI_VOICE", "ru-RU-DmitryNeural")
RATE = os.environ.get("WI_RATE", "+12%")
PITCH = os.environ.get("WI_PITCH", "+0Hz")
WPS_DRAFT = 2.45


def load_script():
    return json.load(open(SCRIPT, encoding="utf-8"))


def ffdecode(path, sr=SR):
    """Любой звук -> моно float32 через ffmpeg (прямое чтение mp3/mp4 библиотеками ненадёжно)."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "ignore"))
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def save_wav(path, x, sr=SR):
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def trim(x, sr=SR, thr=0.012, pad=0.04):
    env = np.abs(x); idx = np.where(env > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(pad * sr)); b = min(len(x), idx[-1] + int(pad * 2 * sr))
    return x[a:b]


async def _edge_one(text, out, plain=False):
    import edge_tts
    c = edge_tts.Communicate(text, VOICE) if plain else edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH)
    await c.save(out)


def cmd_tts():
    os.makedirs(VDIR, exist_ok=True)
    who = sys.argv[sys.argv.index("--who") + 1] if "--who" in sys.argv else "narr"
    for ln in load_script():
        if ln.get("who", "narr") != who:
            print(f"  {ln['id']}: голос '{ln.get('who', 'narr')}' — другим запуском (--who {ln.get('who', 'narr')}), пропуск"); continue
        mp3 = os.path.join(VDIR, ln["id"] + ".mp3"); wav = os.path.join(VDIR, ln["id"] + ".wav")
        if os.path.exists(wav) and "--force" not in sys.argv:
            print(f"  {ln['id']}: уже есть, пропуск (перезаписать: --force)"); continue
        ok = False
        for attempt in range(1, 11):
            try:
                # сервис часто отвечает «NoAudioReceived»: ждём и повторяем; с 6-й попытки — без rate/pitch
                if attempt > 1: time.sleep(min(12, 2 * attempt))
                asyncio.run(asyncio.wait_for(_edge_one(ln["text"], mp3, plain=attempt > 5), timeout=45))
                if os.path.getsize(mp3) > 2000:
                    ok = True; break
            except Exception as e:  # NoAudioReceived, тайм-аут, сеть
                print(f"  {ln['id']}: попытка {attempt} не удалась ({type(e).__name__}), повтор")
        if not ok:
            sys.exit(f"edge-tts не ответил на строку {ln['id']} за 10 попыток — проверь интернет и запусти ещё раз")
        x = trim(ffdecode(mp3)); x = x / (np.max(np.abs(x)) + 1e-6) * 0.9
        save_wav(wav, x); os.remove(mp3)
        print(f"  {ln['id']}: {len(x)/SR:.2f} c")
    print("Голос:", VOICE, RATE, PITCH)


def whisper_words(x16, prompt=None, vad=False):
    from faster_whisper import WhisperModel
    global _M
    try:
        _M
    except NameError:
        _M = WhisperModel(os.environ.get("WI_WHISPER", "small"), device="cpu", compute_type="int8")
    segs, _ = _M.transcribe(x16, language="ru", word_timestamps=True, initial_prompt=prompt, vad_filter=vad, beam_size=5)
    out = []
    for s in segs:
        for w in (s.words or []):
            out.append((w.word.strip(), float(w.start), float(w.end)))
    return out


def norm(w):
    return re.sub(r"[^а-яёa-z0-9]", "", w.lower().replace("ё", "е"))


def align_line(x, text):
    """Тайминги слов строки. До 3 проходов распознавания; если слова не сошлись — равномерно по длине слов."""
    words = [w for w in text.split() if norm(w)]
    x16 = np.interp(np.arange(0, len(x), SR / 16000), np.arange(len(x)), x).astype(np.float32)
    best = None
    for prompt, vad in ((text, False), (None, False), (text, True)):
        try:
            got = whisper_words(x16, prompt, vad)
        except Exception as e:
            print("   распознавание упало:", e); continue
        if len(got) == len(words):
            best = got; break
        if best is None or abs(len(got) - len(words)) < abs(len(best) - len(words)):
            best = got
    dur = len(x) / SR
    if best and len(best) == len(words):
        return [{"w": w, "s": round(max(0, g[1]), 3), "e": round(min(dur, g[2]), 3)} for w, g in zip(words, best)], True
    # запасной вариант: пропорционально числу букв
    tot = sum(len(norm(w)) + 1 for w in words); t = 0.03; out = []
    for w in words:
        d = (dur - 0.08) * (len(norm(w)) + 1) / tot
        out.append({"w": w, "s": round(t, 3), "e": round(t + d * 0.92, 3)}); t += d
    return out, False


def squeeze(x, max_pause=0.28, thr=0.012):
    """Сжать паузы внутри строки до max_pause секунд (edge-tts делает долгие паузы на точках)."""
    win = int(0.02 * SR); n = len(x) // win
    loud = np.array([np.abs(x[i * win:(i + 1) * win]).max() > thr for i in range(n)])
    keep = np.ones(n, dtype=bool); run = 0
    for i in range(n):
        run = 0 if loud[i] else run + 1
        if run * 0.02 > max_pause: keep[i] = False
    return np.concatenate([x[i * win:(i + 1) * win] for i in range(n) if keep[i]] + [x[n * win:]])


def tempo(path, k):
    """Ускорить без изменения высоты (ffmpeg atempo)."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-filter:a", f"atempo={k}", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def place(ln, lines):
    if "rel" in ln:
        rid, edge = ln["rel"].split("."); return lines[rid][edge] + ln.get("plus", 0)
    return ln.get("at", ln.get("plus", 0))


def write_outputs(lines, words, dur, placeholder=False):
    os.makedirs(os.path.dirname(WORDS), exist_ok=True)
    json.dump([[w["s"], w["e"], w["w"]] for w in words], open(WORDS, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"lines": lines, "dur": round(dur, 2), "placeholder": placeholder}, open(LINES_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def cmd_build():
    script = load_script(); lines = {}; words = []; clips = []
    k = float(os.environ.get("WI_TEMPO", "1.0"))
    for a in sys.argv:
        if a.startswith("--tempo="): k = float(a.split("=")[1])
    for ln in script:
        path = os.path.join(VDIR, ln["id"] + ".wav")
        x = squeeze(tempo(path, k) if abs(k - 1) > 0.01 else ffdecode(path))
        at = place(ln, lines)
        prev_end = max([v["e"] for v in lines.values()], default=0)
        if at < prev_end + 0.12:
            print(f"  ! {ln['id']} наезжает на предыдущую строку, сдвиг на {prev_end + 0.12 - at:.2f} c"); at = prev_end + 0.12
        ws, exact = align_line(x, ln["text"])
        lines[ln["id"]] = {"s": round(at, 3), "e": round(at + len(x) / SR, 3)}
        for w in ws:
            words.append({"w": w["w"], "s": round(at + w["s"], 3), "e": round(at + w["e"], 3)})
        clips.append((at, x))
        print(f"  {ln['id']:6s} {at:6.2f}–{at + len(x)/SR:6.2f}  слова: {'по распознаванию' if exact else 'РАВНОМЕРНО (распознавание не сошлось)'}")
    dur = max(at + len(x) / SR for at, x in clips) + 0.8
    track = np.zeros(int(dur * SR), dtype=np.float32)
    for at, x in clips:
        i = int(at * SR); track[i:i + len(x)] += x
    save_wav(os.path.join(VDIR, "narr.wav"), track)
    write_outputs(lines, words, dur)
    n = len(words); sp = sum(v["e"] - v["s"] for v in lines.values())
    print(f"Готово: voice/narr.wav {dur:.1f} c, {n} слов, темп {n / sp:.2f} сл/с (норма 2,3–2,6 = 140–155 в минуту) -> {WORDS}")
    print(f"Длительность фильма: DUR = {dur:.2f} в src/film/film.ts (или voEnd() из kit/words.ts)")


def cmd_draft():
    """Черновой words.json без звука: кадры ставятся на слова до озвучки, после build склейки сами переедут."""
    lines = {}; words = []; t = 0; step = 1 / WPS_DRAFT
    for ln in load_script():
        at = max(place(ln, lines), max([v["e"] for v in lines.values()], default=0) + 0.12 if lines else 0)
        t = at
        for w in [w for w in ln["text"].split() if norm(w)]:
            words.append({"w": w, "s": round(t, 2), "e": round(t + step * 0.85, 2)}); t += step
        lines[ln["id"]] = {"s": round(at, 2), "e": round(t, 2)}
    write_outputs(lines, words, t + 0.8, placeholder=True)
    print(f"Черновые тайминги: {t + 0.8:.1f} c (без звука) -> {WORDS}. После озвучки запусти build.")
    for k, v in lines.items(): print(f"  {k:6s} {v['s']:6.2f}–{v['e']:6.2f}")


def narr_lines():
    """строки рассказчика, при --from/--to — только диапазон"""
    s = [l for l in load_script() if l.get("who", "narr") == "narr"]
    ids = [l["id"] for l in s]; a = sys.argv
    i0 = ids.index(a[a.index("--from") + 1]) if "--from" in a else 0
    i1 = ids.index(a[a.index("--to") + 1]) if "--to" in a else len(ids) - 1
    return s[i0:i1 + 1]


def cmd_text():
    s = narr_lines(); t = " ".join(l["text"].strip() for l in s)
    n = len([w for w in t.split() if norm(w)])
    print(t); print(f"\n[{len(s)} строк, {n} слов, ≈ {n / 2.9:.0f} с при 2,9 сл/с]", file=sys.stderr)


def cmd_split(take):
    """Один дубль из браузера -> строки. Режем по распознанным словам на границах строк."""
    script = narr_lines(); os.makedirs(VDIR, exist_ok=True)
    x = ffdecode(take); x16 = ffdecode(take, 16000)
    full = " ".join(l["text"] for l in script)
    got = None
    for prompt, vad in ((full[:200], False), (None, False), (full[:200], True)):
        got = whisper_words(x16, prompt, vad)
        need = sum(len([w for w in l["text"].split() if norm(w)]) for l in script)
        print(f"  распознано {len(got)} слов из {need}")
        if abs(len(got) - need) <= max(2, need * 0.04):
            break
    i = 0
    for k, ln in enumerate(script):
        n = len([w for w in ln["text"].split() if norm(w)])
        seg = got[i:i + n] if k < len(script) - 1 else got[i:]
        if not seg:
            sys.exit("Не хватило слов для строки " + ln["id"] + " — перегенерируй дубль или используй tts")
        a = max(0, seg[0][1] - 0.08); b = min(len(x) / SR, seg[-1][2] + 0.15)
        if k < len(script) - 1 and i + n < len(got):
            b = min(b, got[i + n][1] - 0.02)
        y = trim(x[int(a * SR):int(b * SR)]); y = y / (np.max(np.abs(y)) + 1e-6) * 0.9
        save_wav(os.path.join(VDIR, ln["id"] + ".wav"), y); i += n
        print(f"  {ln['id']}: {a:.2f}–{b:.2f}  «{' '.join(s[0] for s in seg)}»")


def cmd_grab(out):
    """Буфер обмена -> wav. Страница кладёт туда 'WIWAV:' + base64 (или data:audio/...;base64,...)."""
    import base64
    if os.name == "nt":
        txt = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True, text=True).stdout
    else:
        txt = subprocess.run(["pbpaste"] if sys.platform == "darwin" else ["xclip", "-o", "-selection", "clipboard"], capture_output=True, text=True).stdout
    txt = (txt or "").strip()
    if not txt.startswith("WIWAV:"):
        sys.exit("В буфере нет дубля (ожидался префикс WIWAV:) — повтори шаг с кликом на странице (VOICE.md)")
    body = txt[6:]; body = body[body.index(",") + 1:] if body.startswith("data:") else body
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True); open(out, "wb").write(base64.b64decode(body))
    x = ffdecode(out); print(f"сохранено {out}: {len(x) / SR:.1f} с")
    if os.name == "nt": subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard ' '"])


def cmd_latest(minutes):
    d = os.path.join(os.path.expanduser("~"), "Downloads"); now = time.time(); best = None
    for f in os.listdir(d) if os.path.isdir(d) else []:
        p = os.path.join(d, f)
        if f.lower().endswith((".wav", ".mp3", ".m4a", ".ogg")) and now - os.path.getmtime(p) < minutes * 60:
            if best is None or os.path.getmtime(p) > os.path.getmtime(best): best = p
    if not best: sys.exit(f"В «Загрузках» нет звука за последние {minutes} мин")
    out = os.path.join(VDIR, "take" + os.path.splitext(best)[1].lower()); os.makedirs(VDIR, exist_ok=True); shutil.copy2(best, out)
    print("взят", best, "->", out)


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "tts": cmd_tts()
    elif c == "build": cmd_build()
    elif c == "draft": cmd_draft()
    elif c == "split" and len(sys.argv) > 2: cmd_split(sys.argv[2])
    elif c == "text": cmd_text()
    elif c == "grab": cmd_grab(sys.argv[2] if len(sys.argv) > 2 else os.path.join(VDIR, "take.wav"))
    elif c == "latest": cmd_latest(float(sys.argv[2]) if len(sys.argv) > 2 else 15)
    else: print(__doc__)
