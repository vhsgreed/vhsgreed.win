"""Refresh the parts of the site that come from the channel itself.

Updates, in place, only what sits between markers:
    <!--#stats-->  the "N videos / N views" line on /youtube/
    <!--#jsonld--> VideoObject structured data, so search engines can index the videos
                   as videos rather than as a list of links
    <!--#shorts-->  the grid of embedded Shorts on /youtube/shorts/ (every Short)
                   and on the home page (the newest three)

    python3 refresh.py --from-page  # rebuild only the Shorts grids from the video list
                                    # already on /youtube/, no API call and no secrets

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
from html import escape as html_escape

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(ROOT, "youtube", "index.html")
SECRETS = os.path.expanduser("~/.secrets")
STATS = re.compile(r"<!--#stats-->(.*?)<!--/#stats-->", re.S)
JSONLD = re.compile(r"<!--#jsonld-->(.*?)<!--/#jsonld-->", re.S)
SHORTS = re.compile(r"<!--#shorts-->(.*?)<!--/#shorts-->", re.S)
SHORTS_PAGES = {os.path.join(ROOT, "youtube", "shorts", "index.html"): None,  # None: every Short
                os.path.join(ROOT, "index.html"): 3}
SHORT_MAX_SECONDS = 180  # YouTube counts vertical uploads up to three minutes as Shorts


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


def seconds(duration):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not m:
        return 0
    hours, mins, secs = (int(g or 0) for g in m.groups())
    return hours * 3600 + mins * 60 + secs


def shorts_grid(videos, limit=None):
    """One lazy-loading embed per Short, newest first. youtube-nocookie keeps the
    embeds free of tracking cookies until the visitor presses play."""
    shorts = [v for v in videos if 0 < seconds(v["duration"]) <= SHORT_MAX_SECONDS]
    if limit:
        shorts = shorts[:limit]
    out = ['<div class="shorts">']
    for v in shorts:
        title = html_escape(v["title"])
        out.append(f'<figure><iframe src="https://www.youtube-nocookie.com/embed/{v["id"]}" title="{title}" '
                   f'loading="lazy" allow="encrypted-media; picture-in-picture; web-share" allowfullscreen></iframe>'
                   f'<figcaption><a href="https://youtube.com/shorts/{v["id"]}">{title}</a> &middot; {v["published"]}</figcaption></figure>')
    out.append("</div>")
    return "\n".join(out)


def videos_from_page():
    """The video list as the last API refresh left it in /youtube/'s JSON-LD."""
    found = JSONLD.search(open(PAGE, encoding="utf-8").read())
    blob = json.loads(re.search(r"<script[^>]*>(.*)</script>", found.group(1), re.S).group(1))
    return [{"id": i["url"].rsplit("/", 1)[-1], "title": i["name"], "published": i["uploadDate"],
             "duration": i["duration"]} for i in blob["itemListElement"]]


def write_shorts(videos, check=False):
    stale = []
    for path, limit in SHORTS_PAGES.items():
        text = open(path, encoding="utf-8").read()
        new = SHORTS.sub(lambda m: "<!--#shorts-->\n" + shorts_grid(videos, limit) + "\n<!--/#shorts-->", text)
        if new != text:
            stale.append(os.path.relpath(path, ROOT))
            if not check:
                open(path, "w", encoding="utf-8").write(new)
    return stale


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
    ap.add_argument("--from-page", action="store_true", help="rebuild the Shorts grids only, offline")
    args = ap.parse_args()
    if args.from_page:
        stale = write_shorts(videos_from_page(), args.check)
        print(("stale: " if args.check else "updated: ") + ", ".join(stale) if stale else "Shorts grids current")
        return 1 if (args.check and stale) else 0
    stats, videos = channel_data(api())
    shorts_stale = write_shorts(videos, args.check)
    html = open(PAGE, encoding="utf-8").read()
    new_stats = stats_line(stats, videos)
    new_ld = jsonld(videos)
    updated = STATS.sub(lambda m: f"<!--#stats-->{new_stats}<!--/#stats-->", html)
    updated = JSONLD.sub(lambda m: f"<!--#jsonld-->\n{new_ld}\n<!--/#jsonld-->", updated)
    if updated == html:
        print("already current:", new_stats, ("| Shorts grids stale: " + ", ".join(shorts_stale)) if shorts_stale else "")
        return 1 if (args.check and shorts_stale) else 0
    if args.check:
        current = STATS.search(html)
        print(f"stale: page says {current.group(1) if current else 'nothing'!r}, API says {new_stats!r}")
        return 1
    open(PAGE, "w", encoding="utf-8").write(updated)
    print("updated:", new_stats, f"| {len(videos)} VideoObject entries")
    return 0


if __name__ == "__main__":
    sys.exit(main())