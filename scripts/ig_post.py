"""Публикует одно видео как Reel в Instagram.
Сначала resumable-загрузка напрямую в Meta; если не вышло — через временную публичную ссылку.
Аргументы: путь к mp4, путь к txt с подписью. Токен — из env INSTAGRAM_TOKEN."""
import json, os, subprocess, sys, time, urllib.parse, urllib.request, urllib.error

TOK = os.environ["INSTAGRAM_TOKEN"].strip()
IG = os.environ.get("IG_ID", "17841433955870155")
VER = os.environ.get("GRAPH_VER", "v27.0")
API = f"https://graph.facebook.com/{VER}"
if TOK.startswith("IG"):  # токен «вход через Instagram» → другой адрес API и свой ID аккаунта
    API = "https://graph.instagram.com/v23.0"
    try:
        with urllib.request.urlopen(f"{API}/me?fields=user_id,username&access_token={TOK}", timeout=60) as _r:
            _me = json.loads(_r.read().decode())
        IG = str(_me.get("user_id") or _me.get("id") or IG)
        print("instagram login:", _me.get("username"), IG)
    except Exception as _e:
        print("instagram login check failed:", str(_e)[:200])
video, cap_file = sys.argv[1], sys.argv[2]
caption = open(cap_file, encoding="utf-8").read().strip()
size = os.path.getsize(video)


def call(method, url, data=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        try:
            return e.code, json.loads(txt)
        except Exception:
            return e.code, {"raw": txt[:300]}


def clean(x):
    return json.dumps(x, ensure_ascii=False).replace(TOK, "***")[:400]


def container(**kw):
    st, r = call("POST", f"{API}/{IG}/media", dict(media_type="REELS", caption=caption, share_to_feed="true",
                                                  access_token=TOK, **kw))
    print("container:", st, clean(r))
    return r if st == 200 else None


def wait(cid):
    for _ in range(60):
        time.sleep(10)
        st, r = call("GET", f"{API}/{cid}?fields=status_code,status&access_token={TOK}")
        code = r.get("status_code")
        print("status:", code, r.get("status", ""))
        if code == "FINISHED":
            return True
        if code in ("ERROR", "EXPIRED"):
            return False
    return False


def curl_upload(uri, extra):
    out = subprocess.run(["curl", "-sS", "-X", "POST", uri, "-H", f"Authorization: OAuth {TOK}", "-H", "offset: 0",
                          "-H", f"file_size: {size}", *extra, "--data-binary", f"@{video}", "-w", "\nHTTP %{http_code}"],
                         capture_output=True, text=True)
    res = (out.stdout + out.stderr).replace(TOK, "***")
    print("upload:", res[-300:].replace("\n", " "))
    return "HTTP 200" in res


def try_resumable():
    for extra in ([], ["-H", "Content-Type: application/octet-stream"]):
        r = container(upload_type="resumable")
        if not r:
            return None
        uri = r.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{VER}/{r['id']}"
        if curl_upload(uri, extra) and wait(r["id"]):
            return r["id"]
    return None


def temp_url():
    tries = [["curl", "-sS", "-m", "300", "-F", f"files[]=@{video}", "https://uguu.se/upload?output=text"]]
    for cmd in tries:
        out = subprocess.run(cmd, capture_output=True, text=True)
        cand = out.stdout.strip()
        print("host try:", cmd[-1], "->", cand[:150].replace("\n", " "))
        if cand.startswith("https://") and len(cand) < 200:
            return cand
    return ""


def try_url():
    url = temp_url()
    if not url:
        return None
    r = container(video_url=url)
    return r["id"] if r and wait(r["id"]) else None


PUB = os.environ.get("VIDEO_URL", "").strip()
if PUB:
    r = container(video_url=PUB)
    cid = r["id"] if r and wait(r["id"]) else None
else:
    cid = try_resumable() or try_url()
if not cid:
    print("FAILED: не удалось загрузить видео")
    sys.exit(1)
st, r = call("POST", f"{API}/{IG}/media_publish", dict(creation_id=cid, access_token=TOK))
print("publish:", st, clean(r))
if st != 200:
    sys.exit(1)
st, r = call("GET", f"{API}/{r['id']}?fields=permalink,timestamp&access_token={TOK}")
print("POSTED:", clean(r))
name = os.environ.get("POST_NAME", "").strip()
if name and st == 200:
    import csv
    with open("/tmp/ig_row.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([name, "radio" if name.startswith("igr") else ("grammar" if name.startswith("gram") else "dialog"), r.get("id"), r.get("timestamp"), r.get("permalink")])
