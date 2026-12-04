"""Refresh the parts of the site that come from the channel itself.

Updates, in place, only what sits between markers:
    <!--#stats-->  the "N videos / N views" line on /youtube/
    <!--#jsonld--> VideoObject structured data, so search engines can index the videos
                   as videos rather than as a list of links

    python3 refresh.py            # pull from the API and rewrite both regions
    python3 refresh.py --check    # report whether they are stale, write nothing

Needs ~/.secrets/youtube_client.json and youtube_token.json, the same pair upload.py uses.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(ROOT, "youtube", "index.html")
SECRETS = os.path.expanduser("~/.secrets")
STATS = re.compile(r"<!--#stats-->(.*?)<!--/#stats-->", re.S)
JSONLD = re.compile(r"<!--#jsonld-->(.*?)<!--/#jsonld-->", re.S)


def load_upload_module():
    spec = importlib.util.spec_from_file_location("up", os.path.expanduser("~/streamtools/upload.py"))
    if spec is None or spec.loader is None:
        raise SystemExit("cannot load ~/streamtools/upload.py (needed for the token refresh)")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def api():
    up = load_upload_module()
    token = json.load(open(os.path.join(SECRETS, "youtube_token.json")))
    tok = up.refresh_token(token)

    def call(url):
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
        return json.load(urllib.request.urlopen(req, timeout=30))

    return call


def channel_data(call):
    ch = call("https://www.googleapis.com/youtube/v3/channels?part=statistics,contentDetails&mine=true")["items"][0]
    stats = ch["statistics"]
    playlist = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        url = (f"https://www.googleapis.com/youtube/v3/playlistItems?part=contentDetails"
               f"&maxResults=50&playlistId={playlist}" + (f"&pageToken={token}" if token else ""))
        data = call(url)
        ids += [i["contentDetails"]["videoId"] for i in data["items"]]
        token = data.get("nextPageToken")
        if not token:
            break
    videos = []
    for i in range(0, len(ids), 50):
        batch = call("https://www.googleapis.com/youtube/v3/videos?part=snippet,contentDetails,status&id="
                     + ",".join(ids[i:i + 50]))
        for v in batch["items"]:
            if v["status"]["privacyStatus"] != "public":
                continue
            s = v["snippet"]
            videos.append({
                "id": v["id"],
                "title": s["title"],
                "published": s["publishedAt"][:10],
                "duration": v["contentDetails"]["duration"],
                "thumb": (s.get("thumbnails", {}).get("maxres") or s.get("thumbnails", {}).get("high")
                          or s.get("thumbnails", {}).get("medium") or {}).get("url", ""),
            })
    videos.sort(key=lambda v: v["published"], reverse=True)
    return stats, videos


def iso8601(seconds):
    h, m, s = seconds // 3600, (seconds % 3600) // 60, seconds % 60
    out = "PT"
    if h:
        out += f"{h}H"
    if m:
        out += f"{m}M"
    out += f"{s}S"
    return out


def human(duration):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not m:
        return duration
    hours, mins, secs = (int(g or 0) for g in m.groups())
    total = hours * 3600 + mins * 60 + secs
    return f"{total // 60} min" if total >= 60 else f"{total}s"


def stats_line(stats, videos):
    return f"{len(videos)} videos &middot; {int(stats['viewCount']):,} views to date"


def jsonld(videos):
    items = []
    for v in videos:
        items.append({
            "@type": "VideoObject",
            "name": v["title"],
            "uploadDate": v["published"],
            "duration": v["duration"],
            "thumbnailUrl": [v["thumb"]] if v["thumb"] else [],
            "url": f"https://youtu.be/{v['id']}",
            "embedUrl": f"https://www.youtube.com/embed/{v['id']}",
            "publisher": {"@type": "Organization", "name": "vhsgreed", "url": "https://vhsgreed.win/"},
        })
    blob = {"@context": "https://schema.org", "@type": "ItemList",
            "name": "vhsgreed videos", "numberOfItems": len(items), "itemListElement": items}
    return '<script type="application/ld+json">\n' + json.dumps(blob, indent=1, ensure_ascii=False) + "\n</script>"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    stats, videos = channel_data(api())
    html = open(PAGE, encoding="utf-8").read()
    new_stats = stats_line(stats, videos)
    new_ld = jsonld(videos)
    updated = STATS.sub(lambda m: f"<!--#stats-->{new_stats}<!--/#stats-->", html)
    updated = JSONLD.sub(lambda m: f"<!--#jsonld-->\n{new_ld}\n<!--/#jsonld-->", updated)
    if updated == html:
        print("already current:", new_stats)
        return 0
    if args.check:
        current = STATS.search(html)
        print(f"stale: page says {current.group(1) if current else 'nothing'!r}, API says {new_stats!r}")
        return 1
    open(PAGE, "w", encoding="utf-8").write(updated)
    print("updated:", new_stats, f"| {len(videos)} VideoObject entries")
    return 0


if __name__ == "__main__":
    sys.exit(main())