"""跨平台相容的實跑測試：Windows 換行與鎖後端。

為什麼單獨一個檔：這些是**純位元組邏輯**，不需要 PostgreSQL，
所以不吃另一個測試檔的 skipif(SOCKDIR)，在任何機器上都跑得到。

來源：Codex 在 PR #31 留的 P1／P2 finding，兩條實測成立。
根因同一個 —— 我寫的是 Unix-only 的程式，而 DL580 的 platform 是 win32
（我自己寫的 docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md 第 114 行）。

**誠實標註**：這裡能實跑的是「換行是幾個位元組」那一類問題 ——
把 Windows 文字模式的 "\r\n" 直接寫進檔案來重現，在 Linux 上也成立。
**msvcrt 的鎖在本容器無法執行**，沒有被實跑過，必須在 DL580 實機上驗證。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import Mrliou_MRL_DL580_metering_dualwrite_v1 as dw  # noqa: E402

LINE = b'{"meter":"Mrliou_MRL_Metering_v1","qty":12,"grantee":"acme"}'


def _append(path: Path, payload: bytes) -> int:
    """append 一段位元組，回傳 append 之前的檔案大小。"""
    size_before = path.stat().st_size if path.exists() else 0
    with path.open("ab") as handle:
        handle.write(payload)
    return size_before


# ---------------------------------------------------------------------------
# 位置計算：不可以假設結尾換行是 1 個位元組
# ---------------------------------------------------------------------------

def test_LF_換行_無分隔符_位置精確(tmp_path):
    """POSIX 的情況（對照組）。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b'{"old":1}\n')
    size_before = _append(ledger, LINE + b"\n")
    assert dw.Mrliou_MRL_line_position(ledger, size_before, LINE) == size_before + 1


def test_CRLF_換行_無分隔符_位置精確(tmp_path):
    """Windows 文字模式：`path.open("a")` 把 "\\n" 譯成 "\\r\\n"。

    這就是 Codex P2 那條。舊算法在這裡會把多出來的 "\\r" 誤認成
    「前面補了一個分隔符」，offset 偏 1 個位元組，然後比對失敗拋例外。
    """
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b'{"old":1}\r\n')
    size_before = _append(ledger, LINE + b"\r\n")
    position = dw.Mrliou_MRL_line_position(ledger, size_before, LINE)
    assert position == size_before + 1
    # 再逐位元組確認這個位置真的是那一行的開頭（1-based → 位移要減 1）
    with ledger.open("rb") as handle:
        handle.seek(position - 1)
        assert handle.read(len(LINE)) == LINE


def test_CRLF_換行_有分隔符_位置精確(tmp_path):
    """檔尾缺換行 → 生產端先補分隔符；Windows 上那個分隔符也是 2 個位元組。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b'{"old":1}')  # 檔尾刻意沒有換行
    size_before = _append(ledger, b"\r\n" + LINE + b"\r\n")
    position = dw.Mrliou_MRL_line_position(ledger, size_before, LINE)
    assert position == size_before + 2 + 1
    with ledger.open("rb") as handle:
        handle.seek(position - 1)
        assert handle.read(len(LINE)) == LINE


def test_LF_換行_有分隔符_位置精確(tmp_path):
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b'{"old":1}')
    size_before = _append(ledger, b"\n" + LINE + b"\n")
    assert dw.Mrliou_MRL_line_position(ledger, size_before, LINE) == size_before + 2


def test_空檔第一筆_CRLF_位置是1(tmp_path):
    """第一行的位移是 0 → 位置 1，剛好讓 schema 的 CHECK (>= 1) 正確。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    size_before = _append(ledger, LINE + b"\r\n")
    assert dw.Mrliou_MRL_line_position(ledger, size_before, LINE) == 1


def test_別人繞過鎖同時插進來_大聲失敗(tmp_path):
    """區段裡多了不是換行的位元組 → 寧可拋例外，不鏡像算不準的位置。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    size_before = _append(ledger, b'{"other":1}\r\n' + LINE + b"\r\n")
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        dw.Mrliou_MRL_line_position(ledger, size_before, LINE)
    assert "繞過" in str(err.value)


def test_區段比那一行還短_大聲失敗(tmp_path):
    """最先擋的是這一道：長出來的位元組比我們那一行還短。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    size_before = _append(ledger, b'{"short":1}\r\n')
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        dw.Mrliou_MRL_line_position(ledger, size_before, LINE)
    assert "比我們那一行還短" in str(err.value)


def test_區段夠長但找不到那一行_大聲失敗(tmp_path):
    """長度過關、內容不是我們寫的那一行 → 擋在 find 這一道。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    other = b'{"meter":"something_else_entirely","padding":"' + b"x" * len(LINE) + b'"}'
    assert len(other) > len(LINE)
    size_before = _append(ledger, other + b"\r\n")
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        dw.Mrliou_MRL_line_position(ledger, size_before, LINE)
    assert "找不到" in str(err.value)


# ---------------------------------------------------------------------------
# 對帳器的掃描：CRLF 檔不可以在位元組尾端留 "\r"
# ---------------------------------------------------------------------------

def test_scan_ledger_CRLF_位置與位元組都正確(tmp_path):
    """這一條 Codex 沒抓到，是查 P1／P2 的時候自己查到的同根因問題。

    留著 "\\r" 的話，對帳器存進 raw_line_bytes 與 sha256 的位元組
    會跟雙寫端存的**不一樣**（雙寫端存的是不含任何換行的那一行）。
    """
    ledger = tmp_path / "m.jsonl"
    a, b = b'{"n":1}', b'{"n":2}'
    ledger.write_bytes(a + b"\r\n" + b + b"\r\n")
    got = list(dw.Mrliou_MRL_scan_ledger(ledger))
    assert got == [(1, a), (len(a) + 2 + 1, b)]
    assert all(b"\r" not in line for _, line in got)


def test_scan_ledger_LF_仍然正確(tmp_path):
    ledger = tmp_path / "m.jsonl"
    a, b = b'{"n":1}', b'{"n":2}'
    ledger.write_bytes(a + b"\n" + b + b"\n")
    assert list(dw.Mrliou_MRL_scan_ledger(ledger)) == [(1, a), (len(a) + 1 + 1, b)]


def test_scan_ledger_CRLF_檔尾缺換行(tmp_path):
    ledger = tmp_path / "m.jsonl"
    a, b = b'{"n":1}', b'{"n":2}'
    ledger.write_bytes(a + b"\r\n" + b)  # 最後一行沒有換行
    assert list(dw.Mrliou_MRL_scan_ledger(ledger)) == [(1, a), (len(a) + 2 + 1, b)]


# ---------------------------------------------------------------------------
# 鎖後端
# ---------------------------------------------------------------------------

def test_本平台選到的後端可以實際上鎖與解鎖(tmp_path):
    """本容器是 Linux，所以這裡實跑到的是 fcntl 那一條。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    with dw._Mrliou_MRL_ledger_lock(ledger):
        pass
    lock_file = ledger.with_name(ledger.name + dw.LOCK_SUFFIX)
    assert lock_file.exists(), "lock 檔要留著不刪（擁有者規則：能不刪就不刪）"
    # 解鎖後要能再鎖一次
    with dw._Mrliou_MRL_ledger_lock(ledger):
        pass


def test_模組沒有無條件import_fcntl(tmp_path):
    """P1 的回歸：fcntl 必須是可選匯入，否則在 win32 上 import 就炸。"""
    source = (
        Path(dw.__file__).read_text(encoding="utf-8")
        if dw.__file__
        else ""
    )
    assert "\nimport fcntl\n" not in source, "fcntl 不可以是無條件 import"
    assert "try:  # POSIX" in source
    assert "try:  # Windows" in source


def test_兩個鎖後端都沒有_大聲失敗而不是硬寫(tmp_path, monkeypatch):
    """沒有鎖就算不出正確位置 —— 寧可拋例外。"""
    monkeypatch.setattr(dw, "fcntl", None)
    monkeypatch.setattr(dw, "msvcrt", None)
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        with dw._Mrliou_MRL_ledger_lock(ledger):
            pass
    assert "無法取得帳本鎖" in str(err.value)
