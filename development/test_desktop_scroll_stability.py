"""Real Tk regression using the same closed path as the frozen candidate."""
from pathlib import Path
import sys,tempfile,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from package_scroll_diagnostics import run
with tempfile.TemporaryDirectory(prefix='scs-scroll-') as folder:
    out=Path(folder)/'check'
    run(out)
    print((out/'results.json').read_text(encoding='utf-8'))
