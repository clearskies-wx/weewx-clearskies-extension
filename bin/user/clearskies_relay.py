"""weewx service extension — ClearSkiesLoopRelay.

Hooks NEW_LOOP_PACKET in the weewx engine process and broadcasts each packet
as a JSON line to all connected Unix-socket clients.  The API's DirectAdapter
(weewx_clearskies_api/sse/direct_adapter.py) connects to this socket.

This file runs inside the weewx process where weewx is already on sys.path.
Do not import it from the API or any other service.

Install via:  weectl extension install <path-to-weewx-clearskies-extension>
"""

from __future__ import annotations

import contextlib
import grp
import json
import logging
import os
import socket
import threading
from typing import Any

import weewx
import weewx.engine

logger = logging.getLogger(__name__)

_DEFAULT_SOCKET_PATH = "/var/run/weewx-clearskies/loop.sock"
_DEFAULT_MAX_CLIENTS = 8
_DEFAULT_SOCKET_GROUP = "weewx"


class ClearSkiesLoopRelay(weewx.engine.StdService):
    """Weewx service that relays loop packets to a Unix domain socket.

    Each connected client receives newline-terminated JSON lines, one per
    loop packet.  The accept loop runs in a daemon thread so it does not
    block the weewx engine loop.
    """

    def __init__(self, engine: Any, config_dict: Any) -> None:  # noqa: ANN401
        super().__init__(engine, config_dict)

        relay_conf = config_dict.get("ClearSkiesLoopRelay", {})
        self._socket_path: str = str(relay_conf.get("socket_path", _DEFAULT_SOCKET_PATH)).strip()
        self._max_clients: int = int(relay_conf.get("max_clients", _DEFAULT_MAX_CLIENTS))
        self._socket_group: str = str(relay_conf.get("socket_group", _DEFAULT_SOCKET_GROUP)).strip()

        self._clients: list[socket.socket] = []
        self._lock = threading.Lock()
        self._server_socket: socket.socket | None = None
        self._accept_thread: threading.Thread | None = None
        self._running = False
        self._disabled = False

        try:
            self._start_server()
            self.bind(weewx.NEW_LOOP_PACKET, self.on_new_loop_packet)
        except Exception as exc:
            logger.error(
                "ClearSkiesLoopRelay failed to start (socket_path=%s): %s "
                "— relay is disabled; weewx will continue without loop packet relay",
                self._socket_path, exc,
            )
            self._disabled = True

    # ------------------------------------------------------------------
    # Server lifecycle
    # ------------------------------------------------------------------

    def _start_server(self) -> None:
        sock_dir = os.path.dirname(self._socket_path)
        if sock_dir:
            os.makedirs(sock_dir, mode=0o770, exist_ok=True)
            try:
                os.chmod(sock_dir, 0o770)
            except OSError as exc:
                logger.warning("Could not set directory permissions on %s: %s", sock_dir, exc)

        if os.path.exists(self._socket_path):
            os.unlink(self._socket_path)

        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.settimeout(1.0)
        server.bind(self._socket_path)

        try:
            os.chmod(self._socket_path, 0o660)
        except OSError as exc:
            logger.warning("Could not set socket file permissions on %s: %s", self._socket_path, exc)

        try:
            gid = grp.getgrnam(self._socket_group).gr_gid
            os.chown(self._socket_path, -1, gid)
        except (KeyError, OSError) as exc:
            logger.warning(
                "Could not set socket group to '%s' on %s: %s",
                self._socket_group, self._socket_path, exc,
            )

        server.listen(8)
        self._server_socket = server
        self._running = True

        self._accept_thread = threading.Thread(
            target=self._accept_loop, daemon=True, name="clearskies-relay-accept"
        )
        self._accept_thread.start()
        logger.info(
            "ClearSkiesLoopRelay listening on %s (mode=0660, group=%s)",
            self._socket_path, self._socket_group,
        )

    def _accept_loop(self) -> None:
        """Accept incoming connections until _running is cleared."""
        assert self._server_socket is not None
        while self._running:
            try:
                conn, _ = self._server_socket.accept()
            except TimeoutError:
                continue
            except OSError:
                if not self._running:
                    break
                logger.warning("OSError in accept loop (will retry)", exc_info=True)
                continue
            except Exception as exc:
                logger.error("Unexpected error in accept loop: %s", exc)
                continue
            try:
                with self._lock:
                    if len(self._clients) >= self._max_clients:
                        logger.warning(
                            "Connection limit reached (%d); rejecting new client",
                            self._max_clients,
                        )
                        with contextlib.suppress(OSError):
                            conn.close()
                        continue
                    self._clients.append(conn)
                logger.debug("Client connected (%d total)", len(self._clients))
            except Exception as exc:
                logger.error("Error handling accepted connection: %s", exc)
                with contextlib.suppress(OSError):
                    conn.close()

    # ------------------------------------------------------------------
    # Event handler
    # ------------------------------------------------------------------

    def on_new_loop_packet(self, event: Any) -> None:  # noqa: ANN401
        """Serialize the loop packet and broadcast to all connected clients."""
        if self._disabled:
            return
        try:
            try:
                line = (json.dumps(event.packet) + "\n").encode()
            except (TypeError, ValueError) as exc:
                logger.warning("Could not serialize loop packet: %s", exc)
                return

            dead: list[socket.socket] = []
            with self._lock:
                for client in self._clients:
                    try:
                        client.sendall(line)
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        dead.append(client)
                for client in dead:
                    self._clients.remove(client)
                    with contextlib.suppress(OSError):
                        client.close()

            if dead:
                logger.debug("Removed %d dead client(s)", len(dead))
        except Exception as exc:
            logger.error("ClearSkiesLoopRelay error in on_new_loop_packet: %s", exc)

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------

    def shutDown(self) -> None:  # noqa: N802 -- weewx naming convention
        """Stop accepting connections and close all client sockets."""
        if self._disabled:
            logger.info("ClearSkiesLoopRelay was disabled — nothing to shut down")
            return

        self._running = False

        if self._server_socket is not None:
            with contextlib.suppress(OSError):
                self._server_socket.close()

        if self._accept_thread is not None:
            self._accept_thread.join(timeout=5.0)
            if self._accept_thread.is_alive():
                logger.warning("Accept thread did not exit within 5 seconds")

        with self._lock:
            for client in self._clients:
                with contextlib.suppress(OSError):
                    client.close()
            self._clients.clear()

        if os.path.exists(self._socket_path):
            try:
                os.unlink(self._socket_path)
            except OSError as exc:
                logger.warning("Could not remove socket file %s: %s", self._socket_path, exc)

        logger.info("ClearSkiesLoopRelay stopped")
