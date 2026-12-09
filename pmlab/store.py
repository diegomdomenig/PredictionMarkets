"""Compact Parquet storage.

Design (space-first):
- zstd level 9, dictionary encoding for low-cardinality strings (ticker), DELTA_BINARY_PACKED
  for sorted integer timestamps.
- Prices as int16 in 1/10000 dollar (0.01 cent) units; contract counts as int64 in 1/100 contract.
- Rows are written in "part" files of a few million rows per series (one file per market would
  compress badly and create tens of thousands of tiny files).
- A part only ever contains *complete* markets, so the set of tickers present in the parts is the
  resume state. Markets with zero rows are tracked in a small `_empty.txt` alongside.
"""
from __future__ import annotations

import uuid
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

PRICE_SCALE = 10_000   # dollars -> int16 units of 0.01 cent
COUNT_SCALE = 100      # contracts -> int units of 0.01 contract


def px(s) -> int | None:
    return None if s is None or s == "" else int(round(float(s) * PRICE_SCALE))


def qty(s) -> int:
    return int(round(float(s) * COUNT_SCALE))


class PartWriter:
    """Buffers complete markets and flushes them to part files in `folder`."""

    def __init__(self, folder: Path, schema: pa.Schema, delta_cols: tuple[str, ...] = (),
                 rows_per_part: int = 3_000_000, key_col: str = "ticker"):
        self.key_col = key_col
        self.folder = folder
        self.schema = schema
        self.delta_cols = delta_cols
        self.rows_per_part = rows_per_part
        self.folder.mkdir(parents=True, exist_ok=True)
        self._buf: dict[str, list] = {f.name: [] for f in schema}
        self._n = 0
        self._empty_pending: list[str] = []

    # ---- resume state
    def done_keys(self, key_col: str | None = None) -> set[str]:
        key_col = key_col or self.key_col
        done = set()
        for f in self.folder.glob("part-*.parquet"):
            t = pq.read_table(f, columns=[key_col])
            done.update(t.column(key_col).unique().to_pylist())
        empty = self.folder / "_empty.txt"
        if empty.exists():
            done.update(x for x in empty.read_text().split() if x)
        return done

    # ---- writing
    def add(self, key: str, rows: dict[str, list]) -> None:
        n = len(next(iter(rows.values()))) if rows else 0
        if n == 0:
            self._empty_pending.append(key)
            return
        for k in self._buf:
            self._buf[k].extend(rows[k])
        self._n += n
        if self._n >= self.rows_per_part:
            self.flush()

    def flush(self) -> None:
        if self._n:
            table = pa.table(self._buf, schema=self.schema)
            sort_keys = [(self.key_col, "ascending")] + ([(self.delta_cols[0], "ascending")] if self.delta_cols else [])
            table = table.sort_by(sort_keys)
            tmp = self.folder / f".tmp-{uuid.uuid4().hex}.parquet"
            enc = {c: "DELTA_BINARY_PACKED" for c in self.delta_cols}
            pq.write_table(
                table, tmp, compression="zstd", compression_level=9,
                use_dictionary=[f.name for f in self.schema if f.name not in self.delta_cols
                                and pa.types.is_string(f.type)],
                column_encoding=enc or None, write_statistics=True,
                row_group_size=1_000_000,
            )
            tmp.rename(self.folder / f"part-{uuid.uuid4().hex[:12]}.parquet")
            self._buf = {f.name: [] for f in self.schema}
            self._n = 0
        if self._empty_pending:
            with open(self.folder / "_empty.txt", "a") as fh:
                fh.write("\n".join(self._empty_pending) + "\n")
            self._empty_pending.clear()


TRADE_SCHEMA = pa.schema([
    ("ticker", pa.string()),
    ("ts_us", pa.int64()),          # trade time, microseconds since epoch (UTC)
    ("yes_px", pa.int16()),         # yes price, 1/10000 $
    ("count", pa.int64()),          # contracts, 1/100
    ("taker_yes", pa.bool_()),      # taker_outcome_side == "yes"
    ("taker_ask", pa.bool_()),      # taker_book_side == "ask"
    ("block", pa.bool_()),          # is_block_trade
])

CANDLE_SCHEMA = pa.schema([
    ("ticker", pa.string()),
    ("ts", pa.int64()),             # end_period_ts, seconds since epoch
    ("bid_o", pa.int16()), ("bid_h", pa.int16()), ("bid_l", pa.int16()), ("bid_c", pa.int16()),
    ("ask_o", pa.int16()), ("ask_h", pa.int16()), ("ask_l", pa.int16()), ("ask_c", pa.int16()),
    ("px_o", pa.int16()), ("px_h", pa.int16()), ("px_l", pa.int16()), ("px_c", pa.int16()),
    ("px_mean", pa.int16()),
    ("volume", pa.int64()),         # 1/100 contracts
    ("oi", pa.int64()),             # 1/100 contracts
])
