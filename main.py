import os
import json
import math
import statistics


def solve(data):
    ts = data["timestamps"]
    vs = data["values"]

    # keep input order (timestamps are strictly increasing, but be safe)
    pairs = sorted(zip(ts, vs))
    ts = [p[0] for p in pairs]
    vs = [p[1] for p in pairs]
    n = len(ts)

    # active readings: split on the largest gap in sorted values
    srt = sorted(vs)
    best = None
    for i in range(len(srt) - 1):
        if srt[i] <= 0:
            continue
        r = srt[i + 1] / srt[i]
        if best is None or r > best[0]:
            best = (r, srt[i], srt[i + 1])
    thr = None
    if best is not None and best[0] >= 1.5:
        thr = math.sqrt(best[1] * best[2])
    active_idx = [i for i, v in enumerate(vs) if (thr is None or v > thr)]
    A = [(ts[i], vs[i]) for i in active_idx]
    if not A:
        A = list(zip(ts, vs))
    ats = [a[0] for a in A]
    avs = [a[1] for a in A]
    nact = len(A)
    span_all = ats[-1] - ats[0] if nact else 0.0

    # insufficient_data: rules A and B
    if nact < 15 or span_all < 14:
        return {"label": "insufficient_data", "onset_time": None}

    # early baseline (first ~10 days of active readings)
    early_vals = [v for t, v in A if t <= ats[0] + 10]
    if len(early_vals) < 6:
        early_vals = [v for t, v in A[:6]]
    mu0 = statistics.median(early_vals)
    mad = statistics.median([abs(v - mu0) for v in early_vals]) or 1e-12
    sigma = 1.4826 * mad

    # smoothed series (causal 3-point median)
    smooth = [statistics.median(avs[max(0, i - 2):i + 1]) for i in range(nact)]

    # candidate onsets: elevation that persists for 14 days
    from collections import Counter
    freq = Counter()
    for mult in (1.5, 2.0, 2.5, 3.0):
        lowthr = mu0 + mult * sigma
        i = 0
        while i < nact:
            if smooth[i] > lowthr:
                j = i
                while j < nact and smooth[j] > lowthr:
                    j += 1
                if j - i >= 3:
                    t0 = A[i][0]
                    vals14 = [smooth[k] for k in range(i, nact) if A[k][0] <= t0 + 14]
                    if len(vals14) >= 5 and statistics.median(vals14) > lowthr:
                        if i > 0 and (A[i - 1][0] - A[0][0]) >= 10 and (A[-1][0] - A[i][0]) >= 14:
                            freq[i] += 1
                i = j if j > i else i + 1
            else:
                i += 1

    if freq:
        maxf = max(freq.values())
        dep = min(i for i, f in freq.items() if f == maxf)
    else:
        dep = None

    # rule C
    if dep is None:
        tail = 0
        for idx in range(nact - 1, -1, -1):
            if avs[idx] > mu0 + 3 * sigma:
                tail += 1
            else:
                break
        if 2 <= tail <= 5:
            first_tail_idx = nact - tail
            if first_tail_idx > 0:
                last_pre_time = ats[first_tail_idx - 1]
                first_tail_time = ats[first_tail_idx]
                mid = (last_pre_time + first_tail_time) / 2.0
                if ats[-1] - mid < 7:
                    return {"label": "insufficient_data", "onset_time": None}
        return {"label": "no_change", "onset_time": None}

    pre_vals = [v for t, v in A[:dep]]
    post_vals = [v for t, v in A[dep:]]
    xs = [t for t, v in A[dep:]]
    ys = post_vals
    npost = len(xs)
    mx = sum(xs) / npost
    my = sum(ys) / npost
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx > 0 else 0.0
    early_med = statistics.median(pre_vals)
    late_med = statistics.median(post_vals[-max(6, npost // 4):])

    if slope > 0.1:
        label = "sustained_rise"
    elif late_med > early_med + 2 * sigma:
        label = "step_stable"
    else:
        label = "spike_recovery"

    onset_time = (A[dep - 1][0] + A[dep][0]) / 2.0
    if onset_time < ts[0]:
        onset_time = ts[0]
    if onset_time > ts[-1]:
        onset_time = ts[-1]
    return {"label": label, "onset_time": onset_time}


def main():
    inp = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    outp = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outp, exist_ok=True)
    for fn in os.listdir(inp):
        if not fn.endswith(".in"):
            continue
        stem = fn[:-3]
        with open(os.path.join(inp, fn), encoding="utf-8") as f:
            data = json.load(f)
        res = solve(data)
        with open(os.path.join(outp, stem + ".out"), "w", encoding="utf-8") as f:
            json.dump(res, f, separators=(",", ":"))
            f.write("\n")


if __name__ == "__main__":
    main()
