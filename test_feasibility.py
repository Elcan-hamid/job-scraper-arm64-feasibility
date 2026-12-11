import importlib.util
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('feasibility', Path(__file__).with_name('feasibility.py'))
f = importlib.util.module_from_spec(spec); spec.loader.exec_module(f)


def binary(path, machine):
    data = bytearray(100)
    data[:2] = b'MZ'; struct.pack_into('<I', data, 60, 80)
    data[80:84] = b'PE\0\0'; struct.pack_into('<H', data, 84, machine)
    path.write_bytes(data)


class TestFeasibility(unittest.TestCase):
    def test_arm64_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); binary(root / 'probe.exe', f.ARM64)
            self.assertEqual(f.verify_tree(root), 1)

    def test_mixed_architectures_rejected(self):
        for machine in (f.X64, 0x14c, 0xA641):
            with self.subTest(machine=machine), tempfile.TemporaryDirectory() as temp:
                root = Path(temp); binary(root / 'probe.exe', f.ARM64); binary(root / 'foreign.dll', machine)
                with self.assertRaisesRegex(ValueError, 'Foreign architecture'): f.verify_tree(root)

    def test_invalid_or_empty_tree_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError): f.verify_tree(root)
            (root / 'bad.exe').write_bytes(b'not a binary')
            with self.assertRaises(ValueError): f.verify_tree(root)

    def test_native_guard_rejects_x64_before_any_build(self):
        with patch.object(f, 'pe_machine', return_value=f.X64):
            with self.assertRaisesRegex(RuntimeError, 'emulation is not allowed'): f.native_windows('arm64')

    def test_runtime_fixture_routes_before_navigation(self):
        import ast
        text = Path(__file__).with_name('runtime_probe.py').read_text()
        ast.parse(text)
        self.assertLess(text.index("context.route('**/*'"), text.index("page.goto("))
        self.assertNotIn('ignore_https_errors', text)
        self.assertNotIn('license_trust', text)

    def test_archive_traversal_rejected(self):
        import hashlib, json, zipfile
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); archive = root / 'browser.zip'
            with zipfile.ZipFile(archive, 'w') as z: z.writestr('../escape.exe', b'synthetic')
            data = archive.read_bytes(); lock = root / 'lock.json'
            lock.write_text(json.dumps({'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}))
            with self.assertRaisesRegex(ValueError, 'Unsafe archive path'): f.browser(lock, archive, root / 'extracted')
            self.assertFalse((root / 'escape.exe').exists())

    def test_native_build_has_no_browser_download_or_production_packaging(self):
        script = Path(__file__).with_name('Build-Feasibility.ps1').read_text()
        self.assertIn('--require-hashes', script)
        self.assertLess(script.index('--native'), script.index('-m venv'))
        self.assertIn("if ($Architecture -eq 'x64')", script)
        self.assertNotIn('from src.', Path(__file__).with_name('runtime_probe.py').read_text())
        self.assertNotIn('packaging/build.ps1', script)
        self.assertNotIn('sign_release', script)

    def test_isolated_helper_entry_points_can_import_sibling(self):
        import subprocess
        for name in ('prepare_browser.py', 'package_evidence.py'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                result = subprocess.run([sys.executable, '-I', str(Path(__file__).with_name(name).resolve()), '--help'], cwd=temp, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('usage:', result.stdout)

    def test_sqlite_fixture_releases_file_before_cleanup(self):
        import runtime_probe
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'fixture.sqlite'
            runtime_probe.sqlite_round_trip(path)
            renamed = path.with_name('renamed.sqlite')
            path.rename(renamed)
            renamed.unlink()
            self.assertFalse(renamed.exists())

    def test_archive_hash_checked_before_extraction(self):
        import hashlib, json
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); archive = root / 'browser.zip'; archive.write_bytes(b'bad')
            lock = root / 'lock.json'; lock.write_text(json.dumps({'size': 3, 'sha256': hashlib.sha256(b'good').hexdigest()}))
            with self.assertRaisesRegex(ValueError, 'integrity mismatch'): f.browser(lock, archive, root / 'extracted')
            self.assertFalse((root / 'extracted').exists())


if __name__ == '__main__': unittest.main()
