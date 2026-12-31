"""stand-in: the compiled object store is not built (the fit reads its tracks and patches from files here)"""
def object_reference(r): return {"uuid": r.get("uuid"), "version": r.get("version")}
def __getattr__(n):
    if n.startswith("__"): raise AttributeError(n)
    return type(n, (Exception,), {})
