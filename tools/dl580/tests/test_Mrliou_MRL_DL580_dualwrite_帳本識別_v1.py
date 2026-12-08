"""source_ledger_id 三種寫法的實跑測試。

擁有者 2026-12-08 裁定「都做」→ 三種都做成可選，這個檔逐條驗證它們的行為
**與各自的代價**，尤其是 filename_sha256 那個會讓 idempotency 失效的後果 ——
寫成斷言而不是只寫在註解裡，免得日後有人誤用。

不需要 PostgreSQL，任何機器都跑得到（CI 兩個 OS 都會跑）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import Mrliou_MRL_DL580_metering_dualwrite_v1 as dw  # noqa: E402


@pytest.fixture
def ledger(tmp_path):
    path = tmp_path / "dl580" / "metering.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'{"n":1}\n')
    return path


# ---------------------------------------------------------------------------
# filename（預設）
# ---------------------------------------------------------------------------

def test_預設是filename(ledger):
    assert dw.Mrliou_MRL_ledger_id(ledger) == "metering.jsonl"
    assert dw.Mrliou_MRL_ledger_id(ledger, "filename") == "metering.jsonl"


def test_filename_append之後不變_idempotency成立(ledger):
    before = dw.Mrliou_MRL_ledger_id(ledger, "filename")
    with ledger.open("ab") as handle:
        handle.write(b'{"n":2}\n')
    assert dw.Mrliou_MRL_ledger_id(ledger, "filename") == before


def test_filename的代價_不同目錄同名檔會撞(tmp_path):
    """這是 filename 的已知代價，寫成斷言讓它可見。"""
    a = tmp_path / "x" / "metering.jsonl"
    b = tmp_path / "y" / "metering.jsonl"
    for path in (a, b):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    assert dw.Mrliou_MRL_ledger_id(a, "filename") == dw.Mrliou_MRL_ledger_id(
        b, "filename"
    )


# ---------------------------------------------------------------------------
# relpath
# ---------------------------------------------------------------------------

def test_relpath_給根目錄時是相對的POSIX路徑(ledger, tmp_path):
    got = dw.Mrliou_MRL_ledger_id(ledger, "relpath", ledger_root=tmp_path)
    assert got == "dl580/metering.jsonl", got
    assert "\\" not in got, "一律用 POSIX 斜線，Windows 上也一樣"


def test_relpath_不同目錄同名檔不會撞(tmp_path):
    a = tmp_path / "x" / "metering.jsonl"
    b = tmp_path / "y" / "metering.jsonl"
    for path in (a, b):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    ida = dw.Mrliou_MRL_ledger_id(a, "relpath", ledger_root=tmp_path)
    idb = dw.Mrliou_MRL_ledger_id(b, "relpath", ledger_root=tmp_path)
    assert ida != idb
    assert {ida, idb} == {"x/metering.jsonl", "y/metering.jsonl"}


def test_relpath_沒給根目錄要拋例外_不默默退回檔名(ledger, monkeypatch):
    monkeypatch.delenv(dw.LEDGER_ROOT_ENV, raising=False)
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        dw.Mrliou_MRL_ledger_id(ledger, "relpath")
    assert "需要帳本根目錄" in str(err.value)


def test_relpath_檔案不在根目錄底下要拋例外(ledger, tmp_path):
    outside = tmp_path.parent / "definitely-not-the-root"
    outside.mkdir(exist_ok=True)
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        dw.Mrliou_MRL_ledger_id(ledger, "relpath", ledger_root=outside)
    assert "不在給定的根目錄底下" in str(err.value)


def test_relpath_可以從環境變數讀根目錄(ledger, tmp_path, monkeypatch):
    monkeypatch.setenv(dw.LEDGER_ROOT_ENV, str(tmp_path))
    assert dw.Mrliou_MRL_ledger_id(ledger, "relpath") == "dl580/metering.jsonl"


# ---------------------------------------------------------------------------
# filename_sha256 —— 連同它的後果一起斷言
# ---------------------------------------------------------------------------

def test_filename_sha256_格式是檔名加雜湊前綴(ledger):
    got = dw.Mrliou_MRL_ledger_id(ledger, "filename_sha256")
    name, _, digest = got.partition("@")
    assert name == "metering.jsonl"
    assert len(digest) == dw.LEDGER_ID_HASH_CHARS
    assert all(c in "0123456789abcdef" for c in digest)


def test_filename_sha256_的後果_append之後id就變了_idempotency不成立(ledger):
    """**這是這個 strategy 的致命代價，刻意寫成斷言。**

    帳本是 append-only，所以每寫一筆整檔雜湊就變 → 這個 id 每寫一筆就不一樣
    → 對帳器每跑一次都會用新的 source_ledger_id 把整本帳重新插一遍
    （append-only，不會覆蓋，但會重複）。所以它不是預設，也不建議用。
    """
    before = dw.Mrliou_MRL_ledger_id(ledger, "filename_sha256")
    with ledger.open("ab") as handle:
        handle.write(b'{"n":2}\n')
    after = dw.Mrliou_MRL_ledger_id(ledger, "filename_sha256")
    assert before != after, (
        "如果這一條斷言哪天失敗了，表示雜湊不再隨內容變 —— "
        "那時要重新檢查這個 strategy 的說明是否還成立"
    )


def test_filename_sha256_同內容不同目錄仍然會撞(tmp_path):
    """它防的是內容不同，不是路徑不同 —— 同名又同內容照樣撞。"""
    a = tmp_path / "x" / "metering.jsonl"
    b = tmp_path / "y" / "metering.jsonl"
    for path in (a, b):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'{"same":1}\n')
    assert dw.Mrliou_MRL_ledger_id(a, "filename_sha256") == dw.Mrliou_MRL_ledger_id(
        b, "filename_sha256"
    )


# ---------------------------------------------------------------------------
# 挑選順序與錯誤輸入
# ---------------------------------------------------------------------------

def test_挑選順序_參數勝過環境變數(ledger, tmp_path, monkeypatch):
    monkeypatch.setenv(dw.LEDGER_ID_STRATEGY_ENV, "filename_sha256")
    monkeypatch.setenv(dw.LEDGER_ROOT_ENV, str(tmp_path))
    assert dw.Mrliou_MRL_ledger_id(ledger, "filename") == "metering.jsonl"


def test_挑選順序_沒有參數時用環境變數(ledger, tmp_path, monkeypatch):
    monkeypatch.setenv(dw.LEDGER_ID_STRATEGY_ENV, "relpath")
    monkeypatch.setenv(dw.LEDGER_ROOT_ENV, str(tmp_path))
    assert dw.Mrliou_MRL_ledger_id(ledger) == "dl580/metering.jsonl"


def test_挑選順序_兩者都沒有時用filename(ledger, monkeypatch):
    monkeypatch.delenv(dw.LEDGER_ID_STRATEGY_ENV, raising=False)
    assert dw.Mrliou_MRL_ledger_id(ledger) == "metering.jsonl"


def test_不認得的strategy要大聲失敗(ledger):
    with pytest.raises(dw.MrliouMRLDualWriteError) as err:
        dw.Mrliou_MRL_ledger_id(ledger, "whatever")
    assert "不認得的" in str(err.value)
    assert "filename" in str(err.value), "錯誤訊息要列出可用的選項"


def test_三種寫法都在LEDGER_ID_STRATEGIES裡(ledger, tmp_path):
    assert dw.LEDGER_ID_STRATEGIES == ("filename", "relpath", "filename_sha256")
    for strategy in dw.LEDGER_ID_STRATEGIES:
        got = dw.Mrliou_MRL_ledger_id(ledger, strategy, ledger_root=tmp_path)
        assert isinstance(got, str) and got, f"{strategy} 回傳空值"
