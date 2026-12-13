"""Compatibility entry point for the current workspace state/contrast suite."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('test_workspace_revision.py')), run_name='__main__')
