"""Publish a vertical video to the Facebook Page as a Reel (fallback: regular video).
Usage: fb_post.py <video_url> <caption_txt> ; env FB_PAGE_TOKEN, POST_NAME"""
import sys, os, sys, json, time, urllib.request, urllib.parse, urllib.error
T = os.environ["FB_PAGE_TOKEN"].strip()
API = "https://graph.facebook.com/v27.0"
url, cap_path = sys.argv[1], sys.argv[2]
caption = open(cap_path, encoding="utf-8").read().strip()
name = os.environ.get("POST_NAME", "")

def req(u, data=None, headers=None, method=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    r = urllib.request.Request(u, data=body, headers=headers or {}, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        try: return {"error": json.loads(txt).get("error", {})}
        except Exception: return {"error": {"message": txt[:300]}}

_me = req(f"{API}/me?fields=id,name&access_token={T}")
if "id" not in _me:
    print("FB token problem:", (_me.get("error") or {}).get("message", "")[:200]); sys.exit(1)
page = _me["id"]; print("fb page:", _me.get("name"), page)

def reel():
    s = req(f"{API}/{page}/video_reels", {"upload_phase": "start", "access_token": T})
    vid = s.get("video_id")
    if not vid: return None, s
    up = req(f"https://rupload.facebook.com/video-upload/v27.0/{vid}", data={},
             headers={"Authorization": f"OAuth {T}", "file_url": url})
    if not up.get("success"): return None, up
    f = req(f"{API}/{page}/video_reels", {"upload_phase": "finish", "video_id": vid,
            "video_state": "PUBLISHED", "description": caption, "access_token": T})
    if not f.get("success"): return None, f
    for _ in range(40):
        st = req(f"{API}/{vid}?fields=status,permalink_url&access_token={T}")
        ph = st.get("status", {}).get("video_status")
        if ph in ("ready", "published") or st.get("status", {}).get("publishing_phase", {}).get("status") == "complete":
            break
        if ph == "error": return None, st
        time.sleep(10)
    return vid, st

def video():
    v = req(f"{API}/{page}/videos", {"file_url": url, "description": caption, "access_token": T})
    return v.get("id"), v

vid, info = reel()
kind = "reel"
if not vid:
    print("reel failed:", json.dumps(info, ensure_ascii=False)[:300])
    vid, info = video(); kind = "video"
if not vid:
    print("FAILED:", json.dumps(info, ensure_ascii=False)[:300]); sys.exit(1)
link = req(f"{API}/{vid}?fields=permalink_url&access_token={T}").get("permalink_url", "")
if link and link.startswith("/"): link = "https://www.facebook.com" + link
print("FB OK", kind, vid, link)
ts = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime())
open("/tmp/fb_row.csv", "w").write(f"{name},{kind},{vid},{ts},{link}\n")
