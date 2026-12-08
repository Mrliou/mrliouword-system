"""Mrliou_MRL_DL580_metering_dualwrite_v1 的實跑測試。

不是 mock：連真的 PostgreSQL、寫真的 .jsonl、呼叫真的生產端函式。

跑法（容器內；DL580 上要自己重跑一次，沙盒結果不等於實機結果）：
    MRL_SYSTEMB_REPO_ROOT=<source_of_truth 倉庫根目錄> \
    MRL_DUALWRITE_TEST_SOCKDIR=<PostgreSQL unix socket 目錄> \
    MRL_DUALWRITE_TEST_PORT=55432 MRL_DUALWRITE_TEST_USER=mrl \
    python3 -m pytest tools/dl580/tests/ -v

**本測試不刪除任何東西**：不 DROP、不 DELETE、不 TRUNCATE
（append-only trigger 本來也會擋 DELETE/TRUNCATE）。
每個測試用自己獨一無二的 source_ledger_id 隔離，不互相干擾。
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import Mrliou_MRL_DL580_metering_dualwrite_v1 as dw  # noqa: E402

SOCKDIR = os.environ.get("MRL_DUALWRITE_TEST_SOCKDIR")
PORT = os.environ.get("MRL_DUALWRITE_TEST_PORT", "55432")
USER = os.environ.get("MRL_DUALWRITE_TEST_USER", "mrl")
DBNAME = os.environ.get("MRL_DUALWRITE_TEST_DB", "mrl_dualwrite_test")
DDL = (
    Path(__file__).resolve().parents[1]
    / "sql"
    / "Mrliou_MRL_SystemB_metering_ledger_v1.sql"
)

pytestmark = pytest.mark.skipif(
    not SOCKDIR, reason="沒有設 MRL_DUALWRITE_TEST_SOCKDIR，跳過（不假裝通過）"
)


def _dsn(db: str) -> str:
    return f"host={SOCKDIR} port={PORT} user={USER} dbname={db}"


@pytest.fixture(scope="session")
def pgconn():
    """連上測試資料庫並套用 DDL。**新建**，不刪任何既有物件。"""
    import psycopg

    with psycopg.connect(_dsn("postgres"), autocommit=True) as admin:
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DBNAME,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{DBNAME}"')
    conn = psycopg.connect(_dsn(DBNAME))
    with conn.cursor() as cur:
        cur.execute(DDL.read_text(encoding="utf-8"))
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def metering():
    return dw.Mrliou_MRL_load_production_metering()


@pytest.fixture
def ledger(tmp_path):
    return tmp_path / "usage.jsonl"


def _ledger_id() -> str:
    return "test-" + uuid.uuid4().hex[:12]


def _rows(conn, ledger_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT source_line_no, source_line_sha256, raw_line_bytes, raw_line,"
            " qty::text, grantee, environment"
            " FROM mrl_systemb.metering_ledger WHERE source_ledger_id = %s"
            " ORDER BY source_line_no",
            (ledger_id,),
        )
        return cur.fetchall()


# ---------------------------------------------------------------- 1
def test_正常雙寫一筆_兩邊都有且位元組相同(pgconn, metering, ledger):
    lid = _ledger_id()
    out = dw.Mrliou_MRL_dualwrite_record_usage(
        ledger, "acme", "particle_sdk", "sdk_call", 3, "sandbox",
        conn=pgconn, source_ledger_id=lid, metering=metering,
    )
    assert out["mirrored"] is True
    assert out["mirror_error"] is None
    assert out["source_line_no"] == 1  # 第一行的 1-based 位置

    file_bytes = ledger.read_bytes()
    assert file_bytes.endswith(b"\n")
    line = file_bytes.rstrip(b"\n")

    rows = _rows(pgconn, lid)
    assert len(rows) == 1
    line_no, digest, raw_bytes, raw_json, qty, grantee, env = rows[0]
    assert bytes(raw_bytes) == line           # 逐位元組相同
    assert line_no == 1
    assert qty == "3"
    assert grantee == "acme"
    assert env == "sandbox"
    import hashlib
    assert digest == hashlib.sha256(line).hexdigest()


# ---------------------------------------------------------------- 2
def test_同秒同內容兩筆_兩邊都是兩筆(pgconn, metering, ledger):
    """Codex 那條 finding 的端到端回歸：位元組相同的兩行不得被合成一筆。"""
    lid = _ledger_id()
    outs = [
        dw.Mrliou_MRL_dualwrite_record_usage(
            ledger, "acme", "particle_sdk", "sdk_call", 1, "sandbox",
            conn=pgconn, source_ledger_id=lid, metering=metering,
        )
        for _ in range(2)
    ]
    file_lines = [ln for ln in ledger.read_bytes().split(b"\n") if ln]
    assert len(file_lines) == 2

    same_second = outs[0]["record"]["recorded_at"] == outs[1]["record"]["recorded_at"]
    if same_second:
        assert file_lines[0] == file_lines[1], "同秒同內容應產生位元組相同的兩行"

    rows = _rows(pgconn, lid)
    assert len(rows) == 2, "位元組相同的兩行必須各自存在，否則就是少記一筆帳"
    assert rows[0][0] != rows[1][0], "位置必須不同"
    if same_second:
        assert rows[0][1] == rows[1][1], "雜湊相同但仍是兩筆"


# ---------------------------------------------------------------- 3
@pytest.mark.parametrize(
    "kwargs",
    [
        {"qty": -1},
        {"qty": float("nan")},
        {"qty": float("inf")},
        {"qty": True},
        {"grantee": "   "},
        {"environment": ""},
        {"unit": "no_such_unit"},
    ],
)
def test_生產端驗證失敗_兩邊都沒有新資料(pgconn, metering, ledger, kwargs):
    lid = _ledger_id()
    call = dict(
        grantee="acme", axis="particle_sdk", unit="sdk_call",
        qty=1, environment="sandbox",
    )
    call.update(kwargs)
    with pytest.raises(Exception):
        dw.Mrliou_MRL_dualwrite_record_usage(
            ledger, call["grantee"], call["axis"], call["unit"],
            call["qty"], call["environment"],
            conn=pgconn, source_ledger_id=lid, metering=metering,
        )
    assert not ledger.exists() or ledger.read_bytes() == b""
    assert _rows(pgconn, lid) == []


# ---------------------------------------------------------------- 4 / 5
class _BrokenConn:
    """假裝資料庫掛了。cursor() 一被呼叫就炸。"""

    def cursor(self):
        raise RuntimeError("connection is closed (模擬資料庫不可用)")

    def rollback(self):
        raise RuntimeError("connection is closed")

    def commit(self):
        raise RuntimeError("connection is closed")


def test_資料庫不可用_strict_False_不拋且jsonl已寫(metering, ledger):
    out = dw.Mrliou_MRL_dualwrite_record_usage(
        ledger, "acme", "particle_sdk", "sdk_call", 5, "sandbox",
        conn=_BrokenConn(), source_ledger_id=_ledger_id(),
        strict=False, metering=metering,
    )
    assert out["mirrored"] is False
    assert "connection is closed" in out["mirror_error"]
    assert len([ln for ln in ledger.read_bytes().split(b"\n") if ln]) == 1


def test_資料庫不可用_strict_True_拋例外但jsonl已經寫進去了(metering, ledger):
    """證明十一-0：append-only 無法回滾，例外不代表沒記到用量。"""
    with pytest.raises(dw.MrliouMRLDualWriteError):
        dw.Mrliou_MRL_dualwrite_record_usage(
            ledger, "acme", "particle_sdk", "sdk_call", 7, "sandbox",
            conn=_BrokenConn(), source_ledger_id=_ledger_id(),
            strict=True, metering=metering,
        )
    lines = [ln for ln in ledger.read_bytes().split(b"\n") if ln]
    assert len(lines) == 1, "拋了例外，但 .jsonl 那一筆確實已經在裡面"
    assert json.loads(lines[0])["qty"] == 7


# ---------------------------------------------------------------- 6
def test_對帳器補上缺口且可重複跑(pgconn, metering, ledger):
    lid = _ledger_id()
    dw.Mrliou_MRL_dualwrite_record_usage(
        ledger, "acme", "particle_sdk", "sdk_call", 1, "sandbox",
        conn=_BrokenConn(), source_ledger_id=lid, strict=False, metering=metering,
    )
    assert _rows(pgconn, lid) == [], "鏡像本來就該是空的"

    first = dw.Mrliou_MRL_reconcile(pgconn, ledger, lid)
    assert first["scanned"] == 1
    assert first["inserted"] == 1
    assert first["malformed"] == 0
    assert len(_rows(pgconn, lid)) == 1

    second = dw.Mrliou_MRL_reconcile(pgconn, ledger, lid)
    assert second["inserted"] == 0, "第二次不得重複插入"
    assert second["already"] == 1
    assert len(_rows(pgconn, lid)) == 1, "idempotent"


# ---------------------------------------------------------------- 7
def test_檔尾缺換行_位置仍然精確(pgconn, metering, ledger):
    """模擬上一次寫入中斷留下的半行：生產端會先補分隔符。"""
    ledger.write_bytes(b'{"half":')          # 沒有結尾換行
    size_before = ledger.stat().st_size
    lid = _ledger_id()
    out = dw.Mrliou_MRL_dualwrite_record_usage(
        ledger, "acme", "particle_sdk", "sdk_call", 2, "sandbox",
        conn=pgconn, source_ledger_id=lid, metering=metering,
    )
    assert out["mirrored"] is True
    # 補了一個分隔換行，所以位置是 size_before + 1（1-based）+ 1
    assert out["source_line_no"] == size_before + 2
    rows = _rows(pgconn, lid)
    assert len(rows) == 1
    data = ledger.read_bytes()
    offset = out["source_line_no"] - 1
    assert data[offset:offset + len(bytes(rows[0][2]))] == bytes(rows[0][2])


# ---------------------------------------------------------------- 8
def test_繞過包裝層直接寫_對帳器仍能補上(pgconn, metering, ledger):
    lid = _ledger_id()
    metering.Mrliou_MRL_record_usage(
        ledger, "acme", "particle_sdk", "sdk_call", 4, "sandbox", None
    )
    assert _rows(pgconn, lid) == []
    stats = dw.Mrliou_MRL_reconcile(pgconn, ledger, lid)
    assert stats["inserted"] == 1
    assert len(_rows(pgconn, lid)) == 1


# ---------------------------------------------------------------- 9
def test_壞行進malformed表(pgconn, ledger):
    lid = _ledger_id()
    ledger.write_bytes(b'{"truncated"\n')
    stats = dw.Mrliou_MRL_reconcile(pgconn, ledger, lid)
    assert stats["scanned"] == 1
    assert stats["malformed"] == 1
    assert stats["inserted"] == 0
    with pgconn.cursor() as cur:
        cur.execute(
            "SELECT raw_bytes, detail FROM mrl_systemb.metering_ledger_malformed"
            " WHERE source_ledger_id = %s",
            (lid,),
        )
        rows = cur.fetchall()
    assert len(rows) == 1
    assert bytes(rows[0][0]) == b'{"truncated"'


# ---------------------------------------------------------------- 10
def test_pg8000_同一份SQL也能跑_證明驅動無關(metering, ledger):
    """驅動無關不是宣稱：這一項用 pg8000 實跑同一份 SQL。"""
    pg8000 = pytest.importorskip("pg8000.dbapi")
    conn = dw.Mrliou_MRL_connect(
        connect_fn=lambda: pg8000.connect(
            user=USER, database=DBNAME, unix_sock=f"{SOCKDIR}/.s.PGSQL.{PORT}"
        )
    )
    try:
        lid = _ledger_id()
        out = dw.Mrliou_MRL_dualwrite_record_usage(
            ledger, "acme", "corpus_license", "seat_year", 12, "sandbox",
            conn=conn, source_ledger_id=lid, metering=metering,
        )
        assert out["mirrored"] is True, out["mirror_error"]
        with dw._Mrliou_MRL_cursor(conn) as cur:
            cur.execute(
                "SELECT qty::text, source_line_no FROM mrl_systemb.metering_ledger"
                " WHERE source_ledger_id = %s",
                (lid,),
            )
            rows = cur.fetchall()
        # 實測：pg8000 回 tuple-of-list，psycopg 回 list-of-tuple。
        # 容器型別不同不是缺陷，但呼叫端不該依賴它 —— 這裡正規化後比對。
        assert [list(r) for r in rows] == [["12", out["source_line_no"]]]
    finally:
        conn.close()
