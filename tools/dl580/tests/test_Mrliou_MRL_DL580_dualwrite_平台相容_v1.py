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

import os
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


# ---------------------------------------------------------------------------
# A. 用假 msvcrt 跑完 Windows 那條分支的控制流
#
# **誠實標註**：stub 證明的是「我這條分支的控制流對」，
# **不是** msvcrt 本身的行為。真正的 msvcrt 由 CI 的 windows-latest runner 執行
# （.github/workflows/mrl-dl580-tools-ci.yml）。
# ---------------------------------------------------------------------------

class _FakeMsvcrt:
    """照 msvcrt 的文件語意做的最小替身。

    LK_NBLCK 非阻塞：拿不到鎖就丟 OSError（真的 msvcrt 就是這樣）。
    fail_times 控制「前幾次拿不到」，用來驗重試。
    """

    LK_NBLCK = 1
    LK_UNLCK = 0

    def __init__(self, fail_times: int = 0):
        self.fail_times = fail_times
        self.calls: list = []
        self.locked = False

    def locking(self, fd, mode, nbytes):
        self.calls.append((mode, nbytes, os.lseek(fd, 0, os.SEEK_CUR)))
        if mode == self.LK_UNLCK:
            self.locked = False
            return
        if self.fail_times > 0:
            self.fail_times -= 1
            raise OSError(36, "Resource deadlock avoided")
        self.locked = True


def test_假msvcrt_先失敗幾次會重試然後成功(tmp_path, monkeypatch):
    fake = _FakeMsvcrt(fail_times=3)
    monkeypatch.setattr(dw, "fcntl", None)
    monkeypatch.setattr(dw, "msvcrt", fake)
    monkeypatch.setattr(dw, "WINDOWS_LOCK_RETRY_SECONDS", 0.0)
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    with dw._Mrliou_MRL_ledger_lock(ledger):
        assert fake.locked is True
    assert fake.locked is False, "離開 context 要解鎖"
    lock_modes = [c[0] for c in fake.calls]
    assert lock_modes.count(_FakeMsvcrt.LK_NBLCK) == 4, "3 次失敗 + 1 次成功"
    assert lock_modes[-1] == _FakeMsvcrt.LK_UNLCK


def test_假msvcrt_每次都鎖在位移0的1個位元組(tmp_path, monkeypatch):
    """msvcrt.locking 鎖的是「從目前檔案位置起 n 個位元組」，所以每次都要先 seek 0。"""
    fake = _FakeMsvcrt()
    monkeypatch.setattr(dw, "fcntl", None)
    monkeypatch.setattr(dw, "msvcrt", fake)
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    with dw._Mrliou_MRL_ledger_lock(ledger):
        pass
    for mode, nbytes, pos in fake.calls:
        assert nbytes == 1, f"應該只鎖 1 個位元組，拿到 {nbytes}"
        assert pos == 0, f"鎖之前應該 seek 到 0，拿到 {pos}"


def test_假msvcrt_一直鎖不到會超時並說清楚jsonl還沒寫(tmp_path, monkeypatch):
    fake = _FakeMsvcrt(fail_times=10**9)
    monkeypatch.setattr(dw, "fcntl", None)
    monkeypatch.setattr(dw, "msvcrt", fake)
    monkeypatch.setattr(dw, "WINDOWS_LOCK_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(dw, "WINDOWS_LOCK_RETRY_SECONDS", 0.0)
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        with dw._Mrliou_MRL_ledger_lock(ledger):
            pass
    message = str(err.value)
    assert "等不到帳本鎖" in message
    # 這句很重要：超時發生在呼叫生產端**之前**，所以 .jsonl 真的還沒被寫
    assert "還沒有寫進 .jsonl" in message


# ---------------------------------------------------------------------------
# B. 用本平台**真實**的文字模式換行跑完整條路
#
# 這一組刻意不寫死換行是幾個位元組 —— 讓平台自己決定。
# 在 CI 的 windows-latest 上它就是 CRLF 的端到端驗證。
# ---------------------------------------------------------------------------

def _Mrliou_MRL_needs_newline_separator(path: Path) -> bool:
    """與生產端 Mrliou_MRL_Metering_v1 的同名私有函式同語意。"""
    if not path.exists() or path.stat().st_size == 0:
        return False
    with path.open("rb") as handle:
        handle.seek(-1, os.SEEK_END)
        return handle.read(1) not in (b"\n",)


def _mimic_production_append(path: Path, record_text: str) -> int:
    """逐字模仿生產端 Mrliou_MRL_record_usage 的寫法，回傳寫之前的檔案大小。

    關鍵是 `path.open("a", encoding="utf-8")` —— **文字模式、預設 newline**。
    Windows 上 Python 會把 "\\n" 譯成 os.linesep；這裡刻意不干涉它。
    """
    size_before = path.stat().st_size if path.exists() else 0
    needs_separator = _Mrliou_MRL_needs_newline_separator(path)
    with path.open("a", encoding="utf-8") as handle:
        if needs_separator:
            handle.write("\n")
        handle.write(record_text + "\n")
    return size_before


def test_本平台文字模式的換行寬度是實測的不是假設的(tmp_path):
    """把 P2 的前提變成看得見的事實：這個平台的文字模式換行是幾個位元組。"""
    probe = tmp_path / "probe.txt"
    with probe.open("a", encoding="utf-8") as handle:
        handle.write("x\n")
    newline_width = probe.stat().st_size - 1
    assert newline_width == len(os.linesep.encode("utf-8")), (
        f"本平台文字模式換行 {newline_width} 位元組，"
        f"os.linesep 是 {os.linesep!r}（{len(os.linesep.encode())} 位元組）"
    )
    assert newline_width in (1, 2), f"沒見過的換行寬度：{newline_width}"


def test_真實文字模式寫入_位置精確_無分隔符(tmp_path):
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    text = '{"meter":"Mrliou_MRL_Metering_v1","qty":1}'
    line_bytes = text.encode("utf-8")
    size_before = _mimic_production_append(ledger, text)
    position = dw.Mrliou_MRL_line_position(ledger, size_before, line_bytes)
    with ledger.open("rb") as handle:
        handle.seek(position - 1)
        assert handle.read(len(line_bytes)) == line_bytes


def test_真實文字模式寫入_位置精確_檔尾缺換行要補分隔符(tmp_path):
    """這一條在 Windows 上同時吃到「分隔符 2 位元組 + 結尾換行 2 位元組」。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b'{"old":1}')  # 檔尾刻意沒有換行
    text = '{"meter":"Mrliou_MRL_Metering_v1","qty":2}'
    line_bytes = text.encode("utf-8")
    size_before = _mimic_production_append(ledger, text)
    position = dw.Mrliou_MRL_line_position(ledger, size_before, line_bytes)
    with ledger.open("rb") as handle:
        handle.seek(position - 1)
        assert handle.read(len(line_bytes)) == line_bytes


def test_真實文字模式連寫三筆_每一筆的位置都對得上(tmp_path):
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    positions = []
    for i in range(3):
        text = '{"meter":"Mrliou_MRL_Metering_v1","qty":%d}' % i
        line_bytes = text.encode("utf-8")
        size_before = _mimic_production_append(ledger, text)
        positions.append(
            (dw.Mrliou_MRL_line_position(ledger, size_before, line_bytes), line_bytes)
        )
    for position, line_bytes in positions:
        with ledger.open("rb") as handle:
            handle.seek(position - 1)
            assert handle.read(len(line_bytes)) == line_bytes
    assert len({p for p, _ in positions}) == 3, "三筆要有三個不同的位置"


def test_真實文字模式寫入_對帳器掃出來的與雙寫端算的一致(tmp_path):
    """端到端：同一個檔案，位置與位元組兩邊必須對得上（Windows 上就是 CRLF 的驗證）。"""
    ledger = tmp_path / "m.jsonl"
    ledger.write_bytes(b"")
    expected = []
    for i in range(3):
        text = '{"meter":"Mrliou_MRL_Metering_v1","qty":%d}' % i
        line_bytes = text.encode("utf-8")
        size_before = _mimic_production_append(ledger, text)
        expected.append(
            (dw.Mrliou_MRL_line_position(ledger, size_before, line_bytes), line_bytes)
        )
    assert list(dw.Mrliou_MRL_scan_ledger(ledger)) == expected


# ---------------------------------------------------------------------------
# 帳本還不存在時的首寫（Codex P2，2026-12-08 實測成立）
#
# 原缺陷：Mrliou_MRL_ledger_id 的 "filename_sha256" 分支無條件 path.read_bytes()，
# 而 Mrliou_MRL_dualwrite_record_usage 在呼叫生產端寫入**之前**就要算這個 id
# → 新帳本的第一筆用量以 FileNotFoundError 收場，**什麼都沒記到**。
# 先前新增的三個 strategy 測試都預先建好帳本，所以漏掉這條路（Codex 指出的也是這點）。
#
# 這組測試刻意**不預先建立帳本**。不需要 PostgreSQL、不需要源頭倉庫：
# 用 metering= 注入一個照 _mimic_production_append 寫檔的假生產端，conn=None。
# ---------------------------------------------------------------------------
EMPTY_SHA256_PREFIX = "e3b0c44298fc1c14"  # = sha256(b"").hexdigest()[:16]


class _FakeProduction:
    """假生產端：寫法與 _mimic_production_append 完全一樣，回傳 record。

    刻意不複製生產端的驗證邏輯 —— 這組測試要驗的是「帳本不存在時不會崩」，
    不是驗證規則；驗證規則由需要源頭倉庫的那個測試檔負責。
    """

    def Mrliou_MRL_record_usage(
        self, path, grantee, axis, unit, qty, environment, note=None
    ):
        import json

        record = {
            "meter": "Mrliou_MRL_Metering_v1",
            "grantee": grantee,
            "axis": axis,
            "unit": unit,
            "qty": qty,
            "environment": environment,
            "note": note,
        }
        text = json.dumps(record, ensure_ascii=False, allow_nan=False)
        _mimic_production_append(Path(path), text)
        return record


def test_帳本不存在時_三種strategy都不拋例外(tmp_path):
    """回歸：修好之前，filename_sha256 這一行會 FileNotFoundError。"""
    ledger = tmp_path / "metering.jsonl"
    assert not ledger.exists()
    assert dw.Mrliou_MRL_ledger_id(ledger, "filename") == "metering.jsonl"
    assert (
        dw.Mrliou_MRL_ledger_id(ledger, "relpath", ledger_root=tmp_path)
        == "metering.jsonl"
    )
    assert dw.Mrliou_MRL_ledger_id(ledger, "filename_sha256") == (
        f"metering.jsonl@{EMPTY_SHA256_PREFIX}"
    )


def test_帳本不存在時_filename_sha256_是空位元組的摘要(tmp_path):
    """空檔與不存在的檔必須給同一個 id —— 「不存在」就是「空帳本」。"""
    missing = tmp_path / "missing.jsonl"
    empty = tmp_path / "missing2.jsonl"
    empty.write_bytes(b"")
    assert dw.Mrliou_MRL_ledger_id(missing, "filename_sha256").split("@")[1] == (
        dw.Mrliou_MRL_ledger_id(empty, "filename_sha256").split("@")[1]
    )


@pytest.mark.parametrize("strategy", ["filename", "relpath", "filename_sha256"])
def test_首寫_帳本不預先建立_三種strategy都寫得進去(tmp_path, strategy):
    """端到端首寫：不拋例外、帳本出現、恰好一行、位置是 1。"""
    ledger = tmp_path / "metering.jsonl"
    assert not ledger.exists()

    result = dw.Mrliou_MRL_dualwrite_record_usage(
        ledger,
        "mrliou",
        "sdk_call",
        "call",
        1,
        "dl580",
        None,
        conn=None,
        strict=False,
        ledger_id_strategy=strategy,
        ledger_root=tmp_path,
        metering=_FakeProduction(),
    )

    assert ledger.exists(), "首寫之後帳本必須存在"
    assert result["source_line_no"] == 1, "第一行的位置必須是 1（位移 0 + 1）"
    assert result["mirrored"] is False  # conn=None
    assert result["mirror_error"] == "no connection given"
    assert len(list(dw.Mrliou_MRL_scan_ledger(ledger))) == 1, "必須恰好一行"

    if strategy == "filename_sha256":
        # 首寫時算的是「寫入前」的內容 = 空 → 空摘要。
        assert result["source_ledger_id"] == f"metering.jsonl@{EMPTY_SHA256_PREFIX}"
    else:
        assert result["source_ledger_id"] == "metering.jsonl"


def test_首寫之後_filename_sha256的id就變了_idempotency仍然不成立(tmp_path):
    """修掉崩不等於修好 idempotency —— 把這件事繼續明確斷言出來。"""
    ledger = tmp_path / "metering.jsonl"
    before = dw.Mrliou_MRL_ledger_id(ledger, "filename_sha256")
    dw.Mrliou_MRL_dualwrite_record_usage(
        ledger,
        "mrliou",
        "sdk_call",
        "call",
        1,
        "dl580",
        None,
        conn=None,
        strict=False,
        ledger_id_strategy="filename_sha256",
        metering=_FakeProduction(),
    )
    after = dw.Mrliou_MRL_ledger_id(ledger, "filename_sha256")
    assert before != after, "append 之後整檔雜湊必須變 —— 這正是它不該當預設的理由"
