"""添付ファイルを AI に読ませる（fox-kit 標準）。 python3 tests/test_attachments.py
2026-12-15 会話ボットが PDF を貼られても「届いていません」と答えた（本文の文字しか読んでいなかった）ことの再発防止。"""
import os, sys, tempfile, filecmp
from pathlib import Path
home = tempfile.mkdtemp(); os.environ["HOME"] = os.environ["USERPROFILE"] = home
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "tools" / "fox-bridge"))
import attachments as att, bridge as b, common as c  # noqa: E402

# 部品の写しが本体と同じ（自前ボット用の棚に古い版が残らない）
assert filecmp.cmp(root / "tools/fox-bridge/attachments.py", root / "bridge-framework/attachments.py", shallow=False), \
    "bridge-framework/attachments.py を tools/fox-bridge/attachments.py と同じにする"

# 名前：フォルダの外へ出られない・空でも名前が付く・拡張子は残る
assert att.safe_name("../../etc/passwd") == "passwd"
assert att.safe_name("a/b\\c:d.pdf") == "c_d.pdf" and att.safe_name("", 3) == "file3"
assert att.safe_name("あ" * 300 + ".pdf").endswith(".pdf") and len(att.safe_name("あ" * 300 + ".pdf")) <= 110

# 保存：大きすぎるものは断り、半端なファイルを残さない
src = Path(home) / "src.pdf"; src.write_bytes(b"%PDF-1.4 test")
out = att.save(src.as_uri(), Path(home) / "in" / "a.pdf")
assert out.read_bytes() == b"%PDF-1.4 test"
try:
    att.save(src.as_uri(), Path(home) / "in" / "big.pdf", max_bytes=4); raise SystemExit("大きすぎるのに受け取った")
except ValueError:
    assert not (Path(home) / "in" / "big.pdf").exists()

# 説明文：種類ごとの開き方・見たふりをしない約束・受け取れなかったものも伝える
blk = att.prompt_block([Path("/x/a.pdf"), Path("/x/b.xlsx"), Path("/x/c.png"), "（d.pdf は受け取れませんでした）"])
assert "/x/a.pdf（PDF" in blk and "openpyxl" in blk and "/x/c.png（画像" in blk and "d.pdf は受け取れません" in blk
assert "見たことにせず" in blk and att.prompt_block([]) == ""

# Discord：返信の形で送られたら、返信先の発言のファイルも拾う（「この資料と同じ形で」）
msg = {"attachments": [{"filename": "new.pdf", "url": "u1"}],
       "referenced_message": {"attachments": [{"filename": "見本.pdf", "url": "u2"}]}}
assert att.discord_files(msg) == [("new.pdf", "u1", "この発言"), ("見本.pdf", "u2", "返信先の発言")]
assert att.discord_files({"content": "x"}) == []

# collect：受け取れないファイルがあっても止まらず、AI には「受け取れなかった」と渡す
items = att.collect([("ok.pdf", src.as_uri()), ("ng.pdf", "file:///no/such/file.pdf")], Path(home) / "inbox", log=lambda *a: None)
assert isinstance(items[0], Path) and items[0].name == "0_ok.pdf" and "ng.pdf は受け取れませんでした" in items[1]
again = att.collect([("ok.pdf", src.as_uri())], Path(home) / "inbox", log=lambda *a: None)
assert again[0] != items[0] and items[0].exists()   # 同じ秒に2回受け取っても上書きしない

# 中継（fox-bridge）を通しで：添付つきの発言 → 保存 → AI への頼みに説明文とパスが入る
seen = {}
class Api:
    def download(self, url, dest): return att.save(url, dest)
    def typing(self, ch):
        class S:
            def set(self): pass
        return S()
    def send(self, *a, **k): pass
def fake_claude(prompt, sid, platform):
    seen["prompt"] = prompt
    return {"result": "読みました", "session_id": "s"}, ""
b.run_claude = fake_claude
c.CONF_DIR.mkdir(parents=True, exist_ok=True)
b.handle(Api(), "discord", "C1", [{"user": "u", "name": "u", "bot": False, "text": "これと同じ形で3件作って",
                                    "files": [("../見本.pdf", src.as_uri())], "reply_to": ""},
                                   {"user": "u", "name": "u", "bot": False, "text": "", "files": [("見本.pdf", src.as_uri())], "reply_to": ""}], {}, {})
p = seen["prompt"]
assert "【添付ファイル】" in p and "0_見本.pdf（PDF" in p and "1_見本.pdf（PDF" in p and str(c.INBOX) in p, p  # 同じ名前でも上書きしない
print("ok test_attachments")
