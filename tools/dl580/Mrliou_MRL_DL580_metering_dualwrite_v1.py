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

import hashlib
import importlib
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

# ---------------------------------------------------------------------------
# 檔案鎖後端：**平台相關**，所以兩個都做成可選匯入。
#
# 2026-12-08 修正（Codex PR #31 的 P1 finding，實測成立）：
# 原本第 45 行是無條件 `import fcntl`。fcntl 只有 POSIX 有，而
# docs/commerce/Mrliou_MRL_移植到源頭_DL580執行指引_v1.md 寫得很清楚，
# DL580 的 platform 是 **win32** —— 也就是說原本那一行在實際部署目標上
# **import 就會 ModuleNotFoundError**，雙寫與對帳一行都跑不起來。
# 這是我自己寫的指引文件就能查到的事實，不是臆測。
#
# **誠實標註**：下面 msvcrt 那一條路在本容器（Linux）**無法執行**，
# 因此沒有被任何測試實跑過。它必須在 DL580 實機上驗證過才算數。
# 可以在 Linux 上實跑的部分（換行位元組的位置計算）已經補了測試。
try:  # POSIX
    import fcntl
except ModuleNotFoundError:  # pragma: no cover - 只在 Windows 走到
    fcntl = None  # type: ignore[assignment]

try:  # Windows
    import msvcrt
except ModuleNotFoundError:  # pragma: no cover - 只在 POSIX 走到
    msvcrt = None  # type: ignore[assignment]

#: Windows 上 msvcrt 的非阻塞鎖要自己重試；這是放棄前的等待上限（秒）。
WINDOWS_LOCK_TIMEOUT_SECONDS = 30.0
#: 每次重試之間的間隔（秒）。
WINDOWS_LOCK_RETRY_SECONDS = 0.05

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

#: source_ledger_id 的三種寫法。擁有者 2026-12-08 裁定「都做」，
#: 所以三種都做成可選，而不是只挑一種。預設 "filename"。
LEDGER_ID_STRATEGIES = ("filename", "relpath", "filename_sha256")
#: 不給參數時從這個環境變數讀 strategy。
LEDGER_ID_STRATEGY_ENV = "MRL_SYSTEMB_LEDGER_ID_STRATEGY"
#: "relpath" 需要的帳本根目錄，可由這個環境變數給。
LEDGER_ROOT_ENV = "MRL_SYSTEMB_LEDGER_ROOT"
#: "filename_sha256" 取雜湊的前幾個十六進位字元。
LEDGER_ID_HASH_CHARS = 16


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
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0)
    fd = os.open(str(lock_path), flags, 0o600)
    try:
        _Mrliou_MRL_lock_fd(fd, lock_path)
        try:
            yield
        finally:
            _Mrliou_MRL_unlock_fd(fd)
    finally:
        os.close(fd)


def _Mrliou_MRL_lock_fd(fd: int, lock_path: Path) -> None:
    """取得 fd 的排他鎖。POSIX 走 fcntl，Windows 走 msvcrt，兩者都沒有就大聲失敗。

    **誠實標註**：msvcrt 那一條在本容器（Linux）無法執行，沒有被實跑過。
    """
    if fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_EX)
        return
    if msvcrt is not None:  # pragma: no cover - 只在 Windows 走到
        # msvcrt.locking 鎖的是「從目前檔案位置起 n 個位元組」，
        # 所以先 seek 到 0，鎖 1 個位元組就夠當互斥旗標（可以鎖在 EOF 之外）。
        # LK_NBLCK 是非阻塞，被別人鎖住時丟 OSError，所以要自己重試。
        # 不用 LK_LOCK：它只重試 10 秒就放棄，而且錯誤訊息不好判斷。
        deadline = time.monotonic() + WINDOWS_LOCK_TIMEOUT_SECONDS
        while True:
            os.lseek(fd, 0, os.SEEK_SET)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise MrliouMRLDualWriteError(
                        f"等不到帳本鎖（{WINDOWS_LOCK_TIMEOUT_SECONDS} 秒）："
                        f"{lock_path}。可能有別的寫入者一直握著它。"
                        "**這一筆還沒有寫進 .jsonl**，兩邊都沒有新資料。"
                    ) from None
                time.sleep(WINDOWS_LOCK_RETRY_SECONDS)
    raise MrliouMRLDualWriteError(
        "這個平台既沒有 fcntl（POSIX）也沒有 msvcrt（Windows），"
        "無法取得帳本鎖。**不會在沒有鎖的情況下硬寫** —— "
        "沒有鎖就無法保證「量大小 → 寫 → 再量大小」不被插入，"
        "算出來的位置會是錯的。"
    )


def _Mrliou_MRL_unlock_fd(fd: int) -> None:
    """放開 _Mrliou_MRL_lock_fd 取得的鎖。"""
    if fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_UN)
        return
    if msvcrt is not None:  # pragma: no cover - 只在 Windows 走到
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)


def Mrliou_MRL_ledger_id(
    ledger_path: Any,
    strategy: Optional[str] = None,
    *,
    ledger_root: Optional[Any] = None,
) -> str:
    """算出這一本帳在 Postgres 的 `source_ledger_id`。

    擁有者 2026-12-08 裁定「都做」→ 三種寫法都在這裡，由 strategy 挑。
    挑選順序：參數 > 環境變數 MRL_SYSTEMB_LEDGER_ID_STRATEGY > "filename"。

    這個欄位是匯入 idempotency 鍵的一半
    （schema 的 UNIQUE (source_ledger_id, source_line_no)），
    所以**同一本帳每次都要給同一個值**，否則對帳器會把整本帳重新插一遍。
    三種寫法在這件事上的代價不一樣，以下逐條寫清楚，不藏：

    "filename"（預設）
        `path.name`，例如 "metering.jsonl"。
        穩定、可讀、同一檔案每次同值。
        **代價**：不同目錄下的同名帳本檔會被當成同一本帳。

    "relpath"
        相對 `ledger_root` 的 POSIX 路徑，例如 "dl580/metering.jsonl"。
        不同目錄的同名檔不會互撞。
        **代價**：帳本根目錄搬家時值會變，idempotency 斷掉
        （舊列留著，新列用新 id 再插一次 —— append-only，不會覆蓋，但會重複）。
        缺 `ledger_root`、或檔案不在它底下 → **拋例外，不默默退回檔名**。

    "filename_sha256"
        `f"{name}@{sha256(整個檔案位元組)[:16]}"`。
        **強烈警告**：帳本是 append-only，所以**每寫一筆，整檔雜湊就變**
        → 這個 id 每寫一筆就不一樣 → 對帳器每跑一次都會用新的 id
        把整本帳重新插一遍，**idempotency 完全不成立**。
        我不建議用它；它在這裡只因為擁有者要求「三種都做」。
        要用的話請清楚知道上面這個後果（有一項測試專門把它斷言出來）。

        **帳本檔還不存在時**（新帳本的第一筆）：當成**空內容**，
        即 `sha256(b"")[:16]` = "e3b0c44298fc1c14"，**不拋例外**。
        理由：`Mrliou_MRL_dualwrite_record_usage` 在呼叫生產端寫入**之前**
        就要算這個 id，而生產端的寫入路徑本來就明文容許帳本不存在
        （它自己用 `path.exists()` 判斷要不要補分隔符）。
        先前這裡無條件 `path.read_bytes()`，會讓新帳本的第一筆用量
        在任何東西被寫下之前就 `FileNotFoundError`，**什麼都沒記到**。
        這個修正只處理那個崩；上面 idempotency 不成立的代價**沒有改變**。
    """
    path = Path(ledger_path)
    chosen = strategy or os.environ.get(LEDGER_ID_STRATEGY_ENV) or "filename"
    if chosen not in LEDGER_ID_STRATEGIES:
        raise MrliouMRLDualWriteError(
            f"不認得的 source_ledger_id strategy：{chosen!r}。"
            f"可用的是 {LEDGER_ID_STRATEGIES}。"
        )

    if chosen == "filename":
        return path.name

    if chosen == "relpath":
        root = ledger_root or os.environ.get(LEDGER_ROOT_ENV)
        if not root:
            raise MrliouMRLDualWriteError(
                'strategy "relpath" 需要帳本根目錄：請給 ledger_root 參數，'
                f"或設環境變數 {LEDGER_ROOT_ENV}。"
                "**不會默默退回檔名** —— 那會讓同一本帳在不同設定下拿到不同 id，"
                "而這個欄位是匯入 idempotency 鍵的一半。"
            )
        try:
            rel = path.resolve().relative_to(Path(root).resolve())
        except ValueError:
            raise MrliouMRLDualWriteError(
                f"帳本檔不在給定的根目錄底下，算不出相對路徑："
                f"ledger={path.resolve()} root={Path(root).resolve()}。"
            ) from None
        return rel.as_posix()

    # filename_sha256
    # 檔案不存在 = 空帳本 → 雜湊空位元組。不能拋例外：這裡是在寫入之前跑的。
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        content = b""
    digest = hashlib.sha256(content).hexdigest()
    return f"{path.name}@{digest[:LEDGER_ID_HASH_CHARS]}"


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

    生產端在檔尾缺換行時會先補一個分隔符（_Mrliou_MRL_needs_newline_separator），
    所以不能直接把 size_before 當答案。

    2026-12-08 修正（Codex PR #31 的 P2 finding，實測成立）：
    原本的算法是 `separator = written - (len(line_bytes) + 1)`，只接受 0 或 1，
    也就是**假設結尾換行一定是 1 個位元組**。生產端是
    `path.open("a", encoding="utf-8")` —— **文字模式、預設 newline**，
    所以 Python 會把 "\\n" 譯成 os.linesep：POSIX 上 1 個位元組，
    **Windows 上是 "\\r\\n" 兩個位元組**。而 DL580 的 platform 是 win32。
    於是在實際部署目標上：沒有分隔符時 written = len + 2 → separator 被算成 1
    → offset 偏掉 1 個位元組 → 位元組比對失敗 → **每一筆正常的雙寫都會在
    `.jsonl` 已經寫進去之後拋例外**，連 strict=False 都擋不住
    （這個 raise 在定位段，不在鏡像段）。

    現在的算法**不假設換行是幾個位元組**，改成實測：
    把這次 append 的那一段位元組讀回來，在裡面找 line_bytes 的位置。
    找到就是答案（find 本身就是逐位元組比對），而且要求
    「這一段扣掉我們那一行之後，剩下的只能是換行位元組」。
    這樣 "\\n"、"\\r\\n"、甚至生產端日後改寫法，都不用再改這裡。
    """
    size_after = ledger_path.stat().st_size
    written = size_after - size_before
    if written < len(line_bytes):
        raise MrliouMRLDualWriteError(
            "帳本檔長出來的位元組比我們那一行還短，無法確定位置："
            f"size_before={size_before} size_after={size_after} "
            f"written={written} line={len(line_bytes)}。"
            "這一筆**可能已經在 .jsonl 裡**（append-only，無法回滾）；"
            "請用 Mrliou_MRL_reconcile 對帳。"
        )
    with ledger_path.open("rb") as handle:
        handle.seek(size_before)
        region = handle.read(written)
    index = region.find(line_bytes)
    if index < 0:
        raise MrliouMRLDualWriteError(
            "在這次 append 的區段裡找不到生產端寫出的那一行，不鏡像可疑資料。"
            f"region={region[:160]!r} want={line_bytes[:160]!r}"
        )
    if region.find(line_bytes, index + 1) >= 0:
        raise MrliouMRLDualWriteError(
            "這次 append 的區段裡出現兩份一樣的位元組，無法判斷哪一份是我們寫的。"
            "可能有別的寫入者繞過本模組的鎖同時 append 了同樣的內容。"
            "這一筆**已經在 .jsonl 裡**（append-only，無法回滾）；"
            "請用 Mrliou_MRL_reconcile 補鏡像。"
        )
    padding = region[:index] + region[index + len(line_bytes):]
    if padding.strip(b"\r\n"):
        raise MrliouMRLDualWriteError(
            "這次 append 的區段除了我們那一行與換行之外還有別的位元組，"
            "可能有別的寫入者繞過本模組的鎖同時 append："
            f"padding={padding[:160]!r}。"
            "這一筆**已經在 .jsonl 裡**（append-only，無法回滾）；"
            "請用 Mrliou_MRL_reconcile 補鏡像。"
        )
    return size_before + index + 1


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
    ledger_id_strategy: Optional[str] = None,
    ledger_root: Optional[Any] = None,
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
    ledger_id = source_ledger_id or Mrliou_MRL_ledger_id(
        path, ledger_id_strategy, ledger_root=ledger_root
    )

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

    2026-12-08 修正（和 P1／P2 同一個根因，Codex 沒抓到這一條，是我自己查到的）：
    原本只 rstrip(b"\\n")。生產端在 Windows 上寫出的是 "\\r\\n"，
    那樣會在 stripped 尾端留一個 "\\r"，於是對帳器存進
    raw_line_bytes 的位元組與 sha256 **和雙寫端存的不一樣**
    （雙寫端存的是不含任何換行的那一行）。改成 rstrip(b"\\r\\n")。
    """
    path = Path(ledger_path)
    if not path.exists():
        return
    offset = 0
    with path.open("rb") as handle:
        for raw in handle:
            stripped = raw.rstrip(b"\r\n")
            if stripped:
                yield offset + 1, stripped
            offset += len(raw)


def Mrliou_MRL_reconcile(
    conn: Any,
    ledger_path: Any,
    source_ledger_id: Optional[str] = None,
    *,
    ledger_id_strategy: Optional[str] = None,
    ledger_root: Optional[Any] = None,
) -> Dict[str, int]:
    """掃 `.jsonl`，把 Postgres 缺的補上。可重複跑，idempotent。

    這是 C 的安全網，補兩種缺口：
      1. 雙寫時 Postgres 失敗（strict=False 時刻意降級的那些）
      2. 繞過本模組、直接呼叫 Mrliou_MRL_record_usage 寫進去的那些

    回傳 {"scanned", "inserted", "already", "malformed"}。
    每一行各用一個 SAVEPOINT：一行壞掉不會把整批交易拖掉。
    """
    ledger_id = source_ledger_id or Mrliou_MRL_ledger_id(
        ledger_path, ledger_id_strategy, ledger_root=ledger_root
    )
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
