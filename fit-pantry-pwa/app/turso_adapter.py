from __future__ import annotations

import base64
import sqlite3
from typing import Any, Iterable, Sequence
import httpx


def _encode_arg(val: Any) -> dict[str, Any]:
    if val is None:
        return {"type": "null"}
    if isinstance(val, bool):
        return {"type": "integer", "value": "1" if val else "0"}
    if isinstance(val, int):
        return {"type": "integer", "value": str(val)}
    if isinstance(val, float):
        return {"type": "float", "value": float(val)}
    if isinstance(val, (bytes, bytearray)):
        return {"type": "blob", "base64": base64.b64encode(bytes(val)).decode("ascii")}
    return {"type": "text", "value": str(val)}


def _decode_cell(cell: dict[str, Any]) -> Any:
    ctype = cell.get("type")
    if ctype == "null":
        return None
    if ctype == "integer":
        return int(cell["value"])
    if ctype == "float":
        return float(cell["value"])
    if ctype == "text":
        return str(cell["value"])
    if ctype == "blob":
        return base64.b64decode(cell["base64"])
    return cell.get("value")


def _split_sql_script(script: str) -> list[str]:
    stmts: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    for ch in script:
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        if ch == ";" and not in_single and not in_double:
            s = "".join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        stmts.append(tail)
    return stmts


class TursoRow:
    """sqlite3.Row-compatible row supporting row['col'], row[0], dict(row), and row.get()."""

    __slots__ = ("_cols", "_values", "_by_name")

    def __init__(self, cols: list[str], values: list[Any]):
        self._cols = cols
        self._values = values
        self._by_name = dict(zip(cols, values))

    def keys(self) -> list[str]:
        return list(self._cols)

    def get(self, key: str, default: Any = None) -> Any:
        return self._by_name.get(key, default)

    def __getitem__(self, key: int | str) -> Any:
        if isinstance(key, int):
            return self._values[key]
        return self._by_name[key]

    def __contains__(self, key: object) -> bool:
        return key in self._by_name

    def __len__(self) -> int:
        return len(self._values)

    def __iter__(self):
        return iter(self._values)

    def __repr__(self) -> str:
        return f"TursoRow({self._by_name!r})"


class TursoCursor:
    def __init__(self, rows: list[TursoRow], lastrowid: int | None, rowcount: int):
        self._rows = rows
        self._idx = 0
        self.lastrowid = lastrowid
        self.rowcount = rowcount

    def fetchone(self) -> TursoRow | None:
        if self._idx >= len(self._rows):
            return None
        row = self._rows[self._idx]
        self._idx += 1
        return row

    def fetchall(self) -> list[TursoRow]:
        rem = self._rows[self._idx :]
        self._idx = len(self._rows)
        return rem


class TursoConnection:
    """
    Lightweight sqlite3.Connection-compatible adapter talking to Turso over
    the Hrana HTTP v2 pipeline API (/v2/pipeline) with zero native dependencies.
    """

    def __init__(
        self,
        database_url: str,
        auth_token: str,
        http_client: httpx.Client | None = None,
    ):
        url = database_url.strip()
        if url.startswith("libsql://"):
            url = "https://" + url[len("libsql://") :]
        elif url.startswith("wss://"):
            url = "https://" + url[len("wss://") :]
        elif url.startswith("ws://"):
            url = "http://" + url[len("ws://") :]
        self._base_url = url.rstrip("/")
        self._token = auth_token.strip()
        self._baton: str | None = None
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(
            timeout=20.0,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
        )
        self._closed = False
        self._in_tx = False
        # Enable FK enforcement on this Hrana stream
        self._pipeline([{"type": "execute", "stmt": {"sql": "PRAGMA foreign_keys = ON"}}])

    def _pipeline(self, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"requests": requests}
        if self._baton:
            payload["baton"] = self._baton

        resp = self._client.post(f"{self._base_url}/v2/pipeline", json=payload)
        resp.raise_for_status()
        data = resp.json()

        if data.get("base_url"):
            self._base_url = str(data["base_url"]).rstrip("/")
        if "baton" in data:
            self._baton = data["baton"]

        results = data.get("results") or []
        for res in results:
            if res.get("type") == "error":
                err = res.get("error") or {}
                msg = err.get("message") or str(err)
                raise sqlite3.OperationalError(f"Turso error: {msg}")
        return results

    def _parse_execute_result(self, res: dict[str, Any]) -> TursoCursor:
        inner = (res.get("response") or {}).get("result") or {}
        cols = [c.get("name") or f"col_{i}" for i, c in enumerate(inner.get("cols") or [])]
        rows = [
            TursoRow(cols, [_decode_cell(cell) for cell in raw_row])
            for raw_row in (inner.get("rows") or [])
        ]
        raw_lid = inner.get("last_insert_rowid")
        lastrowid = int(raw_lid) if raw_lid is not None else None
        rowcount = int(inner.get("affected_row_count") or 0)
        return TursoCursor(rows=rows, lastrowid=lastrowid, rowcount=rowcount)

    def execute(self, sql: str, params: Sequence[Any] = ()) -> TursoCursor:
        stmt: dict[str, Any] = {"sql": sql}
        if params:
            stmt["args"] = [_encode_arg(p) for p in params]
        results = self._pipeline([{"type": "execute", "stmt": stmt}])
        return self._parse_execute_result(results[0])

    def executemany(self, sql: str, seq_of_params: Iterable[Sequence[Any]]) -> TursoCursor:
        reqs = [
            {
                "type": "execute",
                "stmt": {"sql": sql, "args": [_encode_arg(p) for p in params]},
            }
            for params in seq_of_params
        ]
        if not reqs:
            return TursoCursor([], None, 0)
        # Chunk large batches safely (e.g. seed 177 products)
        total_affected = 0
        last_lid: int | None = None
        chunk_size = 100
        for i in range(0, len(reqs), chunk_size):
            results = self._pipeline(reqs[i : i + chunk_size])
            for r in results:
                cur = self._parse_execute_result(r)
                total_affected += cur.rowcount
                if cur.lastrowid is not None:
                    last_lid = cur.lastrowid
        return TursoCursor([], last_lid, total_affected)

    def executescript(self, sql_script: str) -> None:
        stmts = _split_sql_script(sql_script)
        if not stmts:
            return
        reqs = [{"type": "execute", "stmt": {"sql": s}} for s in stmts]
        self._pipeline(reqs)

    def commit(self) -> None:
        if self._in_tx:
            self._pipeline([{"type": "execute", "stmt": {"sql": "COMMIT"}}])
            self._in_tx = False

    def rollback(self) -> None:
        if self._in_tx:
            try:
                self._pipeline([{"type": "execute", "stmt": {"sql": "ROLLBACK"}}])
            except Exception:
                pass
            self._in_tx = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self._baton:
                self._pipeline([{"type": "close"}])
        except Exception:
            pass
        finally:
            if self._owns_client:
                self._client.close()
