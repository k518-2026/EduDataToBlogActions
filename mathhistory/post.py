"""数学史の書き溜め記事を、1日1本 WordPress へメールで投稿する。

言語モデルは呼ばない。標準ライブラリだけで動く。
  python mathhistory/post.py --check     記事と台帳の検査だけ
  python mathhistory/post.py --dry-run   選ばれる記事を表示するだけ
  python mathhistory/post.py             送信して台帳 posted.json に記録する
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import smtplib
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARTICLES = HERE / "articles"
IMAGES = HERE / "images"
FIGURES = HERE / "figures"
# 画像はメールに添付せず、この公開リポジトリを配信する statically の URL で読み込む。
# （jsDelivr や GitHub の raw の URL は、WordPress の画像中継が取得に失敗しやすい。）
# 添付すると WordPress.com が 840x840 に切り抜いて、図が欠けるため。
RAW = "https://cdn.statically.io/gh/k518-2026/EduDataToBlogActions/main/mathhistory/"
FIGURE = re.compile(r"^\[図: ([a-z0-9-]+) \| (.+)\]$")
SECTIONS = ("## 概要", "## 数学の内容", "## 歴史に与えた影響", "## 次にどんな数学の基礎になったか")
LEDGER = HERE / "posted.json"
LINKS = HERE / "links.json"
# 肖像・写真。ウィキメディア・コモンズでパブリックドメインか CC0 と確認したものだけを載せる。
PORTRAITS = HERE / "portraits.json"
FREE = ("パブリックドメイン", "CC0")
CAPTION = "イメージ画像（AIで作成。実際の史料や人物ではありません）"
JST = timezone(timedelta(hours=9))
ERAS = ("古代", "中世", "近世", "近代・現代")
REGIONS = ("世界", "日本")
KEYS = ("id", "era", "region", "topic", "title")
LOW_STOCK = 7


def load_articles(folder: Path = ARTICLES) -> list[dict]:
    articles = []
    for path in sorted(folder.glob("*.md")):
        _, head, body = path.read_text(encoding="utf-8").split("---\n", 2)
        article = dict(line.split(": ", 1) for line in head.strip().splitlines())
        article["body"] = body.strip()
        article["file"] = path.name
        articles.append(article)
    return articles


def check(articles: list[dict]) -> list[str]:
    """投稿してはいけない状態を列挙する。空なら合格。"""
    problems = []
    seen: dict[str, dict[str, str]] = {"id": {}, "topic": {}, "title": {}}
    for a in articles:
        name = a["file"]
        missing = [k for k in KEYS if not a.get(k)]
        if missing:
            problems.append(f"{name}: 項目がない {missing}")
            continue
        if a["era"] not in ERAS:
            problems.append(f"{name}: 時代が不正 {a['era']}")
        if a["region"] not in REGIONS:
            problems.append(f"{name}: 地域が不正 {a['region']}")
        for key, values in seen.items():
            if a[key] in values:
                problems.append(f"{name}: {key} が {values[a[key]]} と重複")
            values[a[key]] = name
        if "http" in a["body"] or "www." in a["body"]:
            problems.append(f"{name}: 本文にリンクがある")
        if "参考：" not in a["body"]:
            problems.append(f"{name}: 参考がない")
        if len(a["body"]) < 600:
            problems.append(f"{name}: 本文が短すぎる")
        lines = a["body"].splitlines()
        missing = [s for s in SECTIONS if s not in lines]
        if missing:
            problems.append(f"{name}: 見出しがない {missing}")
        for block in blocks(a["body"]):
            if block.startswith("[図"):
                m = FIGURE.match(block)
                if not m or not (FIGURES / f"{m[1]}.png").exists():
                    problems.append(f"{name}: 図がない {block}")
    links = load_links()
    for a in articles:
        if not links.get(a.get("id"), {}).get("url", "").startswith(("http://", "https://")):
            problems.append(f"{a['file']}: 参考リンクがない")
    ids = {a.get("id") for a in articles}
    for ident, p in load_portraits().items():
        if ident not in ids:
            problems.append(f"portraits.json: 記事がない {ident}")
        if p.get("license") not in FREE or not p.get("caption"):
            problems.append(f"portraits.json: 利用条件か説明がない {ident}")
        if not re.match(r"https://(upload|thumb)\.wikimedia\.org/", p.get("url", "")) or not p.get(
            "page", ""
        ).startswith("https://commons.wikimedia.org/wiki/File:"):
            problems.append(f"portraits.json: URL がコモンズでない {ident}")
    return problems


def load_ledger() -> list[dict]:
    if not LEDGER.exists():
        return []
    return json.loads(LEDGER.read_text(encoding="utf-8"))


def remaining(articles: list[dict], ledger: list[dict]) -> list[dict]:
    """id・題材・題名のどれかが投稿済みなら除く。"""
    used = {(k, e[k]) for e in ledger for k in ("id", "topic", "title")}
    return [a for a in articles if not any((k, a[k]) in used for k in ("id", "topic", "title"))]


def pick(candidates: list[dict], rng: random.Random) -> dict:
    """先に時代を等しい確率で選び、その中から1本選ぶ。"""
    era = rng.choice(sorted({a["era"] for a in candidates}))
    return rng.choice([a for a in candidates if a["era"] == era])


def load_links() -> dict:
    return json.loads(LINKS.read_text(encoding="utf-8"))


def load_portraits() -> dict:
    return json.loads(PORTRAITS.read_text(encoding="utf-8"))


def image_path(article: dict) -> Path | None:
    path = IMAGES / f"{article['id']}.png"
    return path if path.exists() else None


def blocks(body: str) -> list[str]:
    """空行で区切る。見出し行は前後に空行がなくても1つの塊にする。"""
    body = re.sub(r"(?m)^(##+ .*)$", r"\n\1\n", body)
    return [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]


def used_images(article: dict) -> list[Path]:
    """本文に載せる画像の一覧。"""
    found = [image_path(article)] if image_path(article) else []
    for block in blocks(article["body"]):
        m = FIGURE.match(block)
        if m:
            found.append(FIGURES / f"{m[1]}.png")
    return found


def img(path: Path, alt: str) -> str:
    src = RAW + path.relative_to(HERE).as_posix()
    return f'<p><img src="{src}" alt="{html.escape(alt)}" style="max-width:100%;height:auto"></p>'


def proxied(url: str) -> str:
    """WordPress.com が画像を読み込むときの URL（画像中継 i0.wp.com 経由）。"""
    return "https://i0.wp.com/" + url.split("://", 1)[1].replace("@", "%40") + "?w=840&ssl=1"


def warm(urls: list[str], rounds: int = 6, wait: float = 20) -> list[str]:
    """画像中継は初回の取得に失敗することがあるので、成功するまで取り直す。

    一度成功した画像は中継側に長く保存される。最後まで取れなかった URL を返す。
    """
    pending = [proxied(u) for u in urls]
    for number in range(rounds):
        if number:
            time.sleep(wait)
        failed = []
        for url in pending:
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "mathhistory-warm/1.0"})
                with urllib.request.urlopen(request, timeout=40) as response:
                    response.read()
            except OSError:
                failed.append(url)
        pending = failed
        if not pending:
            break
    return pending


def image_urls(article: dict) -> list[str]:
    urls = [RAW + p.relative_to(HERE).as_posix() for p in used_images(article)]
    portrait = load_portraits().get(article["id"])
    return urls + ([portrait["url"]] if portrait else [])


def build_mail(article: dict, status: str) -> str:
    parts = []
    if image_path(article):
        parts += [img(image_path(article), f"{article['topic']}のイメージ画像"), f"<p>{CAPTION}</p>"]
    parts.append(f"<p>時代：{article['era']}　地域：{article['region']}</p>")
    portrait = load_portraits().get(article["id"])
    if portrait:
        parts += [
            f'<p><img src="{html.escape(portrait["url"])}" alt="{html.escape(portrait["caption"])}" '
            f'width="320" style="max-width:100%;height:auto"></p>',
            f'<p>{html.escape(portrait["caption"], quote=False)}<br>画像：<a href="{html.escape(portrait["page"])}">'
            f'ウィキメディア・コモンズ</a>（{portrait["license"]}）</p>',
        ]
    for block in blocks(article["body"]):
        figure = FIGURE.match(block)
        if figure:
            parts += [img(FIGURES / f"{figure[1]}.png", figure[2]), f"<p>図：{html.escape(figure[2], quote=False)}</p>"]
        elif block.startswith("### "):
            parts.append(f"<h3>{html.escape(block[4:], quote=False)}</h3>")
        elif block.startswith("## "):
            parts.append(f"<h2>{html.escape(block[3:], quote=False)}</h2>")
        else:
            parts.append(f"<p>{html.escape(block, quote=False).replace(chr(10), '<br>')}</p>")
    link = load_links()[article["id"]]
    parts.append(
        f'<p>一次情報・参考リンク：<a href="{html.escape(link["url"])}">'
        f'{html.escape(link["label"], quote=False)}</a></p>'
    )
    shortcodes = (
        f"[status {status}]\n[category 数学史]\n"
        f"[tags {article['region']}の数学史, {article['era']}, {article['topic']}]\n"
    )
    body = "\n".join(parts)
    return f"{shortcodes}\n{body}\n[end]\n"


def build_message(subject: str, body: str):
    message = MIMEText(body, "html", "utf-8")
    message["Subject"] = subject
    return message


def send(subject: str, body: str) -> None:
    user = os.environ["SMTP_USER"].strip()
    password = os.environ["SMTP_PASS"].replace(" ", "").strip()
    target = os.environ["WP_POST_EMAIL"].strip()
    if not (user and password and target):
        raise SystemExit("SMTP_USER / SMTP_PASS / WP_POST_EMAIL のどれかが空です")
    message = build_message(subject, body)
    message["From"] = user
    message["To"] = target
    host = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
    port = int(os.environ.get("SMTP_PORT") or 587)
    with smtplib.SMTP(host, port, timeout=30) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--test", metavar="ID", help="指定の記事を下書きで送る（表示確認用。台帳に記録しない）")
    parser.add_argument("--warm", action="store_true", help="全記事の画像を画像中継に読み込ませる")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    articles = load_articles()
    problems = check(articles)
    if problems:
        print("\n".join(problems))
        return 1
    ledger = load_ledger()
    candidates = remaining(articles, ledger)
    print(f"記事 {len(articles)} 本、投稿済み {len(ledger)} 本、残り {len(candidates)} 本")
    if args.check:
        return 0

    if args.warm:
        urls = [u for a in articles for u in image_urls(a)]
        failed = warm(urls, rounds=12)
        print(f"画像 {len(urls)} 枚、読み込めなかったもの {len(failed)} 枚")
        print("\n".join(failed))
        return 1 if failed else 0

    if args.test:
        found = [a for a in articles if a["id"] == args.test]
        if not found:
            print(f"::error::記事がありません: {args.test}")
            return 1
        article = found[0]
        title = "【表示テスト】" + article["title"]
        mail = build_mail(article, "draft")
        if args.dry_run:
            print(title)
            print(mail)
            return 0
        warm(image_urls(article))
        send(title, mail)
        print(f"下書きで送信しました（台帳には記録しない）: {title}、画像 {len(used_images(article))} 枚")
        return 0

    today = datetime.now(JST).strftime("%Y-%m-%d")
    if not args.dry_run and any(e["date"] == today for e in ledger):
        print(f"{today} は投稿済みなので何もしません")
        return 0
    if not candidates:
        print("::error::書き溜めがなくなりました。記事を追加してください")
        return 1

    article = pick(candidates, random.SystemRandom())
    status = os.environ.get("POST_STATUS") or "draft"
    mail = build_mail(article, status)
    print(f"選んだ記事: [{article['era']}/{article['region']}] {article['title']} （{status}）")
    if args.dry_run:
        print(mail)
        return 0

    failed = warm(image_urls(article))
    if failed:
        print(f"::warning::画像中継が取得できていない画像が {len(failed)} 枚あります")
    send(article["title"], mail)
    ledger.append({"date": today, "status": status, **{k: article[k] for k in KEYS}})
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("送信して台帳に記録しました")
    if len(candidates) - 1 <= LOW_STOCK:
        print(f"::warning::書き溜めの残りが {len(candidates) - 1} 本です")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
