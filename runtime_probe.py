"""Synthetic runtime only: no production trust, accounts, profiles or live requests."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import uuid

from feasibility import native_windows


def sqlite_round_trip(path):
    from contextlib import closing
    import sqlite3
    # SQLite's transaction context does not close the connection on Windows.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE fixture (value TEXT)')
        db.execute('INSERT INTO fixture VALUES (?)', ('synthetic',))
        assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--architecture', choices=['arm64','x64'], required=True)
    cli.add_argument('--browser', type=Path)
    cli.add_argument('--report', type=Path, required=True)
    args = cli.parse_args()
    native_windows(args.architecture)
    import sqlite3
    import psutil
    import pandas as pd
    import httpx
    from docx import Document
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from PySide6.QtWidgets import QApplication, QLabel
    from playwright.sync_api import sync_playwright
    from credential_fixture import credential_round_trip
    app = QApplication.instance() or QApplication([])
    widget = QLabel('ARM64 synthetic fixture'); widget.show(); app.processEvents(); widget.close()
    key = Ed25519PrivateKey.generate()
    key.public_key().verify(key.sign(b'synthetic'), b'synthetic')
    with tempfile.TemporaryDirectory(prefix='jobscraper-arm64-fixture-') as temp:
        folder = Path(temp)
        sqlite_round_trip(folder / 'fixture.sqlite')
        pd.DataFrame([{'email': 'synthetic@example.invalid'}]).to_excel(folder / 'fixture.xlsx', index=False)
        assert pd.read_excel(folder / 'fixture.xlsx').iloc[0]['email'] == 'synthetic@example.invalid'
        document = Document(); document.add_paragraph('synthetic'); document.save(folder / 'fixture.docx')
        assert Document(folder / 'fixture.docx').paragraphs[0].text == 'synthetic'
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={'synthetic': True}))) as client:
        assert client.get('https://example.invalid').json()['synthetic']
    credential_round_trip()
    base = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
    browser_root = base / 'browser'
    if not getattr(sys, 'frozen', False):
        browser_root = args.browser
    config = json.loads((browser_root / 'browser-config.json').read_text(encoding='utf-8'))
    executable = browser_root / config['executable']
    forbidden = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=str(executable), headless=True)
        try:
            assert browser.version == config['version'], browser.version
            context = browser.new_context(accept_downloads=False)
            def route_request(route):
                if route.request.url == 'https://fixture.invalid/':
                    route.fulfill(status=200, content_type='text/html', body="""<h1>Fixture</h1><button onclick="document.querySelector('h1').textContent='Page 2'">Next</button><a href="mailto:synthetic@example.invalid">Contact</a>""")
                else:
                    forbidden.append(route.request.url); route.abort()
            context.route('**/*', route_request)
            page = context.new_page(); page.goto('https://fixture.invalid/')
            assert page.locator('h1').inner_text() == 'Fixture'
            page.get_by_role('button', name='Next').click()
            assert page.locator('h1').inner_text() == 'Page 2'
            assert page.locator('a').get_attribute('href') == 'mailto:synthetic@example.invalid'
            assert not forbidden, 'Unexpected request blocked'
            context.close()
        finally:
            browser.close()
    result = {'status': 'passed', 'frozen': bool(getattr(sys, 'frozen', False)), 'architecture': args.architecture, 'browser': config['version'], 'qt': 'passed', 'exports': 'passed', 'sqlite': 'passed', 'ed25519': 'passed', 'credential_manager': 'passed', 'external_requests': 0, 'rss': psutil.Process().memory_info().rss}
    args.report.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
