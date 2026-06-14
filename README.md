# weewx-clearskies-extension

weewx service extension that relays loop packets from the weewx engine to the [Clear Skies API](https://github.com/your-org/weewx-clearskies-api) via a Unix domain socket.

Part of the [Clear Skies](https://github.com/your-org/weewx-clearskies-stack) weather dashboard system.

## What it does

This extension runs inside the weewx process. On every loop packet, it serializes the packet as JSON and broadcasts it to all connected Unix socket clients. The Clear Skies API's direct adapter connects to this socket to receive real-time weather data for Server-Sent Events (SSE) streaming.

## Requirements

- weewx 5.x
- Clear Skies API configured with `[input] enabled = true`

## Installation

```bash
weectl extension install /path/to/weewx-clearskies-extension
systemctl restart weewx
```

This installs the extension and adds the following to `weewx.conf`:

- Adds `user.clearskies_relay.ClearSkiesLoopRelay` to `[Engine][[Services]]` `data_services`
- Adds a `[ClearSkiesLoopRelay]` section with the socket path

## Configuration

In `weewx.conf`:

```ini
[ClearSkiesLoopRelay]
    # Unix socket path — must match the API's [input] socket_path setting
    socket_path = /var/run/weewx-clearskies/loop.sock
```

The socket directory (`/var/run/weewx-clearskies/`) is created automatically on startup.

## Uninstallation

```bash
weectl extension uninstall clearskies_relay
systemctl restart weewx
```

## License

GPL v3 — see [LICENSE](LICENSE).
