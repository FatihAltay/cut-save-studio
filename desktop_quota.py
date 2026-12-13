"""Free desktop edition: no quotas, licences or Premium gates.

The former server-backed wallet was removed (backup: Yedek_KaldirmaOncesi_*).
These functions remain so existing call sites keep working unchanged.
Technical safety limits (pixel counts, decode checks) live elsewhere and stay.
"""


class QuotaError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def install(client=None):
    return None


def accept_source(path):
    return None


def has_desktop_pro(feature=None):
    return True


def register_derived(path, original):
    return None
