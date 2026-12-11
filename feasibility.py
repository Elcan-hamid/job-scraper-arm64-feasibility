"""Isolated feasibility utilities; never imported by the application."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import urllib.request
import zipfile

ARM64 = 0xAA64
X64 = 0x8664


def pe_machine(path):
    with Path(path).open('rb') as stream:
        if stream.read(2) != b'MZ':
            raise ValueError('Not a PE binary: ' + Path(path).name)
        stream.seek(60)
        offset = struct.unpack('<I', stream.read(4))[0]
        stream.seek(offset)
        if stream.read(4) != b'PE\0\0':
            raise ValueError('Invalid PE signature: ' + Path(path).name)
        return struct.unpack('<H', stream.read(2))[0]


def verify_tree(directory, expected=ARM64):
    files = sorted(p for p in Path(directory).rglob('*') if p.suffix.lower() in ('.exe', '.dll', '.pyd'))
    if not files:
        raise ValueError('No native binaries found')
    wrong = [str(p.relative_to(directory)) for p in files if pe_machine(p) != expected]
    if wrong:
        raise ValueError('Foreign architecture binaries: ' + ', '.join(wrong[:20]))
    return len(files)


def native_windows(architecture):
    expected = {"arm64": ARM64, "x64": X64}[architecture]
    if sys.platform != 'win32' or struct.calcsize('P') != 8 or pe_machine(sys.executable) != expected:
        raise RuntimeError('Native matching Python/executable required; emulation is not allowed')
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32.dll', winmode=0x800, use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.IsWow64Process2.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.USHORT), ctypes.POINTER(wintypes.USHORT)]
    kernel.IsWow64Process2.restype = wintypes.BOOL
    process, host = wintypes.USHORT(), wintypes.USHORT()
    if not kernel.IsWow64Process2(kernel.GetCurrentProcess(), ctypes.byref(process), ctypes.byref(host)):
        raise ctypes.WinError(ctypes.get_last_error())
    if process.value != 0 or host.value != expected:
        raise RuntimeError('Native matching Windows required; emulation is not allowed')


def browser(lock_path, archive, destination):
    lock = json.loads(Path(lock_path).read_text())
    archive, destination = Path(archive), Path(destination)
    if not archive.exists():
        partial = archive.with_suffix('.partial')
        with urllib.request.urlopen(lock['url'], timeout=60) as response, partial.open('xb') as stream:
            while chunk := response.read(1024 * 1024):
                stream.write(chunk)
        partial.rename(archive)
    with archive.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if archive.stat().st_size != lock['size'] or digest != lock['sha256']:
        raise ValueError('Browser archive integrity mismatch; nothing extracted')
    if destination.exists():
        raise ValueError('Use a fresh browser extraction directory')
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            path = Path(info.filename)
            if path.is_absolute() or '..' in path.parts or ':' in info.filename or '\\' in info.filename:
                raise ValueError('Unsafe archive path')
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Archive symlinks forbidden')
        bundle.extractall(destination)
    count = verify_tree(destination)
    if pe_machine(destination / lock['executable']) != ARM64:
        raise ValueError('Browser is not native ARM64')
    print(json.dumps({'browser_version_expected': lock['version'], 'native_binaries': count, 'sha256': digest}))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--browser-lock', type=Path)
    cli.add_argument('--archive', type=Path)
    cli.add_argument('--destination', type=Path)
    cli.add_argument('--verify-tree', type=Path)
    cli.add_argument('--native', action='store_true')
    cli.add_argument('--architecture', choices=['arm64','x64'], default='arm64')
    args = cli.parse_args()
    if args.native:
        native_windows(args.architecture)
        if sys.version_info[:3] != (3, 14, 10):
            raise RuntimeError('Use standard CPython 3.14.10')
    elif args.verify_tree:
        print('ARM64 native binaries:', verify_tree(args.verify_tree, ARM64 if args.architecture=='arm64' else X64))
    else:
        browser(args.browser_lock, args.archive, args.destination)
