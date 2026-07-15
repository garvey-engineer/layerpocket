#!/usr/bin/env python3
"""Build the LayerPocket public site with release-time configuration."""

from __future__ import annotations

import html
import os
import re
import shutil
import sys
from pathlib import Path
from typing import NoReturn
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "site"
OUTPUT = ROOT / "_site"
TOKEN_PATTERN = re.compile(r"__[A-Z0-9_]+__")
EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$"
)


def fail(message: str) -> NoReturn:
    print(f"LayerPocket Pages build failed: {message}", file=sys.stderr)
    raise SystemExit(1)


def require_setting(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        fail(f"{name} is required")
    return value


def validate_email(value: str) -> str:
    if not EMAIL_PATTERN.fullmatch(value):
        fail("SUPPORT_EMAIL must be a valid public email address")
    domain = value.rsplit("@", 1)[1].lower()
    if (
        domain in {
            "example.com",
            "example.net",
            "example.org",
            "localhost",
            "your-domain.com",
        }
        or domain.endswith((".example", ".invalid", ".test"))
    ):
        fail("SUPPORT_EMAIL must not use a placeholder domain")
    return value


def validate_site_url(value: str) -> str:
    value = value.rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname:
        fail("SITE_URL must be a public HTTPS URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        fail("SITE_URL must not contain credentials, a query, or a fragment")
    host = parsed.hostname.lower().rstrip(".")
    if (
        "." not in host
        or host in {
            "localhost",
            "example.com",
            "example.net",
            "example.org",
            "account.github.io",
            "username.github.io",
        }
        or host.endswith((".example", ".invalid", ".local", ".test"))
    ):
        fail("SITE_URL must use the final public host, not a placeholder")
    if parsed.path and not re.fullmatch(r"/[A-Za-z0-9._~/-]+", parsed.path):
        fail("SITE_URL contains unsupported path characters")
    return value


def validate_legal_name(value: str) -> str:
    if len(value) < 2 or len(value) > 120:
        fail("LEGAL_NAME must be the independent developer's 2–120 character legal name")
    normalized = re.sub(r"\s+", " ", value).casefold()
    placeholders = (
        "your name",
        "legal name",
        "developer name",
        "layerpocket developer",
        "company name",
        "seller name",
        "your actual",
        "example",
        "待填写",
        "你的名字",
        "公司名称",
    )
    if any(marker in normalized for marker in placeholders) or "<" in value or ">" in value:
        fail("LEGAL_NAME must be the independent developer's real public legal name")
    return value


def main() -> int:
    if not SOURCE.is_dir():
        fail("site source directory is missing")

    support_email = validate_email(require_setting("SUPPORT_EMAIL"))
    site_url = validate_site_url(require_setting("SITE_URL"))
    legal_name = validate_legal_name(require_setting("LEGAL_NAME"))

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    shutil.copytree(SOURCE, OUTPUT)

    replacements = {
        "__SUPPORT_EMAIL__": support_email,
        "__SITE_URL__": site_url,
        "__LEGAL_NAME__": html.escape(legal_name, quote=True),
    }
    text_suffixes = {".html", ".xml", ".txt"}
    for path in OUTPUT.rglob("*"):
        if not path.is_file() or path.suffix not in text_suffixes:
            continue
        content = path.read_text(encoding="utf-8")
        for token, replacement in replacements.items():
            content = content.replace(token, replacement)
        path.write_text(content, encoding="utf-8")

    unresolved: list[str] = []
    for path in OUTPUT.rglob("*"):
        if path.is_file() and path.suffix in text_suffixes:
            match = TOKEN_PATTERN.search(path.read_text(encoding="utf-8"))
            if match:
                unresolved.append(f"{path.relative_to(OUTPUT)} ({match.group(0)})")
    if unresolved:
        fail("unresolved build tokens remain: " + ", ".join(unresolved))

    required = (
        "index.html",
        "support/index.html",
        "privacy/index.html",
        "zh-cn/support/index.html",
        "zh-cn/privacy/index.html",
        "404.html",
        "sitemap.xml",
        "robots.txt",
        "assets/styles.css",
        "assets/layerpocket-logo.svg",
    )
    missing = [item for item in required if not (OUTPUT / item).is_file()]
    if missing:
        fail("missing required output: " + ", ".join(missing))

    insecure = []
    for path in OUTPUT.rglob("*"):
        if path.is_file() and path.suffix in text_suffixes:
            if re.search(r'(?:href|src|<loc>)\s*=?\s*["\']?http://', path.read_text(encoding="utf-8")):
                insecure.append(str(path.relative_to(OUTPUT)))
    if insecure:
        fail("insecure HTTP URL found in: " + ", ".join(insecure))

    print(f"Built LayerPocket Pages at {OUTPUT}")
    print(f"Public base URL: {site_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
