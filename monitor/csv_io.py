"""CSV 导入导出：帧、人工标记和备注。"""

from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from .model import STATUS_LABELS, Frame, fmt_ms

MAX_CSV_FRAMES = 30000


def _excel_safe(value: object) -> object:
    """避免以 = + - @ 开头的文本被 Excel 当公式执行。"""

    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


def export_csv(path: str | Path, frames: list[Frame]) -> None:
    with Path(path).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "序号", "时间", "间隔ms", "周期ms", "方向", "地址", "功能",
            "长度", "摘要", "配对", "状态", "HEX", "人工标记", "标记备注",
            "时间戳", "方向代码", "角色代码", "状态代码", "字段JSON", "协议", "分组代码", "分组",
            "间隔数值ms", "周期数值ms",
        ])
        for frame in frames:
            writer.writerow([
                frame.index,
                frame.time_text,
                fmt_ms(frame.dt_ms),
                fmt_ms(frame.period_ms),
                frame.role_text,
                f"0x{frame.addr:02X}" if frame.addr is not None else "",
                f"0x{frame.func:02X}" if frame.func is not None else "",
                len(frame.raw),
                _excel_safe(frame.summary),
                _excel_safe(frame.pair_text),
                frame.status_text,
                frame.raw.hex(" ").upper(),
                "是" if frame.marked else "",
                _excel_safe(frame.mark_note),
                f"{frame.ts:.6f}",
                frame.direction,
                frame.role,
                frame.status,
                json.dumps(frame.fields, ensure_ascii=False),
                _excel_safe(frame.protocol),
                _excel_safe(frame.group_key),
                _excel_safe(frame.group_label),
                "" if frame.dt_ms is None else f"{frame.dt_ms:.6f}",
                "" if frame.period_ms is None else f"{frame.period_ms:.6f}",
            ])


def load_csv(path: str | Path) -> list[Frame]:
    """Read exported frames for offline review, including legacy CSV exports."""
    frames: list[Frame] = []
    reverse_status = {label: code for code, label in STATUS_LABELS.items()}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {"序号", "时间", "HEX"}.issubset(reader.fieldnames):
            raise ValueError("不是 NekoScope 导出的帧 CSV（缺少序号、时间或 HEX 列）")
        for line, row in enumerate(reader, 2):
            if not any(row.values()):
                continue
            try:
                index = int(row["序号"])
                raw = bytes.fromhex(row["HEX"] or "")
                if not raw:
                    raise ValueError("空 HEX")
                stamp = (row.get("时间戳") or "").strip()
                if stamp:
                    ts = float(stamp)
                else:
                    clock = (row.get("时间") or "00:00:00").split(".")
                    ts = time.mktime(time.strptime(time.strftime("%Y-%m-%d ") + clock[0], "%Y-%m-%d %H:%M:%S"))
                    ts += float("0." + clock[1]) if len(clock) > 1 else 0.0
                status = row.get("状态代码") or reverse_status.get(row.get("状态", ""), "OK")
                direction = row.get("方向代码") or ("TX" if row.get("方向") == "发送" else "RX")
                # 旧 CSV 没有角色代码：方向列是"发送/接收"而非角色标签，不要用反查表误解析。
                role = row.get("角色代码") or ("REQ" if direction == "TX" else "?")
                fields_raw = row.get("字段JSON") or "[]"
                parsed_fields = json.loads(fields_raw)
                fields = [(str(name), str(value)) for name, value in parsed_fields]
                def unsave(value: str | None) -> str:
                    text = (value or "").strip()
                    return text[1:] if text.startswith("'") else text

                frame = Frame(
                    index=index, ts=ts, raw=raw, direction=direction, role=role,
                    addr=_parse_hex_cell(row.get("地址")),
                    func=_parse_hex_cell(row.get("功能")),
                    status=status, summary=unsave(row.get("摘要")),
                    pair_text=unsave(row.get("配对")) if row.get("配对") != "—" else "",
                    dt_ms=_parse_numeric_cell(row.get("间隔数值ms"), row.get("间隔ms")),
                    period_ms=_parse_numeric_cell(row.get("周期数值ms"), row.get("周期ms")),
                    fields=fields, protocol=row.get("协议", ""),
                    group_key=row.get("分组代码", "") or "",
                    group_label=row.get("分组", "") or "",
                    marked=(row.get("人工标记", "") or "").strip() in ("是", "1", "true", "True"),
                    mark_note=unsave(row.get("标记备注")),
                    time_cache=row.get("时间", "") or "",
                )
                frame.build_search_cache()
                frame.rebuild_dynamic()
                frames.append(frame)
            except (TypeError, ValueError, KeyError, json.JSONDecodeError) as exc:
                raise ValueError(f"第 {line} 行无法导入：{exc}") from exc
            if len(frames) >= MAX_CSV_FRAMES:
                raise ValueError(
                    f"CSV 达到 {MAX_CSV_FRAMES} 帧上限，请先拆分或只保留需要分析的片段"
                )
    return frames


def _parse_hex_cell(value: str | None) -> int | None:
    value = (value or "").strip()
    return int(value, 16) if value.startswith("0x") else None


def _parse_ms_cell(value: str | None) -> float | None:
    value = (value or "").strip()
    if not value or value == "—":
        return None
    return float(value[:-1]) * 1000 if value.endswith("s") else float(value)


def _parse_numeric_cell(numeric: str | None, legacy: str | None) -> float | None:
    """优先用无损数值列，缺省时回退到带单位的旧列。"""

    numeric = (numeric or "").strip().lstrip("'")
    if numeric:
        try:
            return float(numeric)
        except ValueError:
            pass
    return _parse_ms_cell(legacy)
