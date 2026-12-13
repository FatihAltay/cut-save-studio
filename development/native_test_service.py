"""Bind native UI acceptance to private preference/queue files (no service since the free edition)."""
from pathlib import Path


def install(root):
    import platform_compat
    root = Path(root)
    state = root / 'state'; state.mkdir(parents=True, exist_ok=True)
    platform_compat.modern_preference_file = lambda name: state / name
