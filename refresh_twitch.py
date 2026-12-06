"""Refresh the past-broadcast and clip galleries on /twitch/.

Rewrites, in place, only what sits between markers in twitch/index.html:
    <!--#twitch-stats-->  the "N broadcasts / N clips" line
    <!--#twitch-vods-->   one tile per VOD, newest first
    <!--#twitch-clips-->  one tile per clip, the 100 most viewed, most viewed first

    python3 refresh_twitch.py            # pull from Twitch and rewrite the regions
    python3 refresh_twitch.py --check    # report whether they are stale, write nothing

Rerun it after streaming: Twitch deletes archived broadcasts after 7 days (60 for
affiliates and partners), and a tile for a deleted VOD plays an error in the player.

Data comes from Twitch's public web GraphQL endpoint with the client id twitch.tv itself
sends, so no app registration or secret is needed. It is not a documented API: if it
starts answering with errors, register an app and switch to Helix (/videos, /clips).
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(ROOT, "twitch", "index.html")
LOGIN = "chasungambols"
GQL = "https://gql.twitch.tv/gql"
WEB_CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"
REGION = re.compile(r"<!--#(twitch-(?:stats|vods|clips))-->(.*?)<!--/#\1-->", re.S)
THUMB_SIZE = re.compile(r"-\d+x\d+\.jpg$")


def gql(query, variables):
    req = urllib.request.Request(
        GQL, data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Client-Id": WEB_CLIENT_ID, "Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if out.get("errors"):
        raise SystemExit(f"twitch gql error: {out['errors']}")
    return out["data"]


def fetch_vods():
    q = """query($login:String!,$after:Cursor){ user(login:$login){ videos(first:100, after:$after){
        pageInfo{hasNextPage} edges{cursor node{id title lengthSeconds createdAt viewCount broadcastType
        previewThumbnailURL(width:320,height:180) game{name}}}}}}"""
    return paged(q, "videos")


def fetch_clips():
    """The 100 most viewed clips. Only one page: the web endpoint answers any `after` cursor on
    clips with IntegrityCheckFailed (it wants a browser integrity token). All clips would need
    Helix /clips with a registered app."""
    q = """query($login:String!){ user(login:$login){ clips(first:100,
        criteria:{period:ALL_TIME, sort:VIEWS_DESC}){ edges{node{slug title
        viewCount durationSeconds createdAt thumbnailURL(width:320,height:180) game{name}}}}}}"""
    user = gql(q, {"login": LOGIN})["user"]
    if user is None:
        raise SystemExit(f"no twitch user {LOGIN!r}")
    return [e["node"] for e in user["clips"]["edges"]]


def paged(query, field):
    items, after = [], None
    while True:
        user = gql(query, {"login": LOGIN, "after": after})["user"]
        if user is None:
            raise SystemExit(f"no twitch user {LOGIN!r}")
        conn = user[field]
        items += [e["node"] for e in conn["edges"]]
        if not conn["pageInfo"]["hasNextPage"] or not conn["edges"]:
            return items
        after = conn["edges"][-1]["cursor"]


def length(seconds):
    h, m, s = seconds // 3600, (seconds % 3600) // 60, seconds % 60
    if h:
        return f"{h}h {m:02d}m"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def views(n):
    return f"{n:,} view" + ("" if n == 1 else "s")


def tile(kind, key, href, thumb, title, meta, indent="  "):
    e = html.escape
    thumb = THUMB_SIZE.sub("-320x180.jpg", thumb or "")
    return (f'{indent}<figure>\n'
            f'{indent}  <a href="{e(href)}" data-{kind}="{e(key)}"><img src="{e(thumb)}" alt="" '
            f'loading="lazy" width="320" height="180"></a>\n'
            f'{indent}  <figcaption><a href="{e(href)}" data-{kind}="{e(key)}">{e(title.strip() or "untitled")}</a>'
            f'<br>{meta}</figcaption>\n'
            f'{indent}</figure>')


def vod_tiles(vods):
    out = []
    for v in sorted(vods, key=lambda v: v["createdAt"], reverse=True):
        game = (v.get("game") or {}).get("name")
        meta = " &middot; ".join(html.escape(x) for x in filter(None, [
            length(v["lengthSeconds"]), views(v["viewCount"]), game, v["createdAt"][:10]]))
        out.append(tile("vod", v["id"], f"https://www.twitch.tv/videos/{v['id']}",
                        v["previewThumbnailURL"], v["title"] or "", meta))
    return "\n" + "\n".join(out) + "\n  "


def clip_tiles(clips):
    out = []
    for c in sorted(clips, key=lambda c: (-c["viewCount"], c["createdAt"])):
        game = (c.get("game") or {}).get("name")
        meta = " &middot; ".join(html.escape(x) for x in filter(None, [
            length(c["durationSeconds"]), views(c["viewCount"]), game, c["createdAt"][:10]]))
        out.append(tile("clip", c["slug"], f"https://www.twitch.tv/{LOGIN}/clip/{c['slug']}",
                        c["thumbnailURL"], c["title"] or "", meta))
    return "\n" + "\n".join(out) + "\n  "


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report staleness, write nothing")
    args = ap.parse_args()
    vods, clips = fetch_vods(), fetch_clips()
    new = {
        "twitch-stats": f"{len(vods)} past broadcasts &middot; {len(clips)} most viewed clips",
        "twitch-vods": vod_tiles(vods),
        "twitch-clips": clip_tiles(clips),
    }
    text = open(PAGE, encoding="utf-8").read()
    found = {m.group(1) for m in REGION.finditer(text)}
    missing = set(new) - found
    if missing:
        raise SystemExit(f"twitch/index.html lacks region(s): {', '.join(sorted(missing))}")
    updated = REGION.sub(lambda m: f"<!--#{m.group(1)}-->{new[m.group(1)]}<!--/#{m.group(1)}-->", text)
    if updated == text:
        print("already current:", new["twitch-stats"])
        return 0
    if args.check:
        print("stale; twitch says", new["twitch-stats"])
        return 1
    open(PAGE, "w", encoding="utf-8").write(updated)
    print("updated:", new["twitch-stats"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
