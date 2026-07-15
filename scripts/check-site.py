#!/usr/bin/env python3
"""Dependency-free release checks for the built LayerPocket site."""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


BUILD_TOKEN = re.compile(r"__[A-Z0-9_]+__")


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.duplicate_ids: set[str] = set()
        self.references: list[tuple[str, str]] = []
        self.lang = ""
        self.title_depth = 0
        self.title = ""
        self.main_count = 0
        self.h1_count = 0
        self.images_without_alt = 0
        self.description = ""
        self.canonicals: list[str] = []
        self.alternates: dict[str, str] = {}
        self.og: dict[str, str] = {}

    def handle_starttag(
        self, tag: str, attrs_list: list[tuple[str, str | None]]
    ) -> None:
        attrs = dict(attrs_list)
        identifier = attrs.get("id")
        if identifier:
            if identifier in self.ids:
                self.duplicate_ids.add(identifier)
            self.ids.add(identifier)

        if tag == "html":
            self.lang = attrs.get("lang") or ""
        elif tag == "title":
            self.title_depth += 1
        elif tag == "main":
            self.main_count += 1
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img" and "alt" not in attrs:
            self.images_without_alt += 1
        elif tag == "meta":
            if attrs.get("name") == "description":
                self.description = attrs.get("content") or ""
            prop = attrs.get("property") or ""
            if prop.startswith("og:"):
                self.og[prop] = attrs.get("content") or ""
        elif tag == "link":
            rel = (attrs.get("rel") or "").split()
            href = attrs.get("href") or ""
            if "canonical" in rel:
                self.canonicals.append(href)
            if "alternate" in rel and attrs.get("hreflang"):
                self.alternates[attrs["hreflang"] or ""] = href

        for attribute in ("href", "src"):
            value = attrs.get(attribute)
            if value:
                self.references.append((attribute, value))

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self.title_depth:
            self.title_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.title_depth:
            self.title += data


def target_file(root: Path, source: Path, raw_path: str) -> Path:
    decoded = unquote(raw_path)
    if decoded.startswith("/"):
        target = root / decoded.lstrip("/")
        if not target.exists():
            # GitHub project-site links include the repository path.
            parts = decoded.lstrip("/").split("/", 1)
            target = root / (parts[1] if len(parts) == 2 else "")
    else:
        target = source.parent / decoded
    if decoded.endswith("/") or target.is_dir():
        target /= "index.html"
    return target.resolve()


def is_https(url: str) -> bool:
    parsed = urlsplit(url)
    return parsed.scheme == "https" and bool(parsed.netloc)


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "_site").resolve()
    if not root.is_dir():
        print(f"site check failed: missing build directory {root}", file=sys.stderr)
        return 1

    errors: list[str] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in {".html", ".xml", ".txt"}:
            match = BUILD_TOKEN.search(path.read_text(encoding="utf-8"))
            if match:
                errors.append(f"{path.relative_to(root)}: unresolved token {match.group(0)}")

    pages: dict[Path, PageParser] = {}
    for path in sorted(root.rglob("*.html")):
        parser = PageParser()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
        pages[path.resolve()] = parser
        label = path.relative_to(root)

        if not parser.lang:
            errors.append(f"{label}: missing html lang")
        if not parser.title.strip():
            errors.append(f"{label}: missing title")
        if parser.main_count != 1:
            errors.append(f"{label}: expected exactly one main element")
        if parser.h1_count != 1:
            errors.append(f"{label}: expected exactly one h1 element")
        if parser.images_without_alt:
            errors.append(f"{label}: image missing alt attribute")
        if parser.duplicate_ids:
            errors.append(f"{label}: duplicate ids: {', '.join(sorted(parser.duplicate_ids))}")

        if label.name != "404.html":
            if not parser.description.strip():
                errors.append(f"{label}: missing meta description")
            if len(parser.canonicals) != 1 or not is_https(parser.canonicals[0]):
                errors.append(f"{label}: expected one HTTPS canonical URL")
            expected_hreflang = {"en", "zh-CN", "x-default"}
            if set(parser.alternates) != expected_hreflang:
                errors.append(f"{label}: hreflang set must be en, zh-CN, and x-default")
            elif not all(is_https(url) for url in parser.alternates.values()):
                errors.append(f"{label}: alternate URLs must use HTTPS")
            for property_name in ("og:title", "og:description", "og:url"):
                if not parser.og.get(property_name, "").strip():
                    errors.append(f"{label}: missing {property_name}")
            if parser.og.get("og:url") not in parser.canonicals:
                errors.append(f"{label}: og:url must match canonical URL")

    for source, parser in pages.items():
        source_label = source.relative_to(root)
        for attribute, reference in parser.references:
            parsed = urlsplit(reference)
            if parsed.scheme in {"https", "mailto", "tel", "data"}:
                continue
            if parsed.scheme or parsed.netloc:
                errors.append(f"{source_label}: unsupported URL {reference}")
                continue

            destination = source
            if parsed.path:
                destination = target_file(root, source, parsed.path)
                if not destination.is_file():
                    errors.append(f"{source_label}: broken {attribute} target {reference}")
                    continue

            if parsed.fragment and destination.suffix == ".html":
                target_parser = pages.get(destination.resolve())
                if target_parser is None:
                    errors.append(f"{source_label}: cannot inspect fragment target {reference}")
                elif unquote(parsed.fragment) not in target_parser.ids:
                    errors.append(f"{source_label}: missing fragment target {reference}")

    sitemap = root / "sitemap.xml"
    if sitemap.is_file():
        try:
            xml = ElementTree.parse(sitemap)
            namespace = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            locations = [node.text or "" for node in xml.findall("s:url/s:loc", namespace)]
            if len(locations) != 4 or len(set(locations)) != 4:
                errors.append("sitemap.xml: expected 4 unique localized page URLs")
            if not all(is_https(location) for location in locations):
                errors.append("sitemap.xml: every location must use HTTPS")
        except ElementTree.ParseError as exc:
            errors.append(f"sitemap.xml: invalid XML ({exc})")
    else:
        errors.append("sitemap.xml: missing")

    robots = root / "robots.txt"
    if not robots.is_file() or "Sitemap: https://" not in robots.read_text(encoding="utf-8"):
        errors.append("robots.txt: missing HTTPS sitemap declaration")

    if errors:
        for error in errors:
            print(f"site check failed: {error}", file=sys.stderr)
        return 1

    print(f"Checked {len(pages)} HTML pages: release structure, metadata, and links are valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
