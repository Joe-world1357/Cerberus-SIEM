"""Single-instance guard based on a local socket.

Two application instances sharing one SQLite database can produce confusing state.
Phase 1 starts a local server named after the current user; a second launch detects
it and exits instead of opening another window.
"""

from __future__ import annotations

from getpass import getuser

from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstanceGuard:
    """Owns a ``QLocalServer`` for the lifetime of the application."""

    def __init__(self, key: str | None = None) -> None:
        self._key = key or f"cerberus-siem-{getuser()}"
        self._server: QLocalServer | None = None

    @property
    def key(self) -> str:
        return self._key

    @property
    def is_acquired(self) -> bool:
        return self._server is not None and self._server.isListening()

    def acquire(self) -> bool:
        """Return ``True`` only for the first live instance.

        A socket that accepts a connection means another instance is running. A stale
        socket file is removed before listening.
        """
        probe = QLocalSocket()
        probe.connectToServer(self._key)
        if probe.waitForConnected(200):
            probe.disconnectFromServer()
            return False
        probe.abort()

        QLocalServer.removeServer(self._key)
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self._key):
            server.deleteLater()
            return False
        self._server = server
        return True

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server.deleteLater()
            self._server = None
        QLocalServer.removeServer(self._key)
