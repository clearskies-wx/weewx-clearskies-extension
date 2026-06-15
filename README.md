# weewx-clearskies-extension

weewx service extension that relays loop packets from the weewx engine to the [Clear Skies API](https://github.com/inguy24/weewx-clearskies-api) via a Unix domain socket.

Part of the [Clear Skies](https://github.com/inguy24/weewx-clearskies-stack) weather dashboard system.

## What it does

This extension runs inside the weewx process. On every loop packet, it serializes the packet as JSON and broadcasts it to all connected Unix socket clients. The Clear Skies API's direct adapter connects to this socket to receive real-time weather data for Server-Sent Events (SSE) streaming.

## Requirements

- weewx 5.x
- Clear Skies API configured with `[input] mode = direct`

## Installation

```bash
weectl extension install /path/to/weewx-clearskies-extension
systemctl restart weewx
```

This installs the extension and adds the following to `weewx.conf`:

- Adds `user.clearskies_relay.ClearSkiesLoopRelay` to `[Engine][[Services]]` `restful_services`
- Adds a `[ClearSkiesLoopRelay]` section with the socket path and commented-out options

For complete installation instructions including directory setup, group membership, and verification, see `docs/procedures/install-weewx-extension.md` in the weather-belchertown meta repo.

## Configuration

In `weewx.conf`:

```ini
[ClearSkiesLoopRelay]
    # Unix socket path — must match the API's [input.direct] socket_path setting
    socket_path = /var/run/weewx-clearskies/loop.sock
    # Maximum concurrent client connections (default 8)
    # max_clients = 8
    # Group ownership for the socket file (default: weewx)
    # Must match a group the API user belongs to.
    # socket_group = weewx
```

| Option | Default | Description |
|--------|---------|-------------|
| `socket_path` | `/var/run/weewx-clearskies/loop.sock` | Unix socket path. Must match the API's `[input.direct] socket_path` setting. |
| `max_clients` | `8` | Maximum concurrent client connections. Excess connections are rejected immediately. |
| `socket_group` | `weewx` | Group ownership for the socket file. The API user must be a member of this group. |

## Security

- **Error isolation:** All exception paths in the event handler are caught and logged. The extension cannot crash the weewx engine — it degrades to "relay disabled" on any unrecoverable error.
- **Graceful startup failure:** If the socket cannot be created (permissions, invalid path), the extension disables itself and weewx continues normally.
- **Socket permissions:** The socket file is set to mode 0660 (`weewx:weewx`) after creation. Only the weewx user and weewx group can read/write.
- **Connection limit:** Configurable `max_clients` (default 8) prevents resource exhaustion from excessive connections.
- **No app-level auth:** Access control is filesystem-based (Unix socket permissions). No secrets are transmitted through the socket — only weewx observation data.
- **Accept loop resilience:** The accept thread handles unexpected exceptions without dying. Only a server socket close (normal shutdown) terminates the thread.
- **Clean shutdown:** The accept thread is joined with a 5-second timeout. All client sockets are closed. The socket file is removed.

## Permissions

The extension creates a Unix socket owned by `weewx:weewx` (mode 0660). The socket directory should be owned by `clearskies:weewx` (mode 0770).

The API process (running as `clearskies`) needs `weewx` group membership to connect:

```bash
sudo usermod -aG weewx clearskies
```

See [ADR-061](https://github.com/inguy24/weather-belchertown/blob/master/docs/decisions/ADR-061-filesystem-permissions-model.md) for the complete filesystem permissions model.

The socket directory (`/var/run/weewx-clearskies/`) should be created before starting weewx and persisted across reboots via tmpfiles.d:

```bash
sudo mkdir -p /var/run/weewx-clearskies
sudo chown clearskies:weewx /var/run/weewx-clearskies
sudo chmod 770 /var/run/weewx-clearskies

# Persist across reboots
echo 'd /var/run/weewx-clearskies 0770 clearskies weewx -' | sudo tee /etc/tmpfiles.d/weewx-clearskies.conf
```

## Uninstallation

```bash
weectl extension uninstall clearskies_relay
systemctl restart weewx
```

## License

GPL v3 — see [LICENSE](LICENSE).
