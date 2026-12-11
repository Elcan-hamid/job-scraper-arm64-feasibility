"""Synthetic native Credential Manager probe; no application credential targets."""
import ctypes
from ctypes import wintypes
import uuid


class Credential(ctypes.Structure):
    _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD),
                ('TargetName', wintypes.LPWSTR), ('Comment', wintypes.LPWSTR),
                ('LastWritten', wintypes.FILETIME), ('CredentialBlobSize', wintypes.DWORD),
                ('CredentialBlob', ctypes.POINTER(wintypes.BYTE)), ('Persist', wintypes.DWORD),
                ('AttributeCount', wintypes.DWORD), ('Attributes', ctypes.c_void_p),
                ('TargetAlias', wintypes.LPWSTR), ('UserName', wintypes.LPWSTR)]


def credential_round_trip():
    api = ctypes.WinDLL('advapi32.dll', use_last_error=True, winmode=0x800)
    api.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
    api.CredWriteW.restype = wintypes.BOOL
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(Credential))]
    api.CredReadW.restype = wintypes.BOOL
    api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    api.CredDeleteW.restype = wintypes.BOOL
    api.CredFree.argtypes = [ctypes.c_void_p]; api.CredFree.restype = None
    target = 'JobScraper.NativeFeasibility.Synthetic.' + uuid.uuid4().hex
    raw = b'synthetic-fixture-not-an-authentication-token'
    blob = (wintypes.BYTE * len(raw)).from_buffer_copy(raw)
    item = Credential(); item.Type = 1; item.TargetName = target
    item.Persist = 1; item.CredentialBlobSize = len(raw); item.CredentialBlob = blob
    item.UserName = 'Synthetic fixture'
    if not api.CredWriteW(ctypes.byref(item), 0): raise ctypes.WinError(ctypes.get_last_error())
    try:
        pointer = ctypes.POINTER(Credential)()
        if not api.CredReadW(target, 1, 0, ctypes.byref(pointer)): raise ctypes.WinError(ctypes.get_last_error())
        try: assert ctypes.string_at(pointer.contents.CredentialBlob, pointer.contents.CredentialBlobSize) == raw
        finally: api.CredFree(pointer)
    finally:
        if not api.CredDeleteW(target, 1, 0): raise ctypes.WinError(ctypes.get_last_error())
