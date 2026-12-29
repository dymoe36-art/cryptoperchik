#!/usr/bin/env python3
"""Scraper for public Telegram channel preview t.me/s/<channel>."""

from __future__ import annotations

import argparse
import html
from html.parser import HTMLParser
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CHANNEL = "cryptoperchiki"
BASE_URL = f"https://t.me/s/{CHANNEL}"
OUT_PATH = Path(__file__).parent / "data" / "posts.json"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# Channel promo footer links to drop from extracted resources and body text.
IGNORED_LINK_SUBSTRINGS = (
    "t.me/shahtenkabot",
    "t.me/vaibcoderbot",
    "t.me/+n2vti_49phw4mti6",
    "t.me/boost/",
    "t.me/cryptoperchiki",
)

FOOTER_MARKERS = (
    "шахтенка",
    "топовые модельки за оч дешево",
    "чат канала",
    "телефон доверия",
    "подписки на ии",
    "абуз прокси",
)

AD_PATTERNS = re.compile(
    r"(funpay\.com/go/|розыгрыш заш[её]л|лутере[яию]|промокод\s+[a-z0-9_-]{3,}|реклам[аы]|erid:|#реклама)",
    re.I,
)

FREEBIE_KEYWORDS = (
    ("халяв", 4),
    ("бесплатн", 4),
    ("free", 3),
    ("сброс", 3),
    ("reset", 3),
    ("квот", 3),
    ("лимит", 3),
    ("кредит", 3),
    ("триал", 3),
    ("trial", 3),
    ("аккаунт", 2),
    ("подписк", 2),
    ("api", 2),
    ("апи", 2),
    ("ключ", 2),
    ("прокси", 2),
    ("шлюз", 2),
    ("ферм", 2),
    ("github.com", 3),
    ("open-source", 3),
    ("опенсорс", 3),
    ("деплой", 2),
    ("агент", 2),
    ("codex", 2),
    ("claude", 2),
    ("gemini", 2),
    ("ai studio", 3),
    ("opencode", 2),
    ("deepseek", 2),
    ("glm", 2),
    ("kimi", 2),
    ("modelscope", 3),
    ("kiro", 2),
    ("cursor", 2),
    ("lyria", 2),
    ("suno", 2),
    ("gpt", 1),
    ("вайбкод", 2),
    ("реверс", 2),
    ("конфиг", 2),
    ("кфг", 2),
    ("промт", 1),
    ("промпт", 1),
)

TAG_RULES = (
    ("API и ключи", re.compile(r"(\bapi\b|апи|ключ|access.?token|acces.?token|modelscope|openrouter|шлюз|прокси|endpoint|эндпоинт|openai)", re.I)),
    ("Лимиты и сбросы", re.compile(r"(лимит|квот|сброс|reset|кредит|триал|trial|безлимит|суточн)", re.I)),
    ("Open Source", re.compile(r"(github\.com|open-source|опенсорс|опен.?сорс|репозитори|cli2api|sub2api)", re.I)),
    ("Агенты и код", re.compile(r"(агент|codex|claude code|opencode|antigravity|cursor|kiro|ide\b|вайбкод|деплой|кфг|конфиг)", re.I)),
    ("Медиа и генерация", re.compile(r"(музык|трек|видео|картинк|изображен|lyria|suno|veo|sora|audio|аудио|голос|фото)", re.I)),
    ("Гайды", re.compile(r"(гайд|инструкц|регаемся|настройк|шаг|туториал|как\s+получить|разбор|видеоряд)", re.I)),
)


def fetch_html(before: int | None = None) -> str:
    url = f"{BASE_URL}?before={before}" if before else BASE_URL
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_views(raw: str | None) -> int:
    if not raw:
        return 0
    s = raw.strip().upper()
    m = re.match(r"^([\d.,]+)\s*([KM]?)$", s)
    if not m:
        return 0
    num = float(m.group(1).replace(",", "."))
    mult = {"": 1, "K": 1_000, "M": 1_000_000}[m.group(2)]
    return int(round(num * mult))


SAFE_TAGS = {"b", "strong", "i", "em", "u", "s", "code", "pre", "blockquote", "br", "a"}


class _TGHTMLSanitizer(HTMLParser):
    """Keep only safe formatting tags, blockquotes, pre/code, and http(s) links."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self._link_stack: list[bool] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "br":
            self.out.append("<br>")
            return
        if t not in SAFE_TAGS:
            return
        if t == "a":
            href = dict(attrs).get("href") or ""
            href = href.strip()
            low = href.lower()
            is_valid = low.startswith(("http://", "https://")) and not any(
                bad in low for bad in IGNORED_LINK_SUBSTRINGS
            )
            self._link_stack.append(is_valid)
            if is_valid:
                esc_href = html.escape(href, quote=True)
                self.out.append(
                    f'<a href="{esc_href}" target="_blank" rel="noopener noreferrer" title="{esc_href}">'
                )
            return
        self.out.append(f"<{t}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "br" or t not in SAFE_TAGS:
            return
        if t == "a":
            if self._link_stack and self._link_stack.pop():
                self.out.append("</a>")
            return
        self.out.append(f"</{t}>")

    def handle_data(self, data: str) -> None:
        self.out.append(html.escape(data))

    def get_html(self) -> str:
        raw = "".join(self.out)
        # Drop repetitive footer lines at the end of sanitized HTML.
        parts = re.split(r"(<br>)", raw)
        while parts:
            tail = "".join(parts[-1:]).strip()
            plain = html.unescape(re.sub(r"<[^>]+>", "", tail)).strip()
            low = plain.lower()
            if (
                not plain
                or plain == "|"
                or any(marker in low for marker in FOOTER_MARKERS)
                or ("|" in plain and len(plain) < 120 and "модельк" in low)
            ):
                parts.pop()
                if parts and parts[-1] == "<br>":
                    parts.pop()
                continue
            break
        cleaned = "".join(parts)
        cleaned = re.sub(r"(<br>\s*){3,}", "<br><br>", cleaned).strip()
        # Convert <br> inside <pre> into real newlines so code formatting stays intact.
        cleaned = re.sub(
            r"<pre>(.*?)</pre>",
            lambda m: "<pre>" + m.group(1).replace("<br>", "\n") + "</pre>",
            cleaned,
            flags=re.S | re.I,
        )
        return cleaned


def sanitize_tg_html(raw_html: str) -> str:
    # Remove trailing promo footer block starting at known bot/chat links.
    cut = re.sub(
        r'(?:<br\s*/?>|\s)*(?:<[^>]+>)*\s*<a[^>]+href="https://t\.me/(?:ShahtenkaBot|Vaibcoderbot|\+N2vti_49phw4MTI6)[^"]*"[\s\S]*$',
        "",
        raw_html,
        flags=re.I,
    )
    parser = _TGHTMLSanitizer()
    parser.feed(cut)
    parser.close()
    return parser.get_html()


def clean_text_and_extract(raw_html: str) -> tuple[str, str, list[dict[str, str]], list[str]]:
    """Return (clean_text, safe_html, useful_links, code_blocks)."""
    code_blocks: list[str] = []

    def stash_code(match: re.Match[str]) -> str:
        inner = re.sub(r"<br\s*/?>", "\n", match.group(1), flags=re.I)
        snippet = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
        if len(snippet) >= 12:
            idx = len(code_blocks)
            code_blocks.append(snippet)
            return f"\n[[CODE_{idx}]]\n"
        return snippet

    text_html = re.sub(r"<pre[^>]*>(.*?)</pre>", stash_code, raw_html, flags=re.S | re.I)

    # Extract useful external links before stripping tags.
    links: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for m in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', text_html, flags=re.S | re.I):
        href = html.unescape(m.group(1)).strip()
        low = href.lower()
        if any(bad in low for bad in IGNORED_LINK_SUBSTRINGS):
            continue
        label = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        label = re.sub(r"\s+", " ", label)
        if not label or label.lower() in ("тык", "ссылка", "тут", "здесь", "link", "сайте", "сайт", "настройках", "доксах", "доках", "видео", "пост"):
            host = urllib.parse.urlparse(href).netloc.removeprefix("www.")
            label = host or href
        norm = href.rstrip("/")
        if norm in seen_urls:
            continue
        seen_urls.add(norm)
        links.append({"url": href, "label": label[:48]})

    # Strip tg-emoji duplicate wrappers while preserving fallback text.
    text_html = re.sub(r"<br\s*/?>", "\n", text_html, flags=re.I)
    text_html = re.sub(r"<[^>]+>", "", text_html)
    text = html.unescape(text_html)

    # Drop repetitive footer lines from the bottom.
    lines = [line.rstrip() for line in text.splitlines()]
    while lines:
        last = lines[-1].strip()
        low = last.lower()
        if not last or any(marker in low for marker in FOOTER_MARKERS) or ("|" in last and len(last) < 120 and "модельк" in low):
            lines.pop()
            continue
        break

    # Remove inline trailing promo segment if stuck on the last line.
    if lines:
        lines[-1] = re.sub(
            r"\s*[^\n]*?(?:топовые модельки за оч дешево|чат канала|шахтенка)[^\n]*$",
            "",
            lines[-1],
            flags=re.I,
        ).rstrip()

    # Collapse 3+ blank lines.
    cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    safe_html = sanitize_tg_html(raw_html)
    return cleaned, safe_html, links, code_blocks


def make_title(text: str) -> str:
    for raw in text.splitlines():
        line = re.sub(r"\[\[CODE_\d+\]\]", "", raw).strip()
        if not line:
            continue
        # Remove leading emoji / punctuation noise while keeping letters, digits, @, #
        line = re.sub(r"^[^\wА-Яа-яЁё@#\"'«]+", "", line).strip()
        if len(line) >= 6:
            return line[:110] + ("…" if len(line) > 110 else "")
    return "Пост без заголовка"


def classify_post(text: str, links: list[dict[str, str]], code_blocks: list[str]) -> tuple[bool, bool, int, list[str]]:
    low = text.lower()
    link_blob = " ".join(l["url"].lower() for l in links)
    haystack = f"{low}\n{link_blob}"

    is_ad = bool(AD_PATTERNS.search(haystack))

    score = 0
    for kw, weight in FREEBIE_KEYWORDS:
        if kw in haystack:
            score += weight
    if code_blocks:
        score += 3
    if any(not l["url"].startswith("https://t.me/") for l in links):
        score += 1

    # Short link-only bump posts without substance are not freebie cards.
    if len(text) < 80 and score < 4:
        is_freebie = False
    else:
        is_freebie = (not is_ad) and score >= 4

    tags: list[str] = []
    for label, pattern in TAG_RULES:
        if pattern.search(haystack):
            tags.append(label)
    if not tags:
        tags.append("Новости ИИ" if not is_ad else "Партнёрка")

    return is_freebie, is_ad, score, tags[:3]


def parse_page(page_html: str) -> tuple[list[dict], int | None]:
    posts: list[dict] = []
    blocks = page_html.split("tgme_widget_message_wrap")
    min_id: int | None = None

    for block in blocks[1:]:
        id_match = re.search(rf'data-post="{re.escape(CHANNEL)}/(\d+)"', block)
        if not id_match:
            continue
        post_id = int(id_match.group(1))
        if min_id is None or post_id < min_id:
            min_id = post_id

        dt_match = re.search(r'datetime="([^"]+)"', block)
        date_iso = dt_match.group(1) if dt_match else ""

        views_match = re.search(r'tgme_widget_message_views">([^<]+)', block)
        views_raw = views_match.group(1).strip() if views_match else ""
        views = parse_views(views_raw)

        txt_match = re.search(r'js-message_text[^>]*>(.*?)</div>', block, flags=re.S)
        raw_text_html = txt_match.group(1) if txt_match else ""
        if not raw_text_html:
            continue

        text, safe_html, links, code_blocks = clean_text_and_extract(raw_text_html)
        if not text:
            continue

        photo_match = re.search(r"tgme_widget_message_photo_wrap[^>]*background-image:url\('([^']+)'\)", block)
        image = html.unescape(photo_match.group(1)) if photo_match else ""

        is_freebie, is_ad, score, tags = classify_post(text, links, code_blocks)
        title = make_title(text)

        posts.append(
            {
                "id": post_id,
                "url": f"https://t.me/{CHANNEL}/{post_id}",
                "date": date_iso,
                "views": views,
                "views_raw": views_raw,
                "title": title,
                "text": text,
                "html": safe_html,
                "links": links,
                "code_blocks": code_blocks,
                "image": image,
                "is_freebie": is_freebie,
                "is_ad": is_ad,
                "score": score,
                "tags": tags,
            }
        )

    return posts, min_id


def run_self_test() -> None:
    sample_html = """
    <div class="tgme_widget_message_wrap">
      <div data-post="cryptoperchiki/999">
        <div class="tgme_widget_message_text js-message_text">
          🔥 <b>Бесплатный API и сброс лимитов Codex</b><br/>
          Регаемся на <a href="https://modelscope.ai/">ModelScope</a> и берем ключ.<br/>
          <pre>{"model": "deepseek-v4"}</pre>
          <a href="https://github.com/example/cli2api">cli2api</a><br/>
          <a href="https://t.me/Vaibcoderbot"><b>топовые модельки за оч дешево</b></a> | <a href="https://t.me/+N2vti_49phw4MTI6"><b>чат канала</b></a>
        </div>
        <span class="tgme_widget_message_views">1.25K</span>
        <time datetime="2026-12-29T10:00:00+00:00"></time>
      </div>
    </div>
    """
    posts, min_id = parse_page(sample_html)
    assert min_id == 999
    assert len(posts) == 1
    p = posts[0]
    assert p["views"] == 1250
    assert p["is_freebie"] is True and p["is_ad"] is False
    assert "API и ключи" in p["tags"]
    assert "Open Source" in p["tags"]
    assert len(p["code_blocks"]) == 1
    assert all("vaibcoderbot" not in l["url"].lower() for l in p["links"])
    assert "топовые модельки" not in p["text"].lower()
    assert 'href="https://modelscope.ai/"' in p["html"]
    assert "vaibcoderbot" not in p["html"].lower()
    print("self-test OK")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=4, help="Number of history pages to fetch (~20 posts each)")
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    existing: dict[int, dict] = {}
    if args.out.exists():
        try:
            old = json.loads(args.out.read_text(encoding="utf-8"))
            for item in old.get("posts", []):
                existing[int(item["id"])] = item
        except (json.JSONDecodeError, KeyError, ValueError):
            pass

    before: int | None = None
    fetched = 0
    for _ in range(max(1, args.pages)):
        page_html = fetch_html(before)
        posts, min_id = parse_page(page_html)
        if not posts:
            break
        for p in posts:
            existing[p["id"]] = p
            fetched += 1
        if min_id is None or min_id <= 1:
            break
        before = min_id

    merged = sorted(existing.values(), key=lambda x: x["id"], reverse=True)
    payload = {
        "channel": CHANNEL,
        "source_url": f"https://t.me/{CHANNEL}",
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total": len(merged),
        "freebie_count": sum(1 for p in merged if p.get("is_freebie")),
        "posts": merged,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Fetched {fetched} post snapshots; saved {len(merged)} unique posts ({payload['freebie_count']} freebies) to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
