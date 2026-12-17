#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
blog_feed.py — 用博客 RSS 更新 README 中的「最近文章」区块（<!--START_SECTION:blog-->）。

用法（在仓库根目录执行）：
    python3 .github/scripts/blog_feed.py

数据源：https://blog.liuhangyv.top/rss.xml（Halo RSS）
行为：取最新 5 篇文章，替换两枚标记之间的内容。
退出码：0 成功；1 失败（拉取/解析/README 缺失或标记缺失）。失败时不改动 README。
"""

import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

FEED_URL: str = "https://blog.liuhangyv.top/rss.xml"
SECTION: str = "blog"
MAX_ITEMS: int = 5
CN_TZ: timezone = timezone(timedelta(hours=8))

SCRIPT_DIR: str = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT: str = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
README_PATH: str = os.path.join(REPO_ROOT, "README.md")


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def fetch_feed() -> str:
    """拉取 RSS 文本。"""
    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "LHY0125-profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read().decode("utf-8")


def md_escape(text: str) -> str:
    """转义会破坏 Markdown 链接文本的字符。"""
    text = " ".join(text.split())
    for ch in "\\[]<>":
        text = text.replace(ch, "\\" + ch)
    return text


def fmt_date(pub_date: str) -> str:
    """RSS pubDate（RFC 822）→ 北京时间 YYYY-MM-DD；解析失败返回空串。"""
    if not pub_date:
        return ""
    try:
        dt = parsedate_to_datetime(pub_date)
        if dt.tzinfo is None:
            return dt.strftime("%Y-%m-%d")
        return dt.astimezone(CN_TZ).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return ""


def parse_items(xml_text: str) -> list[tuple[str, str, str]]:
    """解析 RSS，返回前 MAX_ITEMS 条 (title, link, pubDate)。"""
    root = ET.fromstring(xml_text)
    items: list[tuple[str, str, str]] = []
    for node in root.findall("./channel/item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        pub = (node.findtext("pubDate") or "").strip()
        if title and link:
            items.append((title, link, pub))
        if len(items) >= MAX_ITEMS:
            break
    return items


def build_block(items: list[tuple[str, str, str]]) -> str:
    lines: list[str] = []
    for title, link, pub in items:
        date = fmt_date(pub)
        suffix = f" — {date}" if date else ""
        lines.append(f"- [{md_escape(title)}]({link}){suffix}")
    return "\n".join(lines)


def replace_section(readme: str, block: str) -> str:
    """把 <!--START_SECTION:blog--> 与 <!--END_SECTION:blog--> 之间替换为 block。"""
    start = f"<!--START_SECTION:{SECTION}-->"
    end = f"<!--END_SECTION:{SECTION}-->"
    if start not in readme or end not in readme:
        raise ValueError(f"README 缺少 {start} / {end} 标记")
    replacement = f"{start}\n\n{block}\n\n{end}"
    pattern = re.compile(re.escape(start) + r"[\s\S]*?" + re.escape(end))
    new_readme, n = pattern.subn(lambda _: replacement, readme, count=1)
    if n != 1:
        raise ValueError("README 中的 blog 标记未能替换")
    return new_readme


def main() -> int:
    try:
        items = parse_items(fetch_feed())
    except Exception as e:
        log(f"[blog_feed] 获取/解析 RSS 失败: {e}")
        return 1
    if not items:
        log("[blog_feed] RSS 中没有文章")
        return 1

    if not os.path.exists(README_PATH):
        log(f"[blog_feed] 找不到 README: {README_PATH}")
        return 1
    with open(README_PATH, encoding="utf-8") as f:
        readme = f.read()

    try:
        new_readme = replace_section(readme, build_block(items))
    except ValueError as e:
        log(f"[blog_feed] {e}")
        return 1

    if new_readme == readme:
        log("[blog_feed] README 无变化，跳过写入")
        return 0

    with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_readme)
    log(f"[blog_feed] README 已更新最近文章（{len(items)} 篇）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
