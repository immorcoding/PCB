"""Shared bits of the runners: the process's peak memory (Windows), a JSON result, the time base."""
import ctypes, json, os, time
from ctypes import wintypes

T0 = time.time()


class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def peak_mb():
    p = PMC()
    p.cb = ctypes.sizeof(PMC)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    k.K32GetProcessMemoryInfo.restype = wintypes.BOOL
    k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(p), p.cb)
    return {"peak_working_set_mb": round(p.PeakWorkingSetSize / 2 ** 20, 1), "peak_pagefile_mb": round(p.PeakPagefileUsage / 2 ** 20, 1)}


def now():
    return round(time.time() - T0, 2)


def say(*a):
    print("[%8.2f]" % (time.time() - T0), *a, flush=True)


HIGH_FIXED = {"model1": 120, "model2": 120}     # gain variables fixed at 1 (the high-priority balls): out = -obj - this


def out_of(model, obj):
    return None if obj is None else round(-obj - HIGH_FIXED.get(model, 120), 3)


def dump(path, d):
    json.dump(d, open(path, "w"), indent=1, default=str)
