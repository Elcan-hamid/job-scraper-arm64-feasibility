"""Prepare only the bundled synthetic runtime's architecture-specific browser."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
# -I intentionally excludes cwd/PYTHONPATH; trust only this checked-out script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from feasibility import ARM64, X64, browser, verify_tree

cli = argparse.ArgumentParser()
cli.add_argument('--architecture', choices=['arm64','x64'], required=True)
cli.add_argument('--run', type=Path, required=True)
args = cli.parse_args()
root = Path(__file__).parent
output = args.run / 'browser'
if args.architecture == 'arm64':
    browser(root / 'browser-candidate.json', args.run / 'browser.zip', output)
    config = {'version':'159.0.8154.0','executable':'chrome-win/chrome.exe','source':'official-snapshot-1739898'}
else:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        executable = Path(pw.chromium.executable_path)
        if not executable.is_file(): raise RuntimeError('Pinned Playwright browser missing')
        shutil.copytree(executable.parent, output / 'chrome-win')
    verify_tree(output, X64)
    config = {'version':'159.0.8154.6','executable':'chrome-win/chrome.exe','source':'playwright-1.65.2-chromium-1255'}
(output / 'browser-config.json').write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')
