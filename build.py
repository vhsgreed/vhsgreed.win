"""Assemble the parts of every page that must not drift.

Three regions are owned by this script: the header block, the nav line and the
footer links line. Each page marks them like this:

    <!--#head-->
      <header class="board-head">...</header>
    <!--/#head-->

    <!--#nav-->
      <nav class="board-nav">...</nav>
    <!--/#nav-->

    <!--#footer-->
      <p>...</p>
    <!--/#footer-->

The head partial wraps the nav region, so nested regions are filled first.
Anything outside the markers is hand-written and this
script never touches it: a page keeps its own body, aside or PIG.

    python3 build.py            # sync every page
    python3 build.py --check    # exit 1 if any page has drifted, change nothing
"""
import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PARTIALS = os.path.join(ROOT, "_partials")
SKIP_DIRS = {"_partials", "node_modules", ".git", "css", "img", "js", "vendor"}
REGIONS = {"head": "head.html", "nav": "nav.html", "footer": "footer.html"}

PAGE_MARKER = re.compile(r"<!--#(head|nav|footer)-->(.*?)<!--/#\1-->", re.S)


def pages():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name.endswith(".html"):
                yield os.path.join(dirpath, name)


def partial(name, indent="  "):
    """The partial's text, nested regions filled first, every line prefixed by indent."""
    path = os.path.join(PARTIALS, name)
    body = open(path, encoding="utf-8").read().strip("\n")
    inner = re.compile(r"(?m)^(?P<lead>[ \t]*)<!--#(?P<name>head|nav|footer)-->\n"
                       r"[ \t]*<!--/#(?P=name)-->")
    body = inner.sub(lambda m: partial(REGIONS[m.group("name")], m.group("lead")), body)
    return "\n".join(indent + line if line.strip() else line for line in body.splitlines())


def sync(text, name):
    """Replace each marked region's contents with the partial, keeping the markers."""
    def repl(m):
        region = m.group(1)
        current = m.group(2)
        indent_match = re.search(r"\n([ \t]+)\S", current)
        indent = indent_match.group(1) if indent_match else "  "
        body = "\n" + partial(REGIONS[region], indent) + "\n"
        return f"<!--#{region}-->{body}<!--/#{region}-->"
    return PAGE_MARKER.sub(repl, text)


def audit():
    """Site rules that must hold on every page, so the skin cannot drift apart again.

    1. /css/site.css is linked, and no other local stylesheet (see STYLE.md)
    2. the page body sits inside a .wrap element, the shared width for header, body and footer
    3. the head, nav and footer regions come from _partials
    """
    problems = []
    for page in sorted(pages()):
        rel = os.path.relpath(page, ROOT)
        if "/demo/" in rel:
            continue  # overlay demos render at canvas size, deliberately unskinned
        text = open(page, encoding="utf-8").read()
        if "/css/site.css" not in text:
            problems.append((rel, "no /css/site.css"))
        for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="(/[^"]+)"', text):
            if href != "/css/site.css":
                problems.append((rel, f"extra stylesheet {href}: put shared rules in /css/site.css"))
        if not re.search(r'class="wrap[ "]', text):
            problems.append((rel, "no .wrap panel"))
        for marker in ("head", "footer"):
            if f"<!--#{marker}-->" not in text:
                problems.append((rel, f"no #{marker} region from _partials"))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report drift, write nothing")
    ap.add_argument("--audit", action="store_true", help="check site rules, write nothing")
    args = ap.parse_args()
    if args.audit:
        problems = audit()
        for rel, why in problems:
            print(f"{rel}: {why}")
        print(f"{len(problems)} problem(s)" if problems else "audit clean")
        return 1 if problems else 0
    changed, missing = [], []
    for page in sorted(pages()):
        text = open(page, encoding="utf-8").read()
        if not PAGE_MARKER.search(text):
            missing.append(os.path.relpath(page, ROOT))
            continue
        new = sync(text, page)
        if new != text:
            changed.append(os.path.relpath(page, ROOT))
            if not args.check:
                open(page, "w", encoding="utf-8").write(new)
    if missing:
        print("no markers (skipped):", ", ".join(missing))
    if args.check:
        print(("drift: " + ", ".join(changed)) if changed else "in sync")
        return 1 if changed else 0
    print(("updated: " + ", ".join(changed)) if changed else "already in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())