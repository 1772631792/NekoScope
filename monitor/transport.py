"""网络数据源：统一 data_received(时间戳, 字节) / send / stop 接口。"""

from __future__ import annotations

import socket
import time

from PySide6.QtCore import QMutex, QThread, Signal

# 工作线程侧聚合字节后再发信号：串口 115200 下原本每秒约 1000 次 signal，
# 每次都在 GUI 线程排队执行整条分帧/解码链路；聚合后降到约 120 次/秒。
AGGREGATE_INTERVAL_S = 0.008
AGGREGATE_CHUNKS = 64


class BaseTransport(QThread):
    data_received = Signal(float, object)
    error_occurred = Signal(str)
    connected = Signal()
    disconnected = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True
        self._mutex = QMutex()
        self._sock: socket.socket | None = None
        self._emit_buf: list[bytes] = []
        self._last_emit = 0.0
        # 模拟源需要精确的逐帧到达时间（周期统计依赖它），不做字节聚合。
        self.aggregate = True

    def send(self, data: bytes) -> bool:
        return False

    def stop(self) -> bool:
        """停止线程；返回 True 表示线程已结束，False 表示超时仍在运行。

        deleteLater 由这里统一管理：wait 成功则立即安排，超时则等 finished 信号，
        避免在 QThread 仍在运行时析构导致崩溃。
        """

        self._running = False
        self.requestInterruption()
        self._close_socket()
        # 先连 finished，覆盖 wait 超时的情况（线程稍后才结束）。
        self.finished.connect(self.deleteLater)
        finished = self.wait(2500)
        if finished:
            # wait 成功时 finished 可能已经发出过，连接已来不及触发，补一次。
            self.deleteLater()
        return finished

    def _socket_lock(self):
        return _QMutexLocker(self._mutex)

    def _set_socket(self, sock: socket.socket | None) -> None:
        with self._socket_lock():
            self._sock = sock

    def _close_socket(self) -> None:
        with self._socket_lock():
            sock = self._sock
            self._sock = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def _fail(self, message: str) -> None:
        if self._running:
            self.error_occurred.emit(message)

    def _emit(self, chunk: bytes) -> None:
        if not chunk:
            return
        if not self.aggregate:
            self.data_received.emit(time.time(), chunk)
            return
        self._emit_buf.append(chunk)
        now = time.monotonic()
        if (len(self._emit_buf) >= AGGREGATE_CHUNKS
                or self._last_emit <= 0
                or now - self._last_emit >= AGGREGATE_INTERVAL_S):
            self._flush_emit()

    def _flush_emit(self) -> None:
        if not self._emit_buf:
            return
        data = b"".join(self._emit_buf)
        self._emit_buf.clear()
        self._last_emit = time.monotonic()
        self.data_received.emit(time.time(), data)


class _QMutexLocker:
    """QMutex 的上下文管理器，QMutex 本身不支持 with 协议。"""

    def __init__(self, mutex: QMutex):
        self._mutex = mutex

    def __enter__(self):
        self._mutex.lock()
        return self

    def __exit__(self, *_args):
        self._mutex.unlock()
        return False


class TcpClientTransport(BaseTransport):
    def __init__(self, host: str, port: int, parent=None):
        super().__init__(parent)
        self.host = host
        self.port = port

    def send(self, data: bytes) -> bool:
        with self._socket_lock():
            sock = self._sock
            if sock is None:
                return False
            try:
                sock.sendall(data)
                return True
            except OSError as exc:
                self._fail(str(exc))
                return False

    def run(self) -> None:
        try:
            sock = socket.create_connection((self.host, self.port), timeout=3.0)
        except OSError as exc:
            self._fail(f"连接 {self.host}:{self.port} 失败：{exc}")
            return
        sock.settimeout(0.2)
        self._set_socket(sock)
        self.connected.emit()
        while self._running and not self.isInterruptionRequested():
            try:
                chunk = sock.recv(8192)
            except socket.timeout:
                continue
            except OSError:
                break
            if not chunk:
                break
            self._emit(chunk)
        self._flush_emit()
        self._close_socket()
        if self._running:
            self._fail("对端已关闭连接")
        self.disconnected.emit()


class TcpServerTransport(BaseTransport):
    def __init__(self, port: int, host: str = "0.0.0.0", parent=None):
        super().__init__(parent)
        self.host = host or "0.0.0.0"
        self.port = port
        self._client: socket.socket | None = None

    def send(self, data: bytes) -> bool:
        with self._socket_lock():
            client = self._client
            if client is None:
                return False
            try:
                client.sendall(data)
                return True
            except OSError as exc:
                self._fail(str(exc))
                return False

    def stop(self) -> bool:
        with self._socket_lock():
            client = self._client
            self._client = None
        if client is not None:
            try:
                client.close()
            except OSError:
                pass
        return super().stop()

    def run(self) -> None:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.settimeout(0.2)
        try:
            server.bind((self.host, self.port))
            server.listen(1)
        except OSError as exc:
            server.close()
            self._fail(f"TCP 端口 {self.port} 监听失败：{exc}")
            return
        self._set_socket(server)
        self.connected.emit()

        while self._running and not self.isInterruptionRequested():
            try:
                client, _addr = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            client.settimeout(0.2)
            with self._socket_lock():
                self._client = client
            while self._running and not self.isInterruptionRequested():
                try:
                    chunk = client.recv(8192)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                self._emit(chunk)
            with self._socket_lock():
                if self._client is client:
                    self._client = None
            try:
                client.close()
            except OSError:
                pass

        self._flush_emit()
        self._close_socket()
        self.disconnected.emit()
