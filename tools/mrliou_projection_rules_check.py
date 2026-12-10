#!/usr/bin/env python3
"""擋住投影端規則檔與正本之間的漂移，**不連網**。

擁有者 2026-12-09：「請幫我補上規則檔，先查詢外部資料再詳細妥善的補齊。」

本倉庫是 `Mrliou` 組織持有的投影，`source_of_truth` 是
`dofaromg/mrliouword-system`。把規則本文抄進投影，就有「投影悄悄變成第二份
真相」的風險 —— `.mrliou/authority-lock.json` 的 invariant 寫明：

    Repository mirrors and organization projections cannot silently
    become source_of_truth.

所以抄過來的每一個檔，都把來源 commit、blob、行數、sha256 記進
`docs/governance/Mrliou_MRL_規則投影清單_v1.json`，由這支檢查逐檔核對。
清單裡的數字是由指令輸出產生的，不是手填的。

為什麼預設不連網：CI 與離線環境都要能跑，而且「抓不到正本」不該被誤判成
「規則沒漂移」。`--online` 另外去正本核對，網路不通時明寫無法核對並回 0，
不假裝通過，也不誤擋 CI。

退出碼：0 相符（或 --online 無法核對）；1 漂移或清單不齊。
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

MANIFEST_PATH = Path("docs/governance/Mrliou_MRL_規則投影清單_v1.json")
SOURCE_URL = "https://github.com/dofaromg/mrliouword-system.git"


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_body(text: bytes, begin: bytes, end: bytes) -> bytes:
    """取出兩個分隔標記之間的本文，連標記一起。

    用標記而不是行號：靠行號去猜，正本一改結構就悄悄失效；
    標記找不到就直接報錯，不會默默通過。和
    tools/mrliou_claude_sync.py 的 extract_body 同一個理由。
    """
    if begin not in text or end not in text:
        raise ValueError("找不到本文分隔標記")
    start = text.index(begin)
    stop = text.index(end) + len(end)
    if stop <= start:
        raise ValueError("本文分隔標記順序顛倒")
    return text[start:stop]


def check_one(entry: dict) -> tuple[bool, str]:
    """核對一個檔。回傳 (是否相符, 要印的那一行)。"""
    path = Path(entry["path"])
    mode = entry["mode"]
    if not path.exists():
        return False, f"✗ {path} 不存在"

    raw = path.read_bytes()
    if mode == "body_only":
        try:
            subject = read_body(
                raw,
                entry["body_markers"][0].encode("utf-8"),
                entry["body_markers"][1].encode("utf-8"),
            )
        except ValueError as exc:
            return False, f"✗ {path} {exc}"
        expected = entry["body_sha256"]
        label = "本文區塊"
    elif mode == "generated":
        subject, expected, label = raw, entry["expected_sha256"], "產生的 adapter"
    else:
        subject, expected, label = raw, entry["sha256"], "逐字"

    actual = sha256_of(subject)
    if actual == expected:
        return True, f"✓ {path}（{label}）"
    return False, (
        f"✗ {path}（{label}）與清單不符\n"
        f"    清單: {expected}\n"
        f"    實際: {actual}"
    )


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"{MANIFEST_PATH} 不存在")
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def run_offline(manifest: dict) -> int:
    src = manifest["source_of_truth"]
    print(f"正本 {src['repo']} @ {src['commit']}")
    print(f"清單 {MANIFEST_PATH}")
    print("")
    bad = 0
    for entry in manifest["files"]:
        ok, line = check_one(entry)
        print("  " + line)
        if not ok:
            bad += 1
    print("")
    total = len(manifest["files"])
    if bad:
        print(f"✗ {bad} / {total} 個檔與清單不符")
        print("  規則要改去正本改，然後把這裡同步過來並更新清單。")
        print("  投影端自行改規則不會變成規則（naming_authority: false）。")
        return 1
    print(f"✓ {total} / {total} 個檔與清單相符")
    return 0


def fetch_source_head() -> str:
    """匿名抓正本 main 的 head。失敗就拋例外，由呼叫端處理。"""
    subprocess.run(
        ["git", "fetch", "--no-tags", "--quiet", SOURCE_URL, "main"],
        check=True,
        capture_output=True,
        timeout=180,
    )
    out = subprocess.run(
        ["git", "rev-parse", "FETCH_HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


def blob_at(ref: str, path: str) -> str:
    out = subprocess.run(
        ["git", "rev-parse", f"{ref}:{path}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


def report_online(manifest: dict) -> None:
    """只報告，不改退出碼：抓不到正本不等於規則沒漂移。"""
    print("")
    print("--online：去正本核對")
    try:
        head = fetch_source_head()
    except Exception as exc:  # noqa: BLE001 - 連不上就是連不上
        print(f"  無法核對：抓不到正本（{type(exc).__name__}）")
        print("  這不代表沒有漂移，只代表這次沒查到。")
        return

    recorded = manifest["source_of_truth"]["commit"]
    moved = "已前進" if head != recorded else "未變"
    print(f"  正本 main {moved}：{head}")
    if head != recorded:
        print(f"  清單記的是 {recorded}")

    for entry in manifest["files"]:
        key = "source_blob" if "source_blob" in entry else "expected_blob"
        if key not in entry:
            continue
        try:
            now = blob_at("FETCH_HEAD", entry["path"])
        except subprocess.CalledProcessError:
            print(f"  {entry['path']}：正本上讀不到")
            continue
        same = "同" if now == entry[key] else "正本已改"
        print(f"  {entry['path']}：{same} {now}")


def main(argv: list[str]) -> int:
    online = "--online" in argv[1:]
    unknown = [a for a in argv[1:] if a != "--online"]
    if unknown:
        print(f"用法：{argv[0]} [--online]", file=sys.stderr)
        return 1

    try:
        manifest = load_manifest()
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"✗ 清單讀不到或不是合法 JSON：{exc}")
        return 1

    code = run_offline(manifest)
    if online:
        report_online(manifest)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv))
