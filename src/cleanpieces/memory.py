"""The most memory this program had."""
import ctypes


def peak():
    """the most memory this program had, in MB"""
    try:
        import ctypes; from ctypes import wintypes as w
        class M(ctypes.Structure): _fields_ = [('cb', w.DWORD), ('f', w.DWORD)] + [(k, ctypes.c_size_t) for k in ('peakws', 'ws', 'a', 'b', 'c', 'd', 'page', 'peakpage')]
        m = M(); m.cb = ctypes.sizeof(m); k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = w.HANDLE; f = k.K32GetProcessMemoryInfo; f.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD]; return round(m.peakpage / 1e6) if f(k.GetCurrentProcess(), ctypes.byref(m), m.cb) else None
    except (ImportError, AttributeError): import resource; return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3)
