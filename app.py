"""Streamlit page for the Group 5 traffic-shaping simulators.
Run with:  streamlit run app.py
All input is entered on the page; the results are shown below the inputs.
"""
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

import shaping as sh

MAX_PACKETS = 3000

st.set_page_config(page_title="Traffic Shaping Simulator", layout="wide")
st.title("Traffic Shaping Simulator")
st.caption("Computer Networks (Integrated) 22CSE52, Group 5: Traffic Shaping and QoS. "
           "Units: bytes, seconds, bytes per second. Change any value and the results update.")

DEFAULT_PACKETS = pd.DataFrame({"arrival_time": [round(0.1 * i, 1) for i in range(8)], "size": [400.0] * 8})
COLUMNS = {"arrival_time": st.column_config.NumberColumn("Arrival time (s)", min_value=0.0, step=0.1, format="%.2f"),
           "size": st.column_config.NumberColumn("Packet size (bytes)", min_value=1.0, step=50.0, format="%.0f")}


# ------------------------------------------------------------------ helpers
def read_packets(table, upload):
    """Return a list of (arrival time, size) from an uploaded CSV file or from the table on the page."""
    if upload is not None:
        df = pd.read_csv(upload)
        if df.shape[1] < 2:
            raise ValueError("The CSV file needs two columns: arrival_time and size")
    else:
        df = table
    df = df.iloc[:, :2].apply(pd.to_numeric, errors="coerce").dropna()
    packets = [(float(a), float(s)) for a, s in zip(df.iloc[:, 0], df.iloc[:, 1])]
    if len(packets) > MAX_PACKETS:
        raise ValueError(f"Too many packets ({len(packets)}). The limit is {MAX_PACKETS}.")
    return packets


def records_table(records):
    rows = []
    for r in records:
        rows.append({"No": r["no"], "Arrival (s)": r["arrival"], "Size (B)": r["size"], "Tokens (B)": r.get("tokens"),
                     "Status": r["status"], "Departure (s)": r["start"], "Wait (s)": r["wait"], "Note": r["note"]})
    df = pd.DataFrame(rows)
    colours = {"Immediate": "#E2F0D9", "Delayed": "#FBE5D6", "Dropped": "#EDEDED"}
    styled = (df.style.apply(lambda row: [f"background-color: {colours[row['Status']]}; color: black"] * len(row), axis=1)
              .format({"Arrival (s)": "{:.2f}", "Size (B)": "{:.0f}", "Tokens (B)": "{:.0f}",
                       "Departure (s)": "{:.2f}", "Wait (s)": "{:.2f}"}, na_rep="-"))
    return styled


def show_figure(fig):
    st.pyplot(fig)
    plt.close(fig)


tab1, tab2 = st.tabs(["Q1: Token Bucket", "Q2: Token Bucket vs Leaky Bucket"])

# ------------------------------------------------------------------ Question 1
with tab1:
    st.subheader("Question 1: Token bucket traffic shaper")
    c1, c2 = st.columns(2)
    rate = c1.number_input("Token generation rate (bytes/s)", min_value=1.0, value=500.0, step=50.0, key="q1_rate")
    capacity = c2.number_input("Bucket capacity (bytes)", min_value=1.0, value=1500.0, step=100.0, key="q1_cap")
    c3, c4, c5 = st.columns(3)
    full = c3.checkbox("Start with a full bucket", value=True, key="q1_full")
    initial = c4.number_input("Initial tokens (bytes)", min_value=0.0, value=0.0, step=100.0, disabled=full, key="q1_init")
    qlimit = c5.number_input("Queue limit in bytes (0 = unlimited)", min_value=0.0, value=0.0, step=500.0, key="q1_ql")

    st.markdown("**Packets.** Edit the table (add or delete rows), or upload a CSV file instead.")
    table = st.data_editor(DEFAULT_PACKETS, num_rows="dynamic", column_config=COLUMNS, hide_index=True, key="q1_table")
    upload = st.file_uploader("CSV file with the columns arrival_time and size (optional)", type="csv", key="q1_csv")

    try:
        packets = read_packets(table, upload)
        if not packets:
            st.info("Add at least one packet to run the simulation.")
        else:
            start = None if full else float(initial)
            records = sh.token_bucket(packets, rate, capacity, initial_tokens=start,
                                      queue_limit=(qlimit if qlimit > 0 else None))
            s = sh.summarize(records)
            m = st.columns(5)
            m[0].metric("Packets", s["packets"])
            m[1].metric("Sent immediately", s["immediate"])
            m[2].metric("Delayed", s["delayed"])
            m[3].metric("Dropped", s["dropped"])
            m[4].metric("Average wait (s)", f"{s['avg_wait']:.2f}")

            st.markdown("**Packet-by-packet result** (green = sent immediately, orange = delayed, grey = dropped)")
            st.dataframe(records_table(records), hide_index=True)
            try:
                sh.check_conformance(records, rate, capacity)
                st.caption("Check passed: the output never sends more than capacity + rate x time in any interval.")
            except AssertionError:
                st.error("The output breaks the token bucket limit.")
            show_figure(sh.figure_token_bucket(records, rate, capacity, start))
    except ValueError as error:
        st.error(str(error))

# ------------------------------------------------------------------ Question 2
with tab2:
    st.subheader("Question 2: Token bucket vs leaky bucket")
    c1, c2, c3 = st.columns(3)
    r = c1.number_input("Token / leak rate r (bytes/s)", min_value=1.0, value=2000.0, step=100.0, key="q2_r")
    B = c2.number_input("Token bucket capacity B (bytes)", min_value=1.0, value=6000.0, step=500.0, key="q2_B")
    Q = c3.number_input("Queue size Q (bytes)", min_value=1.0, value=4000.0, step=500.0, key="q2_Q")
    st.caption("Both shapers use the same rate r and the same queue size Q. B is used only by the token bucket.")

    traffic = st.radio("Traffic", ["Bursty", "Constant rate", "My own packets"], horizontal=True, key="q2_traffic")
    try:
        if traffic == "My own packets":
            table2 = st.data_editor(DEFAULT_PACKETS, num_rows="dynamic", column_config=COLUMNS, hide_index=True, key="q2_table")
            upload2 = st.file_uploader("CSV file with the columns arrival_time and size (optional)", type="csv", key="q2_csv")
            packets2 = read_packets(table2, upload2)
        else:
            d1, d2, d3 = st.columns(3)
            avg = d1.number_input("Average load (bytes/s)", min_value=1.0, value=1600.0, step=100.0, key="q2_avg")
            size = d2.number_input("Packet size (bytes)", min_value=1.0, value=1000.0, step=100.0, key="q2_size")
            duration = d3.number_input("Duration (s)", min_value=1.0, max_value=600.0, value=60.0, step=10.0, key="q2_dur")
            if duration * avg / size > MAX_PACKETS:
                raise ValueError(f"This would create more than {MAX_PACKETS} packets. Lower the load or the duration.")
            if traffic == "Bursty":
                burst = st.number_input("Packets per burst", min_value=1, value=6, step=1, key="q2_burst")
                packets2 = sh.bursty_traffic(avg, int(burst), size, duration)
            else:
                packets2 = sh.constant_traffic(avg, size, duration)

        if not packets2:
            st.info("There are no packets to simulate.")
        else:
            tb = sh.token_bucket(packets2, r, B, queue_limit=Q)
            lb = sh.leaky_bucket(packets2, r, Q)
            mt, ml = sh.metrics(tb), sh.metrics(lb)

            result = pd.DataFrame({
                "Packet loss (%)": [mt["loss_pct"], ml["loss_pct"]],
                "Throughput (B/s)": [mt["throughput"], ml["throughput"]],
                "Average wait (s)": [mt["avg_wait"], ml["avg_wait"]],
                "Max wait (s)": [mt["max_wait"], ml["max_wait"]],
                "Sent without waiting (%)": [mt["immediate_pct"], ml["immediate_pct"]],
                "Peak output rate (B/s)": [mt["peak_rate"], ml["peak_rate"]],
            }, index=["Token bucket", "Leaky bucket"])
            st.markdown(f"**Result for {len(packets2)} packets** (offered load {sum(s for _, s in packets2) / max(packets2[-1][0] - packets2[0][0], 1e-9):.0f} B/s over the arrival period)")
            st.dataframe(result.style.format("{:.2f}"))

            def better(name, a, b, lower=True):
                if abs(a - b) < 0.05:
                    return f"{name}: the same ({a:.1f})"
                winner = "token bucket" if (a < b) == lower else "leaky bucket"
                return f"{name}: token bucket {a:.1f}, leaky bucket {b:.1f}, so the {winner} is better"
            st.markdown("**What this shows**")
            st.markdown("- " + better("Packet loss (%)", mt["loss_pct"], ml["loss_pct"]))
            st.markdown("- " + better("Average wait (s)", mt["avg_wait"], ml["avg_wait"]))
            st.markdown("- " + better("Bytes sent without waiting (%), burst accommodation", mt["immediate_pct"], ml["immediate_pct"], lower=False))
            st.markdown(f"- Peak output rate: token bucket {mt['peak_rate']:.0f} B/s, leaky bucket {ml['peak_rate']:.0f} B/s "
                        "(the leaky bucket never exceeds r)")

            horizon = min(60.0, max(t for t, _ in packets2) + 5)
            show_figure(sh.figure_profile(packets2, tb, lb, r, horizon))

            with st.expander("Packet-by-packet results (first 200 packets)"):
                st.markdown("Token bucket")
                st.dataframe(records_table(tb[:200]), hide_index=True)
                st.markdown("Leaky bucket")
                st.dataframe(records_table(lb[:200]), hide_index=True)
    except ValueError as error:
        st.error(str(error))

st.divider()
st.caption("Model: a token bucket packet with enough tokens leaves instantly; a leaky bucket packet leaks out at rate r. "
           "Packets wait in one FIFO queue. Waiting time = arrival to the start of forwarding.")
