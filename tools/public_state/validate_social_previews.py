"""Validate generated social previews, including member-page isolation."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import sys

from PIL import Image

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "site-preview").resolve()
HOST = "publicoversightcoalition.github.io"


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}
        self.in_head = False
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.in_head = True
        if not self.in_head:
            return
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href")
        if tag == "meta":
            key = attrs.get("property") or attrs.get("name", "")
            self.tags.setdefault(key.lower(), []).append(attrs.get("content", ""))

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


def require(condition, message):
    if not condition:
        raise SystemExit(message)


count = 0
for path in sorted(ROOT.rglob("*.html")):
    relative = path.relative_to(ROOT).as_posix()
    if relative.startswith("1A-Field-Guide-Site/"):
        continue
    page = Head()
    page.feed(path.read_text(encoding="utf-8"))
    tags = page.tags
    if relative.startswith("member") or "noindex" in ",".join(tags.get("robots", [])).lower():
        require(not any(k.startswith(("og:", "twitter:")) for k in tags), f"Excluded page has share metadata: {relative}")
        continue
    if relative == "404.html":
        continue
    for key in ("og:title", "og:description", "og:url", "og:image", "og:image:alt",
                "og:image:width", "og:image:height", "twitter:card", "twitter:title",
                "twitter:description", "twitter:image", "twitter:image:alt"):
        require(len(tags.get(key, [])) == 1 and tags[key][0].strip(), f"{relative}: missing or duplicate {key}")
    require(tags["twitter:card"] == ["summary_large_image"], relative)
    require(tags["twitter:image"] == tags["og:image"], relative)
    url = urlsplit(tags["og:image"][0])
    require(url.scheme == "https" and url.netloc == HOST and url.path.startswith("/assets/social/"), relative)
    target = ROOT / unquote(url.path.lstrip("/"))
    require(target.is_file(), f"{relative}: missing image {target}")
    with Image.open(target) as image:
        require(image.format == "PNG" and image.size == (1200, 630), relative)
        image.verify()
    require(tags["og:image:width"] == ["1200"] and tags["og:image:height"] == ["630"], relative)
    require(tags["og:url"] == [page.canonical], f"{relative}: canonical mismatch")
    if relative == "oklahoma/investigations/edmond-police/index.html":
        require(tags["og:title"] == ["Delivery Driver Jailed in Apparent Violation of Oklahoma Law"], "Edmond override missing")
        require("reports" in tags["og:description"][0], "Edmond attribution missing")
    count += 1
require(count > 0, "No public pages validated")
print(f"Validated {count} public share previews and excluded member/noindex pages.")
