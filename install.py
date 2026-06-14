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
"""

clearskies_relay_dict = configobj.ConfigObj(StringIO(CLEARSKIES_RELAY_CONFIG))


class ClearSkiesRelayInstaller(ExtensionInstaller):
    def __init__(self):
        super().__init__(
            version="1.0.0",
            name="clearskies_relay",
            description="Relays weewx loop packets to a Unix socket for the Clear Skies API.",
            author="Clear Skies Contributors",
            author_email="",
            data_services="user.clearskies_relay.ClearSkiesLoopRelay",
            config=clearskies_relay_dict,
            files=[
                ("bin/user", ["bin/user/clearskies_relay.py"]),
            ],
        )
