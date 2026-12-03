# -*- coding: utf-8 -*-
"""Read DXGI adapter identity (LUID/vendor/device/memory) via ctypes COM. Read-only."""
import ctypes, json, sys
from ctypes import wintypes

class GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]

def guid_from_str(s):
    import uuid
    g = GUID()
    ctypes.memmove(g.b, uuid.UUID(s).bytes_le, 16)
    return g

IID_IDXGIFactory1 = guid_from_str("770aae78-f26f-4dba-a829-253c83d1b387")

class LUID(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", ctypes.c_long)]

class DXGI_ADAPTER_DESC1(ctypes.Structure):
    _fields_ = [
        ("Description", ctypes.c_wchar * 128),
        ("VendorId", wintypes.UINT),
        ("DeviceId", wintypes.UINT),
        ("SubSysId", wintypes.UINT),
        ("Revision", wintypes.UINT),
        ("DedicatedVideoMemory", ctypes.c_size_t),
        ("DedicatedSystemMemory", ctypes.c_size_t),
        ("SharedSystemMemory", ctypes.c_size_t),
        ("AdapterLuid", LUID),
        ("Flags", wintypes.UINT),
    ]

dxgi = ctypes.WinDLL("dxgi")
CreateDXGIFactory1 = dxgi.CreateDXGIFactory1
CreateDXGIFactory1.argtypes = [ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
CreateDXGIFactory1.restype = ctypes.c_long

factory = ctypes.c_void_p()
hr = CreateDXGIFactory1(ctypes.byref(IID_IDXGIFactory1), ctypes.byref(factory))
out = {"CreateDXGIFactory1_hr": hex(hr & 0xFFFFFFFF), "adapters": []}
if hr != 0:
    print(json.dumps(out, indent=2)); sys.exit(1)

vtbl = ctypes.cast(factory, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
EnumAdapters1 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))(vtbl[12])

i = 0
while True:
    adapter = ctypes.c_void_p()
    hr = EnumAdapters1(factory, i, ctypes.byref(adapter))
    if hr != 0:
        out["enum_stop_index"] = i
        out["enum_stop_hr"] = hex(hr & 0xFFFFFFFF)
        break
    avtbl = ctypes.cast(adapter, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    GetDesc1 = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(DXGI_ADAPTER_DESC1))(avtbl[10])
    desc = DXGI_ADAPTER_DESC1()
    hr2 = GetDesc1(adapter, ctypes.byref(desc))
    luid = (desc.AdapterLuid.HighPart << 32) | desc.AdapterLuid.LowPart
    if luid >= 2**63:
        luid -= 2**64
    out["adapters"].append({
        "index": i, "getdesc1_hr": hex(hr2 & 0xFFFFFFFF),
        "description": desc.Description,
        "vendor_id": hex(desc.VendorId), "device_id": hex(desc.DeviceId),
        "subsys_id": hex(desc.SubSysId), "revision": desc.Revision,
        "dedicated_video_memory": desc.DedicatedVideoMemory,
        "dedicated_system_memory": desc.DedicatedSystemMemory,
        "shared_system_memory": desc.SharedSystemMemory,
        "adapter_luid": luid, "adapter_luid_hex": hex(luid & 0xFFFFFFFFFFFFFFFF),
        "flags": hex(desc.Flags),
        "flags_software": bool(desc.Flags & 0x2),
    })
    # release adapter
    Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(avtbl[2])
    Release(adapter)
    i += 1
    if i > 16:
        break
ReleaseF = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
ReleaseF(factory)
print(json.dumps(out, indent=2, ensure_ascii=False))
