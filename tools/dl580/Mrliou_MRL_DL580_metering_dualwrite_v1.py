"""Mrliou MRL SystemB — DL580 計量雙寫（擁有者 2026-12-08 裁定：C）v1

origin_signature: MrLiouWord

這個模組把 `.jsonl` 帳本的每一筆寫入，同時鏡像進 DL580 的 PostgreSQL
（schema 見 tools/dl580/sql/Mrliou_MRL_SystemB_metering_ledger_v1.sql）。

================================================================================
先講清楚：**對稱的「雙寫」在這個結構上做不到**
================================================================================
生產端 `Mrliou_MRL_record_usage` 是 `path.open("a")` append 一行就回傳，
而 `.jsonl` 是 append-only（LAW-2 由檔案層保證）—— **寫下去無法回滾**。
所以「兩邊都成功、否則都不寫」不可能實作。本模組實作的 C 是：

    .jsonl 先寫（它是 LAW-2 保護的那一份）
    → Postgres 緊接著寫（同一個呼叫內，不是事後批次）
    → 兩邊分歧時 **.jsonl 為準**
    → Postgres 漏掉的由 Mrliou_MRL_reconcile 補上

這仍是雙寫（兩邊都在正常路徑上即時寫），但**不是**兩階段提交。
不把它寫成是。`strict` 參數決定 Postgres 失敗時要不要讓呼叫端收到例外。

================================================================================
本模組絕對不做的事
================================================================================
* **不發任何 DDL。** 表不存在就拋例外。
  理由：registry/patterns/mrl_MRL_SystemB_CommerceLayer_v1.0.yaml 的
  deployment_boundary 明文寫「不建立或變更資料庫表（LAW-1 不動）」。
  DDL 由人在 DL580 上手動套用。
* **不改、不複製生產端的驗證邏輯。** 全部走 `Mrliou_MRL_record_usage`：
  它拒絕的（qty 負數／NaN／Infinity／非數字／空 grantee／未知單位／
  缺 environment），這裡一樣拒絕，而且是**同一份程式**拒絕的，不會走偏。
  它失敗 → 兩邊都沒有新資料。
* **不在倉庫內放任何憑證。**

給呼叫端的一個實測注意事項：兩個驅動的「查詢結果列」容器型別不同 ——
psycopg 3 回 list-of-tuple，pg8000 1.31.8 回 tuple-of-list；
且 pg8000 的 Cursor **不支援 context manager**（psycopg 支援）。
本模組只用 rowcount 與自己包的 _Mrliou_MRL_cursor，不依賴這兩點；
自己寫查詢的人要注意，不要讓程式綁在某一個驅動的回傳型別上。
"""

from __future__ import annotations

import fcntl
import hashlib
import importlib
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

ORIGIN_SIGNATURE = "MrLiouWord"

# 生產端模組的 import 路徑。
PRODUCTION_MODULE = "modules.MRL_SystemB_CommerceLayer.Mrliou_MRL_Metering_v1"

# 倉庫根目錄。不在 sys.path 上時用這個環境變數指過去。
# 為什麼是「根目錄」而不是「那個 .py 的路徑」：實測單檔載入會失敗 ——
# Mrliou_MRL_Metering_v1 相對 import 同套件的 Mrliou_MRL_License_v1，
# 後者又相對 import SystemA 的 Mrliou_MRL_Identity_v1 與 Mrliou_MRL_Provenance_v1。
# 整個套件要一起在 sys.path 上才 import 得起來。
PRODUCTION_ROOT_ENV = "MRL_SYSTEMB_REPO_ROOT"

LOCK_SUFFIX = ".mrl-dualwrite.lock"
DSN_ENV = "MRL_SYSTEMB_PG_DSN"


class MrliouMRLDualWriteError(RuntimeError):
    """雙寫層自己的錯誤。生產端的錯誤型別一律原樣往上拋，不包裝。"""


# ---------------------------------------------------------------------------
# 生產端模組：載入它，而不是重寫它
# ---------------------------------------------------------------------------
def Mrliou_MRL_load_production_metering() -> Any:
    """載入 SystemB 的 Mrliou_MRL_Metering_v1。載不到就大聲失敗。

    刻意不提供任何「替代實作」：計量的驗證規則只有一份，
    在 modules/MRL_SystemB_CommerceLayer/ 裡。這裡只借用它。
    """
    root = os.environ.get(PRODUCTION_ROOT_ENV)
    if root:
        root_path = str(Path(root).resolve())
        if root_path not in sys.path:
            sys.path.insert(0, root_path)
    try:
        return importlib.import_module(PRODUCTION_MODULE)
    except ImportError as exc:  # pragma: no cover - 環境問題，不是邏輯問題
        raise MrliouMRLDualWriteError(
            f"載入不到 {PRODUCTION_MODULE}：{exc}。"
            f"把倉庫根目錄放上 sys.path，或設 {PRODUCTION_ROOT_ENV} 指到它"
            "（要整個倉庫根目錄，不是單一個 .py —— 該模組會相對 import"
            " 同套件的 Mrliou_MRL_License_v1 與 SystemA 的 Identity / Provenance）。"
            "本模組不會自行實作計量驗證 —— 那只有生產端一份。"
        ) from exc


# ---------------------------------------------------------------------------
# 連線：驅動與憑證都可插拔
# ---------------------------------------------------------------------------
def Mrliou_MRL_connect(
    dsn: Optional[str] = None,
    connect_fn: Optional[Callable[[], Any]] = None,
) -> Any:
    """開一條 PostgreSQL 連線。

    驅動無關：psycopg(3) 與 pg8000 的 DB-API paramstyle 都是 'format'（%s），
    本模組只用 connect / cursor / execute(sql, params)，兩者都有，SQL 只寫一份。
    預設依序試 psycopg → pg8000；兩個都沒有就大聲失敗。

    憑證無關，且**不經過本模組**：
      * psycopg 走 libpq，DSN 裡不放密碼即可，libpq 自己解析
        PGPASSWORD 環境變數或 ~/.pgpass（兩個選項都能用，程式不用改）。
      * pg8000 不走 libpq，故從 PG* 環境變數取值。
    任何情況下都不要把密碼寫進 DSN 字面、程式或倉庫。
    """
    if connect_fn is not None:
        return connect_fn()

    resolved = dsn if dsn is not None else os.environ.get(DSN_ENV)

    errors: List[str] = []
    try:
        import psycopg  # type: ignore

        if not resolved:
            raise MrliouMRLDualWriteError(
                f"psycopg 可用但沒有 DSN：傳 dsn= 或設 {DSN_ENV}（不要含密碼）"
            )
        return psycopg.connect(resolved)
    except ImportError as exc:
        errors.append(f"psycopg: {exc}")

    try:
        import pg8000.dbapi  # type: ignore

        return pg8000.dbapi.connect(
            user=os.environ.get("PGUSER") or os.environ.get("USER", "postgres"),
            host=os.environ.get("PGHOST", "localhost"),
            port=int(os.environ.get("PGPORT", "5432")),
            database=os.environ.get("PGDATABASE", "postgres"),
            password=os.environ.get("PGPASSWORD"),
        )
    except ImportError as exc:
        errors.append(f"pg8000: {exc}")

    raise MrliouMRLDualWriteError(
        "找不到任何 PostgreSQL 驅動。DL580 上裝 psycopg[binary] 或 pg8000 其一。"
        " 嘗試結果：" + "；".join(errors)
    )


# ---------------------------------------------------------------------------
# cursor：自己包，因為兩個驅動不一致
# ---------------------------------------------------------------------------
@contextmanager
def _Mrliou_MRL_cursor(conn: Any) -> Iterator[Any]:
    """取一個 cursor 並保證關掉。

    為什麼不直接用 `with _Mrliou_MRL_cursor(conn) as cur:` —— **實測** pg8000 1.31.8 會丟
    `TypeError: 'Cursor' object does not support the context manager protocol`。
    psycopg 3 支援，pg8000 不支援；DB-API 2.0 本身也只保證 close()，
    沒保證 context manager。要讓同一份 SQL 在兩個驅動上都跑，就只能自己包。
    （這是本模組測試抓出來的：原本寫 `with conn.cursor()`，psycopg 全綠、
    pg8000 那一項紅。）
    """
    cur = conn.cursor()
    try:
        yield cur
    finally:
        cur.close()


# ---------------------------------------------------------------------------
# 行的位置與位元組
# ---------------------------------------------------------------------------
@contextmanager
def _Mrliou_MRL_ledger_lock(ledger_path: Path) -> Iterator[None]:
    """鎖一個**獨立的 lock 檔**，不碰帳本檔本身。

    為什麼需要：生產端 Mrliou_MRL_record_usage **沒有任何檔案鎖**，也
    **不回傳行號或位移**。要精確知道「剛剛那一行寫在哪」，就得讓
    「量大小 → 寫 → 再量大小」這三步不被別的寫入插進來。

    誠實標註：這個鎖只約束走本模組的呼叫端。**直接呼叫
    Mrliou_MRL_record_usage 的程式繞得過它** —— 那些由 Mrliou_MRL_reconcile 補。
    lock 檔建立後不刪除（擁有者規則：能不刪就不刪）。
    """
    lock_path = ledger_path.with_name(ledger_path.name + LOCK_SUFFIX)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def Mrliou_MRL_serialize_record(record: Dict[str, Any]) -> bytes:
    """重建生產端寫出的那一串位元組（不含結尾換行）。

    參數與 Mrliou_MRL_Metering_v1 第 297 行逐字一致：
        json.dumps(record, ensure_ascii=False, allow_nan=False)
    檔案以 encoding="utf-8" 開啟，故編碼為 UTF-8。
    這兩點任何一個對不上，下面的位元組比對就會失敗並拋例外 —— 不會靜默寫錯。
    """
    return json.dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8")


def Mrliou_MRL_line_position(
    ledger_path: Path, size_before: int, line_bytes: bytes
) -> int:
    """算出剛寫那一行的 **1-based 位元組位置**，並逐位元組驗證。

    為什麼用位置而不是行號：行號要數整個檔案（每次寫入 O(檔案大小)），
    位置是 O(1) 且精確。schema 的 source_line_no 存的就是這個位置
    （見該 SQL 的註解；CHECK (source_line_no >= 1) 因此剛好正確，
    第一行的位移 0 → 位置 1）。

    生產端在檔尾缺換行時會先補一個分隔 "\\n"（_Mrliou_MRL_needs_newline_separator），
    所以不能直接把 size_before 當答案 —— 用前後大小差推出補了幾個位元組。
    """
    size_after = ledger_path.stat().st_size
    written = size_after - size_before
    expected = len(line_bytes) + 1  # 我們那一行 + 它自己的結尾換行
    separator = written - expected
    if separator not in (0, 1):
        raise MrliouMRLDualWriteError(
            "帳本檔大小變化與預期不符，無法確定剛寫那一行的位置："
            f"size_before={size_before} size_after={size_after} "
            f"written={written} expected={expected}（差 {separator}）。"
            "可能有別的寫入者繞過本模組的鎖同時 append。"
            "這一筆**已經在 .jsonl 裡**（append-only，無法回滾）；"
            "請用 Mrliou_MRL_reconcile 補鏡像。"
        )
    offset = size_before + separator
    with ledger_path.open("rb") as handle:
        handle.seek(offset)
        got = handle.read(len(line_bytes))
    if got != line_bytes:
        raise MrliouMRLDualWriteError(
            f"位置 {offset} 讀回的位元組與生產端寫出的不符，不鏡像可疑資料。"
            f"got={got[:120]!r} want={line_bytes[:120]!r}"
        )
    return offset + 1


# ---------------------------------------------------------------------------
# 鏡像一筆
# ---------------------------------------------------------------------------
_INSERT_LEDGER = """
INSERT INTO mrl_systemb.metering_ledger (
    source_ledger_id, source_line_no, source_line_sha256,
    raw_line_bytes, raw_line,
    meter_name, meter_version, recorded_at,
    grantee, axis, unit, qty, environment, origin_signature, note
) VALUES (
    %s, %s, %s,
    %s, %s::jsonb,
    %s, %s, %s::timestamptz,
    %s, %s, %s, %s::numeric, %s, %s, %s
)
ON CONFLICT (source_ledger_id, source_line_no) DO NOTHING
"""

_INSERT_MALFORMED = """
INSERT INTO mrl_systemb.metering_ledger_malformed (
    source_ledger_id, source_line_no, source_line_sha256, raw_bytes, detail
) VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (source_ledger_id, source_line_no) DO NOTHING
"""


def Mrliou_MRL_mirror_line(
    conn: Any,
    source_ledger_id: str,
    source_line_no: int,
    line_bytes: bytes,
    record: Dict[str, Any],
) -> bool:
    """把一行鏡像進 metering_ledger。已存在就什麼都不做（idempotent）。

    回傳 True 表示真的插進去了，False 表示 ON CONFLICT 判定已存在。
    qty 以字串餵進 ::numeric，**不經過二進位浮點**：生產端全程 Decimal，
    鏡像不該在這一步把精度弄掉。
    """
    digest = hashlib.sha256(line_bytes).hexdigest()
    params = (
        source_ledger_id,
        source_line_no,
        digest,
        line_bytes,
        line_bytes.decode("utf-8"),
        record["Mrliou_MRL_meter"],
        record["Mrliou_MRL_version"],
        record["recorded_at"],
        record["grantee"],
        record["axis"],
        record["unit"],
        str(record["qty"]),
        record["environment"],
        record["origin_signature"],
        record.get("note"),
    )
    with _Mrliou_MRL_cursor(conn) as cur:
        cur.execute(_INSERT_LEDGER, params)
        inserted = cur.rowcount == 1
    return inserted


def Mrliou_MRL_mirror_malformed(
    conn: Any,
    source_ledger_id: str,
    source_line_no: int,
    raw_bytes: bytes,
    detail: str,
) -> bool:
    """把一行壞行鏡像進 metering_ledger_malformed。

    壞行留在 .jsonl 原處不改寫（LAW-2），鏡像也必須能表示它們 ——
    否則「鏡像裡沒有」會被誤讀成「帳本裡沒有」。
    """
    digest = hashlib.sha256(raw_bytes).hexdigest()
    with _Mrliou_MRL_cursor(conn) as cur:
        cur.execute(
            _INSERT_MALFORMED,
            (source_ledger_id, source_line_no, digest, raw_bytes, detail),
        )
        inserted = cur.rowcount == 1
    return inserted


# ---------------------------------------------------------------------------
# 雙寫
# ---------------------------------------------------------------------------
def Mrliou_MRL_dualwrite_record_usage(
    ledger_path: Any,
    grantee: str,
    axis: str,
    unit: str,
    qty: float,
    environment: str,
    note: Optional[str] = None,
    *,
    conn: Any = None,
    source_ledger_id: Optional[str] = None,
    strict: bool = False,
    metering: Any = None,
) -> Dict[str, Any]:
    """寫一筆用量：`.jsonl` 先，Postgres 後。回傳兩邊的結果。

    回傳 dict：
        record           生產端寫進 .jsonl 的那一筆（原樣）
        source_ledger_id 這一筆的來源帳本識別字串
        source_line_no   1-based 位元組位置
        mirrored         True / False
        mirror_error     鏡像失敗時的錯誤字串，否則 None

    strict=False（預設）：Postgres 失敗時**不拋例外**，在回傳值標出
    mirrored=False 與 mirror_error，缺口由 Mrliou_MRL_reconcile 補。
    理由：資料庫一斷就連計量都停擺，比鏡像暫時落後更糟。

    strict=True：Postgres 失敗時拋例外。但要清楚：那一筆**已經在 .jsonl 裡**，
    append-only 無法回滾，所以呼叫端收到的例外**不代表沒有記錄到用量**。
    """
    mod = metering if metering is not None else Mrliou_MRL_load_production_metering()
    path = Path(ledger_path)
    ledger_id = source_ledger_id or path.name

    with _Mrliou_MRL_ledger_lock(path):
        size_before = path.stat().st_size if path.exists() else 0
        # 生產端的驗證全在這一行裡面。它拋例外 → 兩邊都沒有新資料。
        record = mod.Mrliou_MRL_record_usage(
            path, grantee, axis, unit, qty, environment, note
        )
        line_bytes = Mrliou_MRL_serialize_record(record)
        line_no = Mrliou_MRL_line_position(path, size_before, line_bytes)

        result: Dict[str, Any] = {
            "record": record,
            "source_ledger_id": ledger_id,
            "source_line_no": line_no,
            "mirrored": False,
            "mirror_error": None,
        }
        if conn is None:
            result["mirror_error"] = "no connection given"
            if strict:
                raise MrliouMRLDualWriteError(
                    "strict=True 但沒有給 conn。"
                    f"注意：這一筆已經寫進 {path}（append-only，無法回滾）。"
                )
            return result
        try:
            Mrliou_MRL_mirror_line(conn, ledger_id, line_no, line_bytes, record)
            conn.commit()
            result["mirrored"] = True
        except Exception as exc:  # noqa: BLE001 - 任何鏡像失敗都要能降級
            try:
                conn.rollback()
            except Exception:  # noqa: BLE001 - 連線可能已經壞掉
                pass
            result["mirror_error"] = f"{type(exc).__name__}: {exc}"
            if strict:
                raise MrliouMRLDualWriteError(
                    f"鏡像失敗：{result['mirror_error']}。"
                    f"注意：這一筆已經寫進 {path}（append-only，無法回滾），"
                    "用 Mrliou_MRL_reconcile 補。"
                ) from exc
        return result


# ---------------------------------------------------------------------------
# 對帳器
# ---------------------------------------------------------------------------
def Mrliou_MRL_scan_ledger(ledger_path: Any) -> Iterator[Tuple[int, bytes]]:
    """逐行產出 (1-based 位元組位置, 該行位元組)，不含結尾換行。

    空行跳過：生產端在檔尾缺換行時會補分隔符，可能留下空行。
    只讀，不改寫任何位元組（LAW-2）。
    """
    path = Path(ledger_path)
    if not path.exists():
        return
    offset = 0
    with path.open("rb") as handle:
        for raw in handle:
            stripped = raw.rstrip(b"\n")
            if stripped:
                yield offset + 1, stripped
            offset += len(raw)


def Mrliou_MRL_reconcile(
    conn: Any,
    ledger_path: Any,
    source_ledger_id: Optional[str] = None,
) -> Dict[str, int]:
    """掃 `.jsonl`，把 Postgres 缺的補上。可重複跑，idempotent。

    這是 C 的安全網，補兩種缺口：
      1. 雙寫時 Postgres 失敗（strict=False 時刻意降級的那些）
      2. 繞過本模組、直接呼叫 Mrliou_MRL_record_usage 寫進去的那些

    回傳 {"scanned", "inserted", "already", "malformed"}。
    每一行各用一個 SAVEPOINT：一行壞掉不會把整批交易拖掉。
    """
    ledger_id = source_ledger_id or Path(ledger_path).name
    stats = {"scanned": 0, "inserted": 0, "already": 0, "malformed": 0}

    for line_no, line_bytes in Mrliou_MRL_scan_ledger(ledger_path):
        stats["scanned"] += 1
        with _Mrliou_MRL_cursor(conn) as cur:
            cur.execute("SAVEPOINT mrl_reconcile_row")
        try:
            record = json.loads(line_bytes.decode("utf-8"))
            if not isinstance(record, dict):
                raise ValueError("一行 JSON 不是物件")
            inserted = Mrliou_MRL_mirror_line(
                conn, ledger_id, line_no, line_bytes, record
            )
            with _Mrliou_MRL_cursor(conn) as cur:
                cur.execute("RELEASE SAVEPOINT mrl_reconcile_row")
            stats["inserted" if inserted else "already"] += 1
        except Exception as exc:  # noqa: BLE001 - 壞行與違反約束都走這裡
            with _Mrliou_MRL_cursor(conn) as cur:
                cur.execute("ROLLBACK TO SAVEPOINT mrl_reconcile_row")
            detail = f"{type(exc).__name__}: {exc}"
            Mrliou_MRL_mirror_malformed(
                conn, ledger_id, line_no, line_bytes, detail
            )
            stats["malformed"] += 1
    conn.commit()
    return stats
