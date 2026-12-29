#!/usr/bin/env python3
"""Озвучка фраз для TikTok-видео: tiktok/<имя>.json → tiktok/<имя>/<id>.mp3.
Голоса берутся из scripts/voices.json (роли W, F, F2, M …). Уже готовые файлы не трогает."""
import glob, json, os, sys, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "scripts", "voices.json"), encoding="utf-8"))
API = "https://api.elevenlabs.io/v1"


def call(method, url, key, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:  # показываем причину от ElevenLabs (квота, голос и т. п.)
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}") from None


def main():
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        print("Нет ключа ELEVENLABS_API_KEY"); return 1
    try:
        sub = json.loads(call("GET", f"{API}/user/subscription", key))
        print("Осталось символов:", sub["character_limit"] - sub["character_count"])
    except Exception as e:  # ключ может не иметь права читать подписку
        print("Остаток не узнать:", e)
    for spec in sorted(glob.glob(os.path.join(ROOT, "tiktok", "*.json"))):
        d = json.load(open(spec, encoding="utf-8"))
        if not isinstance(d, dict) or "lines" not in d:   # служебные json (тайминги и т. п.) — пропускаем
            continue
        out = spec[:-5]; os.makedirs(out, exist_ok=True)
        settings = {**CFG["voice_settings"], **d.get("voice_settings", {})}
        for line in d["lines"]:
            path = os.path.join(out, line["id"] + ".mp3")
            if os.path.exists(path):
                continue
            voice = line.get("voice") or CFG["roles"][line["role"]]["id"]
            vs = {**settings, **line.get("settings", {})}
            try:
                body = {"text": line["text"], "model_id": CFG["model_id"], "voice_settings": vs}
                if line.get("timestamps"):  # время каждого символа — для подсветки слов в видео
                    import base64
                    r = json.loads(call("POST", f"{API}/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128", key, body))
                    audio = base64.b64decode(r["audio_base64"])
                    json.dump(r.get("alignment"), open(os.path.join(out, line["id"] + ".align.json"), "w"), ensure_ascii=False)
                else:
                    audio = call("POST", f"{API}/text-to-speech/{voice}?output_format=mp3_44100_128", key, body)
            except Exception as e:
                print("Ошибка", os.path.relpath(path, ROOT), e)
                continue
            open(path, "wb").write(audio)
            print("OK", os.path.relpath(path, ROOT), len(line["text"]), "симв.")
        # фоновые звуки: генератор звуковых эффектов ElevenLabs
        for fx in d.get("sfx", []):
            path = os.path.join(out, fx["id"] + ".mp3")
            if os.path.exists(path):
                continue
            try:
                audio = call("POST", f"{API}/sound-generation?output_format=mp3_44100_128", key,
                             {"text": fx["text"], "duration_seconds": fx.get("duration", 20), "prompt_influence": 0.5})
                open(path, "wb").write(audio)
                print("SFX", os.path.relpath(path, ROOT))
            except Exception as e:  # фон не обязателен — видео соберётся и без него
                print("SFX не получился:", fx["id"], e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
