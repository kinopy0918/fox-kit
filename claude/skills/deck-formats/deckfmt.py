#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""資料の型を使う道具（Python 標準だけ・見た目の確認と PDF は Chrome／Edge を使う）

  python3 deckfmt.py list                         型の一覧
  python3 deckfmt.py pick 03 07 05 [出力.png]      3つの型の空の型を1枚に並べる（どの3つで作るかを見せる用）
  python3 deckfmt.py narabe 案1.html 案2.html 案3.html [出力.png]   作った3案の全ページを横に並べる（良いページを拾ってもらう用）
  python3 deckfmt.py new 03 資料.html              空の型を写す（すでにあれば止まる）
  python3 deckfmt.py check 資料.html               目次のずれ・要素の欠け・はみ出し・仮の文字の消し忘れ
  python3 deckfmt.py pdf 資料.html [資料.pdf]      PDF にする
"""
import base64
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KATA = [("01", "提案", "協賛・取引先への提案"), ("02", "計画・テスト", "新規事業・テスト"), ("03", "報告・分析", "月次・広告の報告"),
        ("05", "仕組み図", "業務の流れ・AI化・会議の議題"), ("06", "講演・授業", "講演・授業"), ("07", "調査", "市場・まちの調査"),
        ("08", "投資・共同事業", "投資家・共同事業"), ("09", "会社・事業の紹介", "会社・事業の紹介"),
        ("10", "A4で配る紙の4つの形", "議事録・現地シート・記入表・担当表"), ("11", "現場の絵で見せる提案", "現場の人への提案"),
        ("12", "一緒に決めるための絵の資料", "一緒にやる相手への相談"), ("13", "写真と実例4つの自己紹介", "初対面の自己紹介（A4横・表裏）"),
        ("14", "横に並べて比べる1枚", "2つか3つから選ぶとき"), ("15", "紙芝居", "めくりながら話す提案"),
        ("16", "いま／足すと の見開き", "いまに1つ足す提案"), ("17", "路線図", "だれが・いつ動くか"),
        ("18", "まん中に主役を置く図", "回り続ける仕組み"), ("19", "分かったこと／まだ分からないこと", "聞き取りの途中の調査"),
        ("20", "地図や絵から線を引いて書く", "場所や現場が中心の調査")]
PROBE = r"""<script>window.addEventListener('load',async()=>{await document.fonts.ready;const o=[];
const P=[...document.querySelectorAll('.p,.slide')],N=P.length,at=(i,t)=>o.push((i+1)+'枚目: '+t);
const rects=n=>{const g=document.createRange();g.selectNodeContents(n);return [...g.getClientRects()]};
P.forEach((s,i)=>{const b=s.getBoundingClientRect(),first=i===0;
 if(!s.querySelector('.lg,.logo'))at(i,'ロゴが無い');
 const pn=s.querySelector('.pn')||[...s.querySelectorAll('.foot b')].pop();
 if(!pn)at(i,'ページ番号が無い');else if(parseInt(pn.textContent,10)!==i+1)at(i,'ページ番号が違う '+pn.textContent.trim());
 const sm=s.querySelector('.pn small');if(sm&&parseInt(sm.textContent.replace(/\D/g,''),10)!==N)at(i,'総数が違う '+sm.textContent.trim());
 if(!first&&!s.querySelector('.th,.label'))at(i,'テーマが無い');
 if(!first&&!s.querySelector('.tt,h1,.big'))at(i,'タイトルが無い（大きな一文の頁なら問題なし）');
 if(/文字が入|この頁で言いたい|テーマの名前|一言で説明|資料の名前|出典・仮・案などの注記|HEADL|0000年00月00日|00月00日|000-0000-0000|name@example\.com|間取りの図をここに/.test(s.textContent))at(i,'仮の文字が残っている');
 if(s.querySelector('img[alt="ロゴ"][src^="data:image/svg"]'))at(i,'ロゴが仮のまま');
 if(s.querySelector('img[alt="写真"][src^="data:image/svg"]'))at(i,'写真が仮のまま');
 const w=document.createTreeWalker(s,4);while(w.nextNode()){const t=w.currentNode;if(!t.textContent.trim()||t.parentElement.closest('script,style'))continue;
  if(rects(t).some(r=>r.width>1&&(r.left<b.left-3||r.right>b.right+3||r.top<b.top-8||r.bottom>b.bottom+8)))at(i,'はみ出し '+t.textContent.trim().slice(0,12))}
 const fr=[...s.querySelectorAll('.fl span,.pn')];fr.forEach(f=>{const R=rects(f);const v=document.createTreeWalker(s,4);while(v.nextNode()){const t=v.currentNode;if(!t.textContent.trim()||t.parentElement.closest('.fl,.pn,script,style'))continue;
  if(rects(t).some(a=>R.some(c=>Math.min(a.right,c.right)-Math.max(a.left,c.left)>2&&Math.min(a.bottom,c.bottom)-Math.max(a.top,c.top)>3)))at(i,'下の帯と重なる '+t.textContent.trim().slice(0,12))}})});
const rows=[...document.querySelectorAll('.tc a,.toc .r')];if(!rows.length&&!document.querySelector('.ix'))o.push('目次が無い');
const no=e=>{const x=e.querySelector('.th b,.label .ch');return x?parseInt(x.textContent,10):0};
rows.forEach(a=>{const k=a.querySelector('b,.n'),pg=a.querySelector('em,.pg');if(!k||!pg)return;const n=P.map((p,i)=>no(p)===parseInt(k.textContent,10)?i+1:0).filter(Boolean);const z=x=>String(x).padStart(2,'0');const w=n.length?'P.'+z(n[0])+(n.length>1?'-'+z(n[n.length-1]):''):'（頁なし）';
 if(pg.textContent.trim()!==w)o.push('目次の '+k.textContent+' は '+w+' が正しい（いまは '+pg.textContent.trim()+'）');
 const nm=a.querySelector('strong,.t');P.forEach((p,i)=>{if(no(p)!==parseInt(k.textContent,10))return;const t=p.querySelector('.th');if(nm&&t){const c=t.cloneNode(true);c.querySelectorAll('b').forEach(x=>x.remove());if(c.textContent.trim()!==nm.textContent.trim())at(i,'テーマ名が目次と違う '+c.textContent.trim())}})});
document.body.innerHTML='<pre id="r">'+[...new Set(o)].join('\n').replace(/</g,'&lt;')+'\n枚数 '+N+'</pre>'})</script>"""


def browser() -> str:
    c = [os.environ.get("DECKFMT_CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
         "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(v):
            c += [os.path.join(os.environ[v], "Google", "Chrome", "Application", "chrome.exe"),
                  os.path.join(os.environ[v], "Microsoft", "Edge", "Application", "msedge.exe")]
    for x in c:
        if x and os.path.exists(x):
            return x
    for n in ("google-chrome", "chromium", "chrome"):
        if shutil.which(n):
            return shutil.which(n) or ""
    sys.exit("Chrome も Edge も見つかりません。入れてからもう一度どうぞ")


def run(*args: str) -> str:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory() as d:
        try:
            r = subprocess.run([browser(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                                "--virtual-time-budget=6000", f"--user-data-dir={d}", *args],
                               capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            sys.exit("ブラウザが120秒で終わりませんでした")
    return r.stdout.decode("utf-8", "replace")


def kata(k: str) -> Path:
    d = HERE / "formats" / k
    if d.is_dir():
        return d
    sys.exit(f"型 {k} はありません（list で番号を確かめてください。04 は 05 仕組み図に入りました）")


def need(p: str) -> Path:
    f = Path(p).expanduser().resolve()
    if not f.is_file():
        sys.exit(f"見つかりません: {f}")
    return f


def size(b: bytes):
    i = 2
    while i < len(b):   # JPEG の大きさ（SOF）を読む
        if b[i + 1] in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
        i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
    return 4, 3


def pick(ks: list, out: str) -> None:
    cols, tall, w = "", 0, (2200 - 48 - 24 * (len(ks) - 1)) / len(ks)
    for i, k in enumerate(ks):
        d = kata(k)
        n, b = next((n, b) for a, n, b in KATA if a == k)
        a, c = size((d / "sheet.jpg").read_bytes())
        tall = max(tall, w * c / a)
        img = base64.b64encode((d / "sheet.jpg").read_bytes()).decode()
        cols += f'<div><h2>{"①②③④⑤"[i]} {k} {n}</h2><p>{b}</p><img src="data:image/jpeg;base64,{img}"></div>'
    page = f'<!doctype html><meta charset="utf-8"><style>body{{margin:24px;background:#fff;font-family:"Noto Sans JP","Hiragino Sans","Yu Gothic UI",sans-serif;display:grid;grid-template-columns:repeat({len(ks)},1fr);gap:24px;align-items:start}}h2{{font-size:28px;margin:0}}p{{margin:2px 0 10px;color:#555;font-size:18px}}img{{width:100%;display:block}}</style>{cols}'
    o = Path(out).expanduser().resolve()
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "p.html"
        f.write_text(page, encoding="utf-8")
        run(f"--screenshot={o}", f"--window-size=2200,{int(tall) + 160}", f.as_uri())
    print(o if o.is_file() else "画像を作れませんでした")


def narabe(hs: list, out: str) -> None:
    cols, tall, cw = "", 0, 700
    with tempfile.TemporaryDirectory() as t:
        for i, f in enumerate(hs):
            s = f.read_text(encoding="utf-8")
            m = re.search(r"@page\s*{\s*size:\s*(\d+)px\s+(\d+)px", s)
            w, h = (int(m.group(1)), int(m.group(2))) if m else (1440, 810)
            n = len(re.findall(r'<(?:section|div)[^>]*class="(?:p|slide)[ "]', s)) or 1
            g, tmp = Path(t) / f"{i}.png", f.parent / f".narabe_{os.getpid()}.html"   # 画像の相対パスが切れないよう同じ場所に置く
            css = "<style>body{margin:0!important}.p,.slide{margin:0 0 20px!important}</style>"
            try:
                tmp.write_text(s.replace("</body>", css + "</body>") if "</body>" in s else s + css, encoding="utf-8")
                run(f"--screenshot={g}", f"--window-size={w},{n * (h + 20)}", tmp.as_uri())
            finally:
                tmp.unlink(missing_ok=True)
            if not g.is_file():
                sys.exit(f"画像にできませんでした: {f.name}")
            tall = max(tall, cw * n * (h + 20) // w)
            name = f.stem if f.stem.startswith("案") else f"案{i + 1}　{f.stem}"
            cols += f'<div><h2>{html.escape(name)}</h2><img src="{i}.png"></div>'
        page = f'<!doctype html><meta charset="utf-8"><style>body{{margin:24px;background:#fff;font-family:"Noto Sans JP","Hiragino Sans","Yu Gothic UI",sans-serif;display:grid;grid-template-columns:repeat({len(hs)},{cw}px);gap:24px;align-items:start}}h2{{font-size:28px;margin:0 0 10px}}img{{width:100%;display:block}}</style>{cols}'
        p, o = Path(t) / "p.html", Path(out).expanduser().resolve()
        p.write_text(page, encoding="utf-8")
        run(f"--screenshot={o}", f"--window-size={48 + len(hs) * cw + 24 * (len(hs) - 1)},{tall + 120}", p.as_uri())
    print(o if o.is_file() else "画像を作れませんでした")


def check(src: Path) -> int:
    t = src.read_text(encoding="utf-8")
    f = src.parent / f".check_{os.getpid()}.html"   # 画像の相対パスが切れないよう同じ場所に置く
    try:
        f.write_text(t.replace("</body>", PROBE + "</body>") if "</body>" in t else t + PROBE, encoding="utf-8")
        d = run("--dump-dom", "--window-size=1960,1200", f.as_uri())
    finally:
        f.unlink(missing_ok=True)
    m = re.search(r'<pre id="r">(.*?)</pre>', d, re.S)
    if not m:
        sys.exit("点検できませんでした（ページが読み込めません）")
    s = html.unescape(m.group(1)).strip().split("\n")
    bad = [x for x in s[:-1] if x]
    print("\n".join(bad + [f"{s[-1]}　見つかった点 {len(bad)}件"]))
    return 1 if bad else 0


def main(a: list) -> int:
    if not a or a[0] not in ("list", "pick", "narabe", "new", "check", "pdf"):
        print(__doc__)
        return 2
    if a[0] == "list":
        print("\n".join(f"{k} {n}：{b}" for k, n, b in KATA))
    elif a[0] == "pick":
        ks = [x for x in a[1:] if re.fullmatch(r"\d\d", x)]
        rest = [x for x in a[1:] if x not in ks]
        if not 2 <= len(ks) <= 4:
            sys.exit("型を2〜4つ選んでください（例：pick 03 07 05）")
        pick(ks, rest[0] if rest else str(Path(tempfile.gettempdir()) / "kata.png"))
    elif a[0] == "narabe":
        hs = [need(x) for x in a[1:] if x.lower().endswith((".html", ".htm"))]
        rest = [x for x in a[1:] if x.lower().endswith(".png")]
        if not 2 <= len(hs) <= 4:
            sys.exit("作った資料を2〜4つ並べてください（例：narabe 案1.html 案2.html 案3.html）")
        narabe(hs, rest[0] if rest else str(hs[0].parent / "3案.png"))
    elif len(a) < 2 or (a[0] == "new" and len(a) < 3):
        print(__doc__)
        return 2
    elif a[0] == "new":
        o = Path(a[2]).expanduser().resolve()
        if o.exists():
            sys.exit(f"すでにあります（上書きしません）: {o}")
        o.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(kata(a[1]) / "blank.html", o)
        print(o)
    elif a[0] == "check":
        return check(need(a[1]))
    else:
        s = need(a[1])
        o = Path(a[2]).expanduser().resolve() if len(a) > 2 else s.with_suffix(".pdf")
        run("--no-pdf-header-footer", f"--print-to-pdf={o}", s.as_uri())
        print(o if o.is_file() else "PDF を作れませんでした")
    return 0


if __name__ == "__main__":
    for st in (sys.stdout, sys.stderr):
        if hasattr(st, "reconfigure"):
            st.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
