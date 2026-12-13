"""Local synthetic acceptance runner. Does not access production or install tools."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).absolute().parents[1]
OUT = ROOT / 'development/test-outputs/content-acceptance'
OUT.mkdir(parents=True, exist_ok=True)
scripts = sys.argv[1:] or [
    'test_source_target_matrix.py', 'test_upload_admission.py',
    'test_output_budget_boundaries.py', 'test_output_policy.py',
    'test_storage_capacity.py', 'test_web_queue_cancel.py',
    'test_portable_project.py', 'test_workflow_completion.py',
    'test_web_editor.py', 'test_conversion_project_settings.py',
    'test_conversion_matrix.py',
]
results = []
for name in scripts:
    start = time.monotonic()
    with (OUT / (name + '.log')).open('w', encoding='utf-8') as log:
        try:
            result = subprocess.run([sys.executable, str(ROOT/'development'/name)], cwd=ROOT,
                                    stdout=log, stderr=subprocess.STDOUT, timeout=600,
                                    env={**os.environ, 'PYTHONIOENCODING':'utf-8'})
            code = result.returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
    results.append({'script': name, 'exit': code, 'seconds': round(time.monotonic()-start, 2)})
    (OUT/'results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(results[-1]), flush=True)
sys.exit(any(row['exit'] != 0 for row in results))
