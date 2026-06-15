"""Installer for the ClearSkiesLoopRelay weewx extension.

Install:  weectl extension install <path-to-this-directory>
Remove:   weectl extension uninstall clearskies_relay
"""

from io import StringIO

import configobj
from weewx.extensioninstaller import ExtensionInstaller


def loader():
    return ClearSkiesRelayInstaller()


CLEARSKIES_RELAY_CONFIG = """
[ClearSkiesLoopRelay]
    # Unix socket path for loop packet relay.
    # The Clear Skies API's direct adapter connects here.
    socket_path = /var/run/weewx-clearskies/loop.sock
    # Maximum concurrent client connections (default 8)
    # max_clients = 8
    # Group ownership for the socket file (default: weewx)
    # Must match a group the API user belongs to.
    # socket_group = weewx
"""

clearskies_relay_dict = configobj.ConfigObj(StringIO(CLEARSKIES_RELAY_CONFIG))


class ClearSkiesRelayInstaller(ExtensionInstaller):
    def __init__(self):
        super().__init__(
            version="1.1.0",
            name="clearskies_relay",
            description="Relays weewx loop packets to a Unix socket for the Clear Skies API.",
            author="Clear Skies Contributors",
            author_email="",
            restful_services="user.clearskies_relay.ClearSkiesLoopRelay",
            config=clearskies_relay_dict,
            files=[
                ("bin/user", ["bin/user/clearskies_relay.py"]),
            ],
        )
