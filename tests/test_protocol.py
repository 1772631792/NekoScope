"""协议解析回归测试。"""

from monitor.protocol import (
    AutoFramer,
    _aibus_request_ok,
    decode_frame,
    rtu_candidates,
)
from monitor.sim import _aibus_request, _fins_request, _fins_tcp, _modbus_tcp_request


def test_rtu_func5_no_fake_length_candidate():
    # 功能码 5 的 buf[2] 是地址高位，不应生成 5+buf[2] 的伪候选
    assert rtu_candidates(bytes([0x01, 0x05, 0xFF, 0, 0, 0, 0, 0])) == [8]


def test_rtu_func3_length_candidate():
    assert 5 + 10 in rtu_candidates(bytes([0x01, 0x03, 0x0A]))


def test_autoframer_waits_for_min_bytes():
    framer = AutoFramer()
    assert framer.feed(b"\x01") == []
    assert framer.kind == "auto"


def test_aibus_request_ok():
    frame = _aibus_request(0x01, 0x00, 0)
    assert _aibus_request_ok(frame)
    decoded = decode_frame(frame, "aibus")
    assert decoded.status == "OK"
    assert decoded.addr == 1


def test_fins_address_fields():
    req = _fins_tcp(_fins_request(0x02, 0x01, 0x10, 0x01, 0x01, b""))
    decoded = decode_frame(req, "fins")
    assert decoded.addr == 0x02
    assert decoded.role == "REQ"


def test_modbus_tcp_decode():
    frame = _modbus_tcp_request(1, 1, 3, b"\x00\x00\x00\x04")
    decoded = decode_frame(frame, "tcp")
    assert decoded.status == "OK"
    assert decoded.addr == 1
    assert decoded.func == 3


def test_text_gbk_fallback():
    # GBK 编码的中文文本行应能解码而非全是替换符
    raw = "温度正常".encode("gbk") + b"\r\n"
    decoded = decode_frame(raw, "text")
    assert "温度" in decoded.summary
