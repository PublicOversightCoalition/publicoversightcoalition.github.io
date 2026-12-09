"""Generate crawler-ready social metadata and original branded PNG cards at build time."""
from __future__ import annotations

import hashlib
import html
import re
import os
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, quote

from PIL import Image, ImageDraw, ImageFont

SITE = "Public Oversight Coalition"
DEFAULT = "Independent public-interest investigations, evidence, public records and constitutional field guides."
SIZE = (1200, 630)
MEMBER = re.compile(r"(^|/)member(?:[-./]|$)", re.I)


def clean(value):
    return " ".join(html.unescape(str(value or "")).replace("\u2014", ":").split())


class Content(HTMLParser):
    """Read only the rendered article, not navigation or script text."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.article = False
        self.capture = None
        self.parts = []
        self.title = ""
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.article = True
        if self.article and tag in ("h1", "p") and not self.capture:
            self.capture = tag
            self.parts = []

    def handle_data(self, data):
        if self.capture:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == self.capture:
            value = clean("".join(self.parts)).strip("¶ ")
            if tag == "h1" and not self.title:
                self.title = value
            elif tag == "p" and len(value) >= 60:
                self.paragraphs.append(value)
            self.capture = None
        if tag == "article":
            self.article = False


def shorten(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    candidates = [name, str(Path("/usr/share/fonts/truetype/dejavu") / name),
                  str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / ("arialbd.ttf" if bold else "arial.ttf")),
                  "/System/Library/Fonts/Supplemental/" + ("Arial Bold.ttf" if bold else "Arial.ttf")]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def wrap(draw, text, face, width):
    lines = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if draw.textlength(candidate, font=face) <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
            while draw.textlength(line, font=face) > width:
                end = 1
                while end < len(line) and draw.textlength(line[:end + 1], font=face) <= width:
                    end += 1
                lines.append(line[:end])
                line = line[end:]
    if line:
        lines.append(line)
    return lines


def text_block(draw, text, x, y, width, height, start, minimum, color, bold=False):
    for size in range(start, minimum - 1, -2):
        face = font(size, bold)
        lines = wrap(draw, text, face, width)
        step = int(size * 1.23)
        if len(lines) * step <= height:
            break
    maximum = max(1, height // step)
    if len(lines) > maximum:
        lines = lines[:maximum]
        while draw.textlength(lines[-1] + "…", font=face) > width:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    for line in lines:
        draw.text((x, y), line, font=face, fill=color, anchor="lt")
        y += step


def card(path, title, subtitle, category):
    image = Image.new("RGB", SIZE, "#11111b")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 13, 630), fill="#a7ed56")
    draw.rectangle((64, 98, 1136, 101), fill="#7254b4")
    draw.text((64, 42), SITE.upper(), font=font(25, True), fill="#a7ed56", anchor="lt")
    draw.text((64, 128), category.upper(), font=font(22, True), fill="#c5c3ce", anchor="lt")
    text_block(draw, title, 64, 185, 1072, 245, 78, 42, "#ffffff", True)
    text_block(draw, subtitle, 64, 440, 1072, 110, 36, 26, "#b4ec76")
    draw.rectangle((64, 568, 1136, 570), fill="#7254b4")
    draw.text((64, 586), "PUBLICOVERSIGHTCOALITION.GITHUB.IO", font=font(21), fill="#c5c3ce", anchor="lt")
    image.save(path, format="PNG", optimize=True)


def category_for(url):
    if "investigations/" in url:
        return "Investigations"
    if url.startswith("evidence/"):
        return "Evidence library"
    if url.startswith("initiatives/"):
        return "Initiatives"
    if url.startswith("open-government/"):
        return "Public records"
    if url.startswith("registry/"):
        return "Facility & policy registry"
    return "Public oversight & field guides"


def on_post_page(output, page, config):
    if MEMBER.search(page.url) or re.search(r'<meta\s+name=["\']robots["\']\s+content=["\'][^"\']*noindex', output, re.I):
        return output
    content = Content()
    content.feed(output)
    meta = page.meta
    title = clean(meta.get("social_title") or page.title or content.title or SITE)
    description = clean(meta.get("social_description") or meta.get("description") or
                        next(iter(content.paragraphs), DEFAULT))
    description = shorten(description, 190)
    image_title = clean(meta.get("social_image_title") or title)
    subtitle = clean(meta.get("social_image_subtitle") or description)
    category = clean(meta.get("social_category") or category_for(page.url))
    canonical = page.canonical_url or urljoin(config.site_url, quote(page.url, safe="/%"))
    # Content-addressed names make edited cards cache-bust automatically.
    key = hashlib.sha256(repr((canonical, image_title, subtitle, category, "v1")).encode()).hexdigest()[:24]
    relative = f"assets/social/{key}.png"
    path = Path(config.site_dir) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    card(path, image_title, subtitle, category)
    image_url = urljoin(config.site_url, relative)
    values = {
        "og:type": "article" if "investigations/" in page.url else "website",
        "og:site_name": SITE, "og:title": title, "og:description": description,
        "og:url": canonical, "og:image": image_url, "og:image:width": "1200",
        "og:image:height": "630", "og:image:type": "image/png",
        "og:image:alt": f"{SITE}: {image_title}. {subtitle}",
        "twitter:card": "summary_large_image", "twitter:title": title,
        "twitter:description": description, "twitter:image": image_url,
        "twitter:image:alt": f"{SITE}: {image_title}. {subtitle}",
    }
    tags = []
    for key, value in values.items():
        attr = "property" if key.startswith("og:") else "name"
        tags.append(f'<meta {attr}="{key}" content="{html.escape(value, quote=True)}">')
    if "</head>" not in output:
        raise ValueError(f"Missing head for {page.url}")
    return output.replace("</head>", "\n".join(tags) + "\n</head>", 1)
