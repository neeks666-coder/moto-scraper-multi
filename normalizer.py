def clamp_bounds(d: dict, bounds: dict) -> dict:
    out = dict(d)
    for k, lim in bounds.items():
        if k in out and out[k] is not None:
            lo, hi = lim
            if not (lo <= out[k] <= hi):
                out[k] = None
    return out
