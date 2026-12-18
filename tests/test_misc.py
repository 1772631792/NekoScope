"""模型缓存、时序分析与主题映射测试。"""

import re

from monitor.analysis import Analyzer
from monitor.model import Frame
from monitor.theme import _DARK_MAP, LIGHT_QSS, Theme


def test_hex_text_cached():
    frame = Frame(index=1, ts=0, raw=bytes.fromhex("01030000"))
    first = frame.hex_text
    assert frame.hex_cache == first
    assert frame.hex_text is first


def test_font_cached():
    assert Theme.mono(12) is Theme.mono(12)
    assert Theme.font(13) is Theme.font(13)


def test_dark_map_complete():
    colors = set(re.findall(r"#[0-9a-fA-F]{6}", LIGHT_QSS))
    missing = {c for c in colors if c.lower() not in _DARK_MAP}
    assert not missing, f"深色主题缺少颜色映射：{sorted(missing)}"


def test_frame_search_cache():
    frame = Frame(index=7, ts=0, raw=bytes.fromhex("0103"), summary="读寄存器")
    frame.build_search_cache()
    assert "7" in frame.search_cache
    assert "0103" in frame.search_cache


def test_configurable_timeout_threshold():
    analyzer = Analyzer(timeout_ms=120)
    request = Frame(
        index=1,
        ts=1000.0,
        raw=bytes.fromhex("01030000000A"),
        direction="TX",
        role="REQ",
        addr=1,
        func=3,
        protocol="modbus_rtu",
    )
    analyzer.process(request, "rtu")

    assert not analyzer.sweep(now=1000.0 + 0.1)
    expired = analyzer.sweep(now=1000.0 + 0.2)
    assert expired == [request]
    assert request.status == "TIMEOUT"
    assert request.note == "超过 120 ms 未响应"
    assert analyzer.metrics()["timeouts"] == 1
