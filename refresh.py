"""Refresh the parts of the site that come from the YouTube channel.

Rewrites, in place, only what sits between markers:
    youtube/index.html
        <!--#stats-->   the "N videos, N views" line
        <!--#videos-->  the list of full-length videos, newest first
        <!--#jsonld-->  VideoObject structured data, so search engines index the videos as videos
    youtube/shorts/index.html
        <!--#shorts-->  a grid of embedded players, one per Short
    index.html
        <!--#shorts-->  the newest three Shorts

    python3 refresh.py              # pull from the API and rewrite every region
    python3 refresh.py --check      # report what is stale, write nothing
    python3 refresh.py --from-page  # offline: rebuild the lists from the JSON-LD already on /youtube/

Credentials, first match wins:
    YOUTUBE_API_KEY in the environment: a plain Data API key, enough for public data. This is
        what the daily GitHub Action uses (.github/workflows/refresh-youtube.yml).
    ~/.secrets/youtube_token.json with ~/streamtools/upload.py: the OAuth pair used for uploads.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from html import escape as esc

ROOT = os.path.dirname(os.path.abspath(__file__))
YT_PAGE = os.path.join(ROOT, "youtube", "index.html")
SHORTS_PAGE = os.path.join(ROOT, "youtube", "shorts", "index.html")
HOME_PAGE = os.path.join(ROOT, "index.html")
HANDLE = "@chasungambols"
API = "https://www.googleapis.com/youtube/v3/"
SECRETS = os.path.expanduser("~/.secrets")
SHORT_MAX_SECONDS = 180  # YouTube counts vertical uploads up to three minutes as Shorts
HOME_SHORTS = 3


def region(name):
    return re.compile(rf"<!--#{name}-->(.*?)<!--/#{name}-->", re.S)


# ---------- fetching ----------

def api_caller():
    key = os.environ.get("YOUTUBE_API_KEY")
    if key:
        def call(path, **params):
            params["key"] = key
            return json.load(urllib.request.urlopen(API + path + "?" + urllib.parse.urlencode(params), timeout=30))
        return call, {"forHandle": HANDLE}

    spec = importlib.util.spec_from_file_location("up", os.path.expanduser("~/streamtools/upload.py"))
    if spec is None or spec.loader is None:
        raise SystemExit("set YOUTUBE_API_KEY, or keep ~/streamtools/upload.py for the OAuth token refresh")
    up = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(up)
    tok = up.refresh_token(json.load(open(os.path.join(SECRETS, "youtube_token.json"))))

    def call(path, **params):
        req = urllib.request.Request(API + path + "?" + urllib.parse.urlencode(params),
                                     headers={"Authorization": "Bearer " + tok})
        return json.load(urllib.request.urlopen(req, timeout=30))
    return call, {"mine": "true"}


def channel_data():
    call, which = api_caller()
    ch = call("channels", part="statistics,contentDetails", **which)["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        params = {"part": "contentDetails", "maxResults": 50, "playlistId": uploads}
        if token:
            params["pageToken"] = token
        data = call("playlistItems", **params)
        ids += [i["contentDetails"]["videoId"] for i in data["items"]]
        token = data.get("nextPageToken")
        if not token:
            break
    videos = []
    for i in range(0, len(ids), 50):
        batch = call("videos", part="snippet,contentDetails,statistics,status", id=",".join(ids[i:i + 50]))
        for v in batch["items"]:
            if v["status"]["privacyStatus"] != "public":
                continue
            s, thumbs = v["snippet"], v["snippet"].get("thumbnails", {})
            videos.append({
                "id": v["id"],
                "title": s["title"],
                "published": s["publishedAt"][:10],
                "duration": v["contentDetails"]["duration"],
                "views": int(v.get("statistics", {}).get("viewCount", 0)),
                "thumb": (thumbs.get("maxres") or thumbs.get("high") or thumbs.get("medium") or {}).get("url", ""),
            })
    videos.sort(key=lambda v: v["published"], reverse=True)
    return ch["statistics"], videos


def videos_from_page():
    """The video list as the last API refresh left it in /youtube/'s JSON-LD."""
    found = region("jsonld").search(open(YT_PAGE, encoding="utf-8").read())
    blob = json.loads(re.search(r"<script[^>]*>(.*)</script>", found.group(1), re.S).group(1))
    return [{"id": i["url"].rsplit("/", 1)[-1], "title": i["name"], "published": i["uploadDate"],
             "duration": i["duration"], "views": i.get("interactionStatistic", {}).get("userInteractionCount"),
             "thumb": (i.get("thumbnailUrl") or [""])[0]} for i in blob["itemListElement"]]


# ---------- rendering ----------

def seconds(duration):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not m:
        return 0
    h, mi, s = (int(g or 0) for g in m.groups())
    return h * 3600 + mi * 60 + s


def is_short(v):
    return 0 < seconds(v["duration"]) <= SHORT_MAX_SECONDS


def length(v):
    total = seconds(v["duration"])
    return f"{total // 3600} h {total % 3600 // 60} min" if total >= 3600 else f"{total // 60} min"


def views(n):
    return "" if n is None else f" &middot; {n:,} view{'' if n == 1 else 's'}"


def stats_line(stats, videos):
    return f"{len(videos)} videos &middot; {int(stats['viewCount']):,} views to date"


def video_list(videos):
    rows = []
    for n, v in enumerate(v for v in videos if not is_short(v)):
        rows.append(
            f'<article class="post{" alt" if n % 2 else ""}"><div class="entry">'
            f'<a href="https://youtu.be/{v["id"]}"><img src="https://i.ytimg.com/vi/{v["id"]}/mqdefault.jpg" '
            f'alt="" loading="lazy" width="320" height="180"></a>'
            f'<div><h3><a href="https://youtu.be/{v["id"]}">{esc(v["title"])}</a></h3>'
            f'<p class="muted">{length(v)}{views(v.get("views"))} &middot; {v["published"]}</p></div>'
            f'</div></article>')
    return "\n".join(rows)


def shorts_grid(videos, limit=None):
    """Lazy-loading embeds from youtube-nocookie, which sets no cookies until play is pressed."""
    shorts = [v for v in videos if is_short(v)][:limit]
    out = ['<div class="shorts">']
    for v in shorts:
        title = esc(v["title"])
        out.append(f'<figure><iframe src="https://www.youtube-nocookie.com/embed/{v["id"]}" title="{title}" '
                   f'loading="lazy" allow="encrypted-media; picture-in-picture; web-share" allowfullscreen></iframe>'
                   f'<figcaption><a href="https://youtube.com/shorts/{v["id"]}">{title}</a> &middot; {v["published"]}</figcaption></figure>')
    out.append("</div>")
    return "\n".join(out)


def jsonld(videos):
    items = []
    for v in videos:
        item = {
            "@type": "VideoObject",
            "name": v["title"],
            "uploadDate": v["published"],
            "duration": v["duration"],
            "thumbnailUrl": [v["thumb"]] if v.get("thumb") else [],
            "url": f"https://youtu.be/{v['id']}",
            "embedUrl": f"https://www.youtube.com/embed/{v['id']}",
            "publisher": {"@type": "Organization", "name": "VHSgreed", "url": "https://vhsgreed.win/"},
        }
        if v.get("views") is not None:
            item["interactionStatistic"] = {"@type": "InteractionCounter",
                                            "interactionType": {"@type": "WatchAction"},
                                            "userInteractionCount": v["views"]}
        items.append(item)
    blob = {"@context": "https://schema.org", "@type": "ItemList",
            "name": "VHSgreed videos", "numberOfItems": len(items), "itemListElement": items}
    return '<script type="application/ld+json">\n' + json.dumps(blob, indent=1, ensure_ascii=False) + "\n</script>"


# ---------- writing ----------

def fill(path, regions, check):
    """Replace each named region's contents; return True if the file changed."""
    text = open(path, encoding="utf-8").read()
    new = text
    for name, body in regions.items():
        inline = name == "stats"
        new = region(name).sub(lambda m: f"<!--#{name}-->" + (body if inline else f"\n{body}\n") + f"<!--/#{name}-->", new)
    if new != text and not check:
        open(path, "w", encoding="utf-8").write(new)
    return new != text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report stale pages, write nothing")
    ap.add_argument("--from-page", action="store_true", help="offline: reuse the video list on /youtube/")
    args = ap.parse_args()

    if args.from_page:
        stats, videos = None, videos_from_page()
    else:
        stats, videos = channel_data()

    yt = {"videos": video_list(videos), "jsonld": jsonld(videos)}
    if stats:
        yt["stats"] = stats_line(stats, videos)
    stale = [os.path.relpath(p, ROOT) for p, regions in (
        (YT_PAGE, yt),
        (SHORTS_PAGE, {"shorts": shorts_grid(videos)}),
        (HOME_PAGE, {"shorts": shorts_grid(videos, HOME_SHORTS)}),
    ) if fill(p, regions, args.check)]

    if not stale:
        print("current")
        return 0
    print(("stale: " if args.check else "updated: ") + ", ".join(stale))
    return 1 if args.check else 0


if __name__ == "__main__":
    sys.exit(main())
