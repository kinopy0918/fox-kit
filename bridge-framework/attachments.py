#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
添付ファイルを AI に読ませる（fox-kit の標準装備）

Discord / Slack で受け取ったファイルを手元に保存し、AI に「どこに何があって、どう開くか」を
渡す。会話ボットを作るときは最初からこれを使う。添付を読まないボットは、PDF を貼られても
「届いていません」と答えてしまう（2026-12-15 ヌタシタで実際に起きた）。

  save()          URL からファイルを保存する（名前を安全にする・大きすぎるものは断る）
  readable()      AI が読める形にする（HEIC→JPEG、動画→コマ画像。音声は文字起こしの案内）
  prompt_block()  AI に渡す説明文。種類ごとの開き方と「開けなかったら見たことにしない」
  discord_files() Discord の発言から添付を集める（返信先の発言に付いたファイルも拾う）
  prune()         古い添付を消す

標準ライブラリだけで動く。fox-kit の bridge-framework/attachments.py は、このファイルの写し
（tests/test_attachments.py が中身の一致を確かめる。直すときは両方そろえる）。
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

MAX_BYTES = 25 * 1024 * 1024  # Discord の無料の上限と同じ。これより大きいものは受け取らない
IMAGE = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}
PDF = {".pdf"}
TABLE = {".csv", ".tsv", ".xlsx", ".xlsm", ".xls", ".numbers"}
DOC = {".docx", ".doc", ".pptx", ".ppt", ".pages", ".key", ".rtf"}
TEXT = {".txt", ".md", ".json", ".log", ".vtt", ".srt", ".yaml", ".yml", ".xml", ".html", ".htm", ".ini", ".toml"}
VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".avi"}
AUDIO = {".m4a", ".mp3", ".wav", ".aac", ".caf", ".ogg", ".oga", ".opus"}


def safe_name(name: str, i: int = 0) -> str:
    """保存用のファイル名。フォルダの区切りや制御文字を消し、長すぎる名前を切る（拡張子は残す）。"""
    base = re.split(r"[/\\]", name or "")[-1]  # Mac でも Windows でも、どちらの区切りの先も捨てる
    n = re.sub(r'[\x00-\x1f:*?"<>|]', "_", base).strip(" .")
    if not n:
        return f"file{i}"
    stem, ext = Path(n).stem, Path(n).suffix[:10]
    return stem[:100] + ext


def save(url: str, dest: Path, headers: dict | None = None, max_bytes: int = MAX_BYTES) -> Path:
    """url の中身を dest に保存する。max_bytes を超えたら途中で止めて消し、ValueError。"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "fox-kit", **(headers or {})})
    got = 0
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
            while chunk := r.read(1 << 16):
                got += len(chunk)
                if got > max_bytes:
                    raise ValueError(f"{max_bytes // (1024 * 1024)}MB を超えるので受け取りませんでした")
                f.write(chunk)
    except BaseException:
        dest.unlink(missing_ok=True)  # 半端なファイルを残さない（残すと AI が中身だと思って読む）
        raise
    return dest


def _ffmpeg():
    return shutil.which("ffmpeg") or next(
        (x for x in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg") if Path(x).exists()), None)


def readable(p: Path) -> list:
    """AI が読める形にして返す（Path か、AI への注意書きの文字列）。HEIC→JPEG、動画→最大8枚のコマ画像。"""
    ext = p.suffix.lower()
    if ext in (".heic", ".heif") and sys.platform == "darwin":
        jpg = p.with_suffix(".jpg")
        if subprocess.run(["sips", "-s", "format", "jpeg", str(p), "--out", str(jpg)], capture_output=True).returncode == 0:
            return [jpg]
        return [p]
    if ext in VIDEO:
        ff = _ffmpeg()
        if ff:
            out = p.parent / (p.stem + "_frames")
            out.mkdir(exist_ok=True)
            subprocess.run([ff, "-v", "error", "-i", str(p), "-vf", "fps=1/3,scale=768:-1", "-frames:v", "8",
                            str(out / "f_%02d.jpg")], capture_output=True)
            frames = sorted(out.glob("f_*.jpg"))
            if frames:
                return [p, *frames]
        return [p, f"（{p.name} は動画です。コマ画像を作れなかったので中身は見ていません）"]
    if ext in AUDIO:
        return [p, f"（{p.name} は音声です。中身が要るなら whisper などで文字起こししてから答えること。起こせなければ聞いていないと伝える）"]
    return [p]


HOWTO = {
    "画像": "Read で開いて見る",
    "PDF": "Read で開く（10ページを超えるものは pages を指定して分けて読む）",
    "表": "CSV は Read。Excel は python（openpyxl か pandas）で全部のシートを読む",
    "文書": "Word・PowerPoint は python（python-docx / python-pptx）で読む。無ければ Mac は textutil、だめなら zip を開いて中の XML を読む",
    "文字": "Read で開く",
    "そのほか": "種類に合った方法で開く",
}


def kind(p: Path) -> str:
    ext = p.suffix.lower()
    return ("画像" if ext in IMAGE else "PDF" if ext in PDF else "表" if ext in TABLE
            else "文書" if ext in DOC else "文字" if ext in TEXT else "そのほか")


def prompt_block(items: list) -> str:
    """readable() の結果を並べたものから、AI に渡す説明文を作る。何も無ければ空文字。"""
    if not items:
        return ""
    lines = []
    for x in items:
        if isinstance(x, Path):
            k = kind(x)
            lines.append(f"- {x}（{k}：{HOWTO[k]}）")
        else:
            lines.append(f"- {x}")
    return ("【添付ファイル】相手がファイルを送っています。下のファイルを必ず開いて中身を確かめてから答えること。"
            "開けなかったものは、見たことにせず「開けなかった」と伝える。中身を想像で書かない。\n" + "\n".join(lines))


def discord_files(msg: dict) -> list:
    """Discord の発言（API の message）から [(ファイル名, URL, どこの添付か)] を集める。
    返信の形で送られたときは、返信先の発言に付いたファイルも拾う（「この資料と同じ形で」に答えるため）。"""
    out = [(a.get("filename") or "file", a["url"], "この発言") for a in msg.get("attachments") or [] if a.get("url")]
    ref = msg.get("referenced_message") or {}
    out += [(a.get("filename") or "file", a["url"], "返信先の発言") for a in ref.get("attachments") or [] if a.get("url")]
    return out


def new_box(inbox: Path) -> Path:
    """受け取り1回分のフォルダ（日時＋ランダム）。同じ秒に2回受け取っても上書きしない。"""
    inbox.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=inbox))


def collect(files: list, inbox: Path, headers: dict | None = None, log=print) -> list:
    """[(名前, URL, ...)] を inbox の新しいフォルダに保存して readable() した結果を返す。失敗は注意書きにして残す。"""
    day = new_box(inbox)
    items = []
    for i, f in enumerate(files):
        name, url = f[0], f[1]
        try:
            items += readable(save(url, day / f"{i}_{safe_name(name, i)}", headers))
        except Exception as e:  # URL は期限付き。受け取れなかったことを AI にも伝える（見たふりをさせない）
            log(f"添付を受け取れませんでした: {name}: {e}")
            items.append(f"（{name} は受け取れませんでした：{e}。中身を見ていないので、見たことにしないこと）")
    return items


def prune(inbox: Path, days: int = 45):
    """inbox の中で days 日より古いものを消す（ふくらみ続けないように）。"""
    limit = time.time() - days * 86400
    if not inbox.is_dir():
        return
    for d in inbox.iterdir():
        try:
            if d.stat().st_mtime < limit:
                shutil.rmtree(d) if d.is_dir() else d.unlink()
        except OSError:
            pass
