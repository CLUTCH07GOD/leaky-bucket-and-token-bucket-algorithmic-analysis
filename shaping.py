"""Token bucket and leaky bucket traffic-shaping simulators.

Used by app.py (the Streamlit page). The functions are the same ones as in the notebook
CN_Group5_Traffic_Shaping.ipynb. Units: bytes, seconds, bytes per second.
"""
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

EPS = 1e-9


def token_bucket(packets, rate, capacity, initial_tokens=None, queue_limit=None):
    """Simulate a token bucket shaper.
    packets        : list of (arrival_time, size)
    rate           : token generation rate (bytes/s)
    capacity       : bucket size (bytes)
    initial_tokens : tokens at time 0 (default: full bucket)
    queue_limit    : maximum bytes allowed to wait in the queue (None = unlimited)
    """
    if rate <= 0 or capacity <= 0:
        raise ValueError("rate and capacity must be positive")
    if initial_tokens is not None and initial_tokens < 0:
        raise ValueError("initial tokens cannot be negative")
    if any(t < 0 or s <= 0 for t, s in packets):
        raise ValueError("arrival times must be >= 0 and packet sizes must be > 0")

    tokens = capacity if initial_tokens is None else min(initial_tokens, capacity)
    last_t = 0.0          # time when `tokens` was last updated
    free_at = 0.0         # time when the link is free for the next packet
    waiting = []          # (start time, size) of accepted packets, used for the queue limit
    records = []

    for no, (arrival, size) in enumerate(sorted(packets), start=1):
        rec = {"no": no, "arrival": arrival, "size": size, "tokens": None, "tokens_left": None,
               "start": None, "finish": None, "wait": None, "status": "Dropped", "note": ""}
        records.append(rec)

        if size > capacity:                                   # can never get enough tokens
            rec["note"] = "larger than bucket"
            continue
        if queue_limit is not None:
            queued = sum(s for start, s in waiting if start > arrival + EPS)
            if queued + size > queue_limit:                   # queue is full
                rec["note"] = "queue full"
                continue

        t = max(arrival, free_at)                             # packet reaches the head of the queue
        tokens = min(capacity, tokens + rate * (t - last_t))  # refill the bucket up to time t
        if tokens >= size - EPS:
            start = t                                         # enough tokens: send now
        else:
            start = t + (size - tokens) / rate                # wait for the missing tokens
            tokens = min(capacity, tokens + rate * (start - t))
        rec["tokens"] = tokens                                # tokens available when it leaves
        tokens = max(0.0, tokens - size)                      # the packet uses up its tokens
        last_t = start
        finish = start                                        # a packet with enough tokens leaves instantly
        free_at = finish
        waiting.append((start, size))
        rec.update(tokens_left=tokens, start=start, finish=finish, wait=start - arrival,
                   status="Immediate" if start - arrival <= EPS else "Delayed")
    return records


def show_table(records):
    print(f"{'No':>3} {'Arrival':>8} {'Size':>6} {'Tokens':>8} {'Status':<10} {'Departure':>10} {'Wait':>7}")
    for r in records:
        if r["status"] == "Dropped":
            print(f"{r['no']:>3} {r['arrival']:>8.2f} {r['size']:>6} {'-':>8} {'DROPPED':<10} {'-':>10} {'-':>7}   ({r['note']})")
        else:
            print(f"{r['no']:>3} {r['arrival']:>8.2f} {r['size']:>6} {r['tokens']:>8.0f} {r['status'].upper():<10} {r['start']:>10.2f} {r['wait']:>7.2f}")

def summarize(records):
    sent = [r for r in records if r["status"] != "Dropped"]
    imm = [r for r in sent if r["status"] == "Immediate"]
    waits = [r["wait"] for r in sent]
    first = min(r["arrival"] for r in records)
    last = max([r["finish"] for r in sent] or [first])
    return {"packets": len(records), "immediate": len(imm), "delayed": len(sent) - len(imm),
            "dropped": len(records) - len(sent),
            "loss_pct": 100 * (len(records) - len(sent)) / len(records),
            "avg_wait": float(np.mean(waits)) if waits else 0.0,
            "max_wait": max(waits) if waits else 0.0,
            "immediate_pct": 100 * sum(r["size"] for r in imm) / sum(r["size"] for r in records),
            "throughput": sum(r["size"] for r in sent) / max(last - first, EPS)}

def check_conformance(records, rate, capacity):
    """The shaped output must obey: bytes sent in any interval <= capacity + rate * interval length."""
    sent = [r for r in records if r["status"] != "Dropped"]
    for i in range(len(sent)):
        total = 0
        for j in range(i, len(sent)):
            total += sent[j]["size"]
            assert total <= capacity + rate * (sent[j]["start"] - sent[i]["start"]) + 1e-6, "output violates the token bucket limit"


def leaky_bucket(packets, rate, capacity):
    """Leaky bucket: the bucket holds at most `capacity` bytes and leaks at `rate` bytes/s."""
    if rate <= 0 or capacity <= 0:
        raise ValueError("rate and capacity must be positive")
    level, last_t = 0.0, 0.0       # bytes in the bucket, time of last update
    records = []
    for no, (arrival, size) in enumerate(sorted(packets), start=1):
        level = max(0.0, level - rate * (arrival - last_t))      # the bucket leaks while time passes
        last_t = arrival
        rec = {"no": no, "arrival": arrival, "size": size, "start": None, "finish": None,
               "wait": None, "status": "Dropped", "note": ""}
        if size > capacity or level + size > capacity:           # does not fit: overflow
            rec["note"] = "bucket full"
        else:
            wait = level / rate                                  # time to leak what is ahead of it
            rec.update(start=arrival + wait, finish=arrival + wait + size / rate, wait=wait,
                       status="Immediate" if wait <= EPS else "Delayed")
            level += size
        records.append(rec)
    return records


def constant_traffic(avg_rate, size, duration):
    """One packet every size/avg_rate seconds."""
    gap = size / avg_rate
    return [(i * gap, size) for i in range(int(duration / gap))]

def bursty_traffic(avg_rate, burst_packets, size, duration, spacing=0.01):
    """Bursts of `burst_packets` packets sent `spacing` seconds apart; the idle time between bursts
    is chosen so that the average rate equals `avg_rate`."""
    period = burst_packets * size / avg_rate
    packets, t = [], 0.0
    while t < duration - EPS:
        packets += [(t + k * spacing, size) for k in range(burst_packets)]
        t += period
    return packets

def output_rate(records, window=1.0, dt=0.01):
    """Output rate (bytes/s) averaged over a sliding window, used to measure the peak output rate."""
    sent = [r for r in records if r["status"] != "Dropped"]
    if not sent:
        return np.zeros(1), np.zeros(1)
    bins = np.zeros(max(int(max(r["finish"] for r in sent) / dt) + 2, int(window / dt) + 1))
    for r in sent:
        a, b = r["start"], r["finish"]
        if b - a < dt:
            bins[int(a / dt)] += r["size"]
        else:
            for i in range(int(a / dt), int(b / dt) + 1):
                lo, hi = max(a, i * dt), min(b, (i + 1) * dt)
                if hi > lo:
                    bins[i] += r["size"] * (hi - lo) / (b - a)
    smooth = np.convolve(bins, np.ones(int(window / dt)), mode="same") / window
    return np.arange(len(bins)) * dt, smooth

def metrics(records):
    m = summarize(records)
    m["peak_rate"] = float(output_rate(records)[1].max())
    return m


# ---------------------------------------------------------------- graphs for the web page
def figure_token_bucket(records, rate, capacity, initial=None):
    """Token level over time (top) and packet timeline (bottom)."""
    sent = [r for r in records if r["status"] != "Dropped"]
    t_prev, level = 0.0, (capacity if initial is None else initial)
    points = [(0.0, level)]
    for r in sent:
        full_at = t_prev + (capacity - level) / rate
        if full_at < r["start"]:
            points.append((full_at, capacity))
        points.append((r["start"], r["tokens"]))
        points.append((r["start"], r["tokens_left"]))
        t_prev, level = r["start"], r["tokens_left"]
    points.append((t_prev + 1.0, min(capacity, level + rate * 1.0)))
    px, py = zip(*points)

    n = len(records)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5.2 + min(n, 40) * 0.06), sharex=True,
                                 gridspec_kw={"height_ratios": [1, 1.2]})
    a1.plot(px, py, color="tab:blue", label="tokens in bucket")
    a1.axhline(capacity, color="gray", linestyle="--", linewidth=1, label=f"capacity = {capacity:g}")
    imm = [r for r in sent if r["status"] == "Immediate"]
    dly = [r for r in sent if r["status"] == "Delayed"]
    a1.scatter([r["start"] for r in imm], [r["tokens"] for r in imm], color="green", zorder=3, label="sent immediately")
    a1.scatter([r["start"] for r in dly], [r["tokens"] for r in dly], color="red", marker="v", zorder=3, label="sent after waiting")
    a1.set_ylabel("tokens (bytes)"); a1.legend(fontsize=8, loc="upper right"); a1.grid(alpha=0.3)
    a1.set_title("Tokens in the bucket")

    for r in records:
        if r["status"] == "Dropped":
            a2.scatter(r["arrival"], r["no"], color="black", marker="X", zorder=3)
        else:
            colour = "green" if r["status"] == "Immediate" else "red"
            a2.plot([r["arrival"], r["start"]], [r["no"], r["no"]], color=colour, linewidth=2)
            a2.scatter(r["arrival"], r["no"], color="tab:blue", marker="|", s=60, zorder=3)
            a2.scatter(r["start"], r["no"], color=colour, s=14, zorder=3)
    a2.set_xlabel("time (s)"); a2.set_ylabel("packet number"); a2.invert_yaxis(); a2.grid(alpha=0.3)
    a2.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    a2.set_title("Packet timeline: | arrival, dot = departure, line = waiting time, X = dropped")
    fig.tight_layout()
    return fig


def figure_profile(packets, tb_records, lb_records, rate, horizon):
    """Offered traffic and the output of both shapers (1 s sliding average)."""
    horizon = max(horizon, 2.0)
    t_in = np.arange(0, horizon + 0.01, 0.01)
    arrivals = np.zeros(len(t_in))
    for t, s in packets:
        if t < horizon:
            arrivals[int(t / 0.01)] += s
    rate_in = np.convolve(arrivals, np.ones(100), mode="same") / 1.0

    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(t_in, rate_in, color="gray"); axes[0].set_title("Offered traffic (1 s sliding average)")
    for ax, recs, label, colour in ((axes[1], tb_records, "Token bucket output", "tab:green"),
                                    (axes[2], lb_records, "Leaky bucket output", "tab:red")):
        t_out, rate_out = output_rate(recs)
        ax.plot(t_out, rate_out, color=colour); ax.set_title(label)
    for ax in axes:
        ax.axhline(rate, color="black", linestyle=":", linewidth=1)
        ax.set_ylabel("bytes/s"); ax.grid(alpha=0.3); ax.set_xlim(0, horizon)
    axes[0].text(horizon * 0.99, rate, " rate r", ha="right", va="bottom", fontsize=8)
    axes[2].set_xlabel("time (s)")
    fig.tight_layout()
    return fig
