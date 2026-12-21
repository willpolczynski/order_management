import os
import re
from datetime import datetime, timezone
from html import escape
from decimal import Decimal
import requests
import streamlit as st
from orders import gross, history, load, matches

st.set_page_config(page_title="Orders · SettlementHub", layout="wide")
account = os.getenv("SETTLEMENT_ACCOUNT")
if account is not None and not re.fullmatch("SIM-[A-Z0-9-]{1,32}", account):
    st.error("Configure a valid synthetic account before opening the dashboard.")
    st.stop()
st.html("""<style>
header[data-testid=stHeader]{display:none}
.stMainBlockContainer{max-width:1310px;padding:1.6rem 4% 4rem}
.mast,.statline,.mix{display:flex;align-items:center;justify-content:space-between;gap:12px}
.mast{border-bottom:1px solid #dce3e8;padding-bottom:18px;flex-wrap:wrap}
.brand{font-size:21px;letter-spacing:-.7px;font-weight:750}
.brand i{display:inline-block;background:#086b60;color:white;border-radius:9px;padding:3px 10px;margin-right:9px;font-style:normal}
.tag,.badge{font-size:12px;font-weight:600;padding:5px 10px;border-radius:20px;white-space:nowrap}
.tag{background:#e5edf4;color:#34556c}
.stats{display:grid;grid-template-columns:1fr 1.35fr 1.2fr 1fr;gap:12px}
.stat,.panel{background:white;border:1px solid #dde5eb;border-radius:14px;overflow:auto}
.stat{padding:18px 20px}
.stat:first-child{background:#103449;color:white}
.stat small{font-size:13px;opacity:.8}
.stat strong{display:block;font-size:clamp(20px,2vw,32px);letter-spacing:-.8px;margin:6px 0;font-weight:650}
.mix{font-size:12px;gap:4px}
.split{height:6px;border-radius:6px;margin:5px 0 7px}
.panel table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}
.panel td,.panel th{text-align:left;border:none;border-bottom:1px solid #edf1f4;padding:14px}
.panel th{font-size:12px;color:#50677b;background:#edf2f6}
.panel tr:hover{background:#f5faf9}
.panel td:nth-child(n+5):nth-child(-n+7),.panel th:nth-child(n+5):nth-child(-n+7){text-align:right}
.badge{background:#e7efff;color:#315a95}
.settled{background:#def5ec;color:#06624c}
.failed,.rejected{background:#ffebe5;color:#a03521}
.acknowledged,.instructed{background:#fff2d4;color:#855000}
@media(max-width:800px){.stats{grid-template-columns:1fr 1fr}.stat{padding:12px}}
</style>""")
mode = "Sample portfolio" if account is None else "Local intake"
st.html(
    f'<div class="mast"><div class="brand"><i>⇄</i>SettlementHub</div><div><span class="tag">{mode} · Synthetic</span> &nbsp; {account or "SIM-A1"}</div></div>'
)
title, refresh = st.columns([5, 1], vertical_alignment="center")
title.title("Orders")
refresh.button("Refresh", icon=":material/refresh:", use_container_width=True)
try:
    rows = load(account)
except (requests.RequestException, ValueError, KeyError):
    st.error("Orders unavailable. Check the local intake service and refresh.")
    st.stop()
if not rows:
    st.info("No executions have been received for this account.")
    st.stop()


def stamp(t):
    return (
        datetime.fromisoformat(t).astimezone(timezone.utc).strftime("%d %b %Y · %H:%M")
    )


rows.sort(
    key=lambda r: datetime.fromisoformat(r["execution"]["executed_at"]), reverse=True
)
st.caption(
    "Executed US equities · USD · All times UTC  /  "
    + (
        "Illustrative history through 12 Jun 2026"
        if not account
        else "Intake only · Settlement processing is pending"
    )
)


def clear():
    st.session_state.update(search="", side="All sides", status="All statuses")


a, b, c, d = st.columns([3, 1.4, 1.8, 1], vertical_alignment="bottom")
q = a.text_input("Search", placeholder="Symbol, execution ID or source", key="search")
side = b.selectbox("Side", ["All sides", "Buy", "Sell"], key="side")
status = c.selectbox(
    "Status",
    ["All statuses"] + sorted({r["status"].title() for r in rows}),
    key="status",
)
d.button("Reset", on_click=clear, use_container_width=True)
filtered = [r for r in rows if matches(r, q, side, status)]
if not filtered:
    st.info("No matching orders. Reset the filters to see all executions.")
    st.stop()
buys = sum(r["execution"]["side"] == "BUY" for r in filtered)
n = len(filtered)
pending = sum(r["status"] not in ("SETTLED", "FAILED", "REJECTED") for r in filtered)
exceptions = sum(r["status"] in ("FAILED", "REJECTED") for r in filtered)
total = sum((gross(r) for r in filtered), Decimal(0))
st.html(f"""<div class="stats">
<div class="stat"><small>Orders shown</small><strong>{n:,}</strong><small>of {len(rows):,} executions</small></div>
<div class="stat"><small>Gross value</small><strong>${total:,.2f}</strong><small>Buys and sells combined</small></div>
<div class="stat"><small>Buy / sell mix</small><strong>{buys / n:.0%} buys</strong><div class="split" style="background:linear-gradient(to right,#0b8876 {100 * buys / n}%,#a6b8dc {100 * buys / n}%)"></div><div class="mix">{buys} buys <span>{n - buys} sells</span></div></div>
<div class="stat"><small>In progress</small><strong>{pending}</strong><small>{exceptions} failed or rejected</small></div></div>""")
st.subheader("Execution activity")


def line(r):
    e = r["execution"]
    color = "#067362" if e["side"] == "BUY" else "#5450a2"
    return f"""<tr><td>{stamp(e["executed_at"])}</td><td>{escape(e["execution_id"])}</td>
    <td><b>{escape(e["symbol"])}</b></td><td style="color:{color}"><b>{e["side"].title()}</b></td>
    <td>{e["quantity"]:,}</td><td>${Decimal(e["price"]):,.4f}</td><td><b>${gross(r):,.2f}</b></td>
    <td><span class="badge {r["status"].lower()}">{r["status"].title()}</span></td></tr>"""


page = st.selectbox("Page", range(1, (n + 9) // 10 + 1)) if n > 10 else 1
visible = filtered[(page - 1) * 10 : page * 10]
heads = [
    "Executed (UTC)",
    "Execution ID",
    "Symbol",
    "Side",
    "Shares",
    "Price",
    "Gross value",
    "Status",
]
st.html(
    '<div class="panel"><table><thead><tr>'
    + "".join(f"<th>{h}</th>" for h in heads)
    + "</tr></thead><tbody>"
    + "".join(map(line, visible))
    + "</tbody></table></div>"
)
st.subheader("Order details")


def label(i):
    e = visible[i]["execution"]
    return f"{e['execution_id']} · {e['symbol']} · {e['side'].title()} · {e['source']}"


chosen = visible[
    st.selectbox(
        "Select an execution on this page", range(len(visible)), format_func=label
    )
]
e = chosen["execution"]
with st.container(border=True):
    left, right = st.columns([1, 2])
    left.markdown(f"**{e['symbol']} · {e['side'].title()}**")
    left.write(f"{e['quantity']:,} shares × USD {e['price']}")
    left.metric("Gross value (USD)", f"{gross(chosen):,.2f}")
    left.caption("Counterparty · " + e["counterparty"])
    right.markdown("**Status history · UTC**")
    try:
        for event in history(chosen, account):
            right.write(stamp(event["recorded_at"]) + "  —  " + event["status"].title())
            if event["reason"]:
                right.text(event["reason"])
    except (requests.RequestException, ValueError, KeyError):
        right.warning("History unavailable. Refresh to retry.")
st.caption(
    "Read-only simulation · Each row represents one execution. Gross amounts exclude fees."
)
