// fox-kit：Antigravity を Claude 中心にする小さな拡張機能
//  1) 起動時：右側の帯（Gemini の Agent。設定では止められない）を閉じ、左を Claude の会話一覧にする
//  2) ⌘⇧2（Windows は Ctrl+Shift+2）：範囲を選んで画面を撮る → Claude に「この画面を見て」と送る（Mac は画像ファイルを会話に入れる・Windows は画像と文字を貼る）
//     外からも呼べる：open "antigravity-ide://fox-kit.claude-first/shot"（Stream Deck などのボタン用）
//     撮った画像を渡すだけなら …/shot?file=<png のパス>（Mac 全体の ⌘⇧2＝tools/shot-hotkey が使う。撮影は飛ばす）
const vscode = require("vscode");
const cp = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const exec = (cmd, args) => new Promise((res) => cp.execFile(cmd, args, (err, out) => res({ ok: !err, out: String(out || "") })));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

async function run(cmds) {
  for (const cmd of cmds) {
    try { await vscode.commands.executeCommand(cmd); return true; } catch (e) { /* 次の手へ */ }
  }
  return false;
}

async function claudeFirst() {
  const cfg = vscode.workspace.getConfiguration("foxKit.claudeFirst");
  if (!cfg.get("enabled", true)) return;
  await run(["workbench.action.closeAuxiliaryBar"]);
  // 会話は真ん中のタブで開く。Claude Code は一度右の小窓で開くと「次からも右」と覚えてしまうので、起動のたびに戻す
  if (cfg.get("keepCenter", true)) {
    const cc = vscode.workspace.getConfiguration("claudeCode");
    if (cc.get("preferredLocation") !== "panel") {
      try { await cc.update("preferredLocation", "panel", vscode.ConfigurationTarget.Global); } catch (e) {}
    }
  }
  // 左：会話一覧（Claude Code の「会話の一覧」が使える版のときだけ出る）
  if (cfg.get("sessionsOnLeft", true)) await run(["workbench.view.extension.claude-sessions-sidebar"]);
}

// ---------------------------------------------------------------- 画面を撮って Claude に見せる
function shotDir() {
  const d = path.join(os.tmpdir(), "fox-shot");
  fs.mkdirSync(d, { recursive: true });
  for (const f of fs.readdirSync(d)) {            // 1日より古い撮影は消す（写り込みを残さない）
    const p = path.join(d, f);
    try { if (Date.now() - fs.statSync(p).mtimeMs > 864e5) fs.unlinkSync(p); } catch (e) {}
  }
  return d;
}

// Enter をこの Antigravity（プロセス番号）だけに送る。System Events は名前（Electron）で引くので、2つ動いていると別の窓に押す
const ENTER_JXA = `ObjC.import("AppKit"); ObjC.import("CoreGraphics"); ObjC.bindFunction("CGPreflightPostEventAccess", ["bool", []]);
function run(a) {
  const pid = Number(a[0]);
  if (!$.CGPreflightPostEventAccess()) return "denied";
  if (a[1] === "1") { const p = $.NSRunningApplication.runningApplicationWithProcessIdentifier(pid); if (p.isNil()) return "nopid"; p.activateWithOptions(3); delay(0.4); }
  for (const down of [true, false]) { const e = $.CGEventCreateKeyboardEvent($(), 36, down); $.CGEventSetFlags(e, 0); $.CGEventPostToPid(pid, e); delay(0.03); }
  return "ok";
}`;

// Mac：クリップボードと ⌘V は使わない。貼る指示が遅れて実行され、あとから入れた中身が貼られる（画像だけ・文字だけになる。2026-12-02）。
// Claude 拡張の addToChat で画像ファイルを直接会話に入れ、Enter は会話ログに届くまで最大3回押す（空の入力欄での Enter は何も起きない）。
async function sendShotMac(file, msg, send) {
  const id = String(Date.now());
  const dir = path.join(os.homedir(), ".fox-shot");                  // 1日より古いものは次に撮ったとき消す。名前が Claude への言葉になる
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  for (const f of fs.readdirSync(dir)) {
    const p = path.join(dir, f);
    try { if (Date.now() - fs.statSync(p).mtimeMs > 864e5) fs.unlinkSync(p); } catch (e) {}
  }
  const name = (msg.replace(/[\s/\\:"'#?*<>|()]+/g, "").slice(0, 40) || "この画面を見て") + "-" + id + ".png";
  const shot = path.join(dir, name);
  fs.copyFileSync(file, shot);
  await run(["claude-vscode.focus"]);
  try { await vscode.commands.executeCommand("claude-vscode.addToChat", vscode.Uri.file(shot)); }
  catch (e) { vscode.window.showWarningMessage("画面は撮れましたが、Claude に渡せませんでした：" + shot); return; }
  if (!send) return;
  const pid = Number(process.env.VSCODE_PID) || 0;
  await wait(800);
  for (let i = 0; i < 3; i++) {
    const r = await exec("/usr/bin/osascript", ["-l", "JavaScript", "-e", ENTER_JXA, String(pid), i === 0 ? "1" : "0"]);
    if (!r.ok || !r.out.includes("ok")) { vscode.window.showWarningMessage("画面は Claude の入力欄に入れました。送信できないので Enter を押してください（システム設定 → アクセシビリティで Antigravity をオン）。"); return; }
    for (let t = 0; t < 8; t++) { await wait(300); if (delivered(id)) return; }
  }
  vscode.window.showWarningMessage("画面は Claude の入力欄に入っています。Enter を押すと送れます。");
}

// 会話ログ（~/.claude/projects/*/*.jsonl）の最近動いたものの末尾に、この撮影の番号があるか
function delivered(id) {
  const root = path.join(os.homedir(), ".claude", "projects");
  try {
    for (const d of fs.readdirSync(root)) {
      let files = []; try { files = fs.readdirSync(path.join(root, d)); } catch (e) { continue; }
      for (const f of files) {
        if (!f.endsWith(".jsonl")) continue;
        const p = path.join(root, d, f), st = fs.statSync(p);
        if (Date.now() - st.mtimeMs > 15000) continue;
        const n = Math.min(st.size, 262144), b = Buffer.alloc(n), fd = fs.openSync(p, "r");
        try { fs.readSync(fd, b, 0, n, st.size - n); } finally { fs.closeSync(fd); }
        if (b.includes(id)) return true;
      }
    }
  } catch (e) {}
  return false;
}

async function shotToClaude(given) {
  const cfg = vscode.workspace.getConfiguration("foxKit.shot");
  const msg = cfg.get("message", "この画面を見て");
  const send = cfg.get("autoSend", true);
  if (process.platform === "darwin") {
    let file = typeof given === "string" && given.endsWith(".png") ? given : "";
    if (!file) {
      file = path.join(shotDir(), `shot-${Date.now()}.png`);
      await exec("/usr/sbin/screencapture", ["-i", file]);         // 範囲を選ぶ（スペースで窓ごと・Esc でやめる）
    }
    if (!fs.existsSync(file)) return;                                // やめたときは何もしない
    await sendShotMac(file, msg, send);
  } else if (process.platform === "win32") {
    // Windows：範囲を選ぶ画面（Win+Shift+S と同じ）を出し、撮れたら Claude に貼って送る
    await exec("explorer.exe", ["ms-screenclip:"]);
    const ps = `
Add-Type -AssemblyName System.Windows.Forms
for ($i = 0; $i -lt 120; $i++) { Start-Sleep -Milliseconds 500; if ([System.Windows.Forms.Clipboard]::ContainsImage()) { exit 0 } }
exit 1`;
    await exec("powershell", ["-NoProfile", "-Sta", "-Command", "Set-Clipboard -Value $null; " + ps]).then(async (r) => {
      if (!r.ok) return;
      await run(["claude-vscode.focus"]);
      await wait(400);
      const keys = `
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.SendKeys]::SendWait('^v'); Start-Sleep -Milliseconds 900
Set-Clipboard -Value ${JSON.stringify(msg).replace(/"/g, "'")}
[System.Windows.Forms.SendKeys]::SendWait('^v'); Start-Sleep -Milliseconds 400
${send ? "[System.Windows.Forms.SendKeys]::SendWait('{ENTER}')" : ""}`;
      await exec("powershell", ["-NoProfile", "-Sta", "-Command", keys]);
    });
  }
}

function activate(context) {
  context.subscriptions.push(vscode.commands.registerCommand("foxKit.shotToClaude", (f) => shotToClaude(f)));
  context.subscriptions.push(vscode.window.registerUriHandler({ handleUri(uri) { if (uri.path === "/shot") shotToClaude(new URLSearchParams(uri.query).get("file") || undefined); } }));
  // Agent やエクスプローラーは起動処理の後半で開き直されることがあるので、少し間をおいてもう一度
  setTimeout(claudeFirst, 800);
  setTimeout(claudeFirst, 4000);
}
function deactivate() {}
module.exports = { activate, deactivate };
