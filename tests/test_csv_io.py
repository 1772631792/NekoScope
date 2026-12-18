"""CSV 导入导出回归测试。"""


from monitor.csv_io import export_csv, load_csv
from monitor.model import Frame


def _frame(**kwargs):
    defaults = dict(
        index=1,
        ts=1234.567891,
        raw=bytes.fromhex("01030000000a"),
        role="REQ",
        status="OK",
        summary="读保持寄存器",
    )
    defaults.update(kwargs)
    return Frame(**defaults)


def test_roundtrip_lossless_timing(tmp_path):
    frame = _frame(dt_ms=1234.56789, period_ms=5000.123456)
    path = tmp_path / "frames.csv"
    export_csv(path, [frame])
    loaded = load_csv(path)[0]
    assert loaded.ts == frame.ts
    assert abs(loaded.dt_ms - 1234.56789) < 1e-6
    assert abs(loaded.period_ms - 5000.123456) < 1e-6


def test_formula_injection_escaped(tmp_path):
    frame = _frame(summary='=HYPERLINK("bad")', mark_note="+cmd|calc", marked=True)
    path = tmp_path / "frames.csv"
    export_csv(path, [frame])
    loaded = load_csv(path)[0]
    assert loaded.summary == '=HYPERLINK("bad")'
    assert loaded.mark_note == "+cmd|calc"
    # 原始 CSV 里应带保护前缀
    text = path.read_text(encoding="utf-8-sig")
    assert "'=HYPERLINK" in text


def test_role_from_code(tmp_path):
    frame = _frame(role="RSP", direction="RX")
    path = tmp_path / "frames.csv"
    export_csv(path, [frame])
    assert load_csv(path)[0].role == "RSP"
