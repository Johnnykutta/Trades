import streamlit as st
import pandas as pd
import os
from datetime import datetime, timezone
from streamlit_autorefresh import st_autorefresh
from market_data import ASSETS, fetch_candles
from analyzer import analyze_timeframe, choose_best_signal

st.set_page_config(page_title="Apex • Market Intelligence", page_icon="◈", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root{--bg:#080d18;--panel:#101827;--panel2:#121f31;--line:#243247;--muted:#91a1b8;--cyan:#39d6c5;--green:#2dd4a0;--red:#ff647c;}
.stApp{background:radial-gradient(ellipse at 15% 0%,#14243b 0%,#080d18 48%);color:#edf4ff;font-family:'DM Sans',sans-serif}
[data-testid="stHeader"]{background:transparent}
.block-container{padding-top:1.5rem;max-width:1500px}
h1,h2,h3{font-family:'Space Grotesk',sans-serif!important;letter-spacing:-.5px}
.hero{background:linear-gradient(120deg,#142b43,#102033 55%,#102b31);border:1px solid #2b4358;border-radius:20px;padding:24px 28px;margin-bottom:18px}
.eyebrow{color:#55dcca;font-size:11px;font-weight:700;letter-spacing:2px;text-transform:uppercase}
.hero-title{font-family:'Space Grotesk';font-size:30px;font-weight:700;margin:5px 0;color:#f5f9ff}
.hero-sub{color:#9fb2c9;font-size:14px}
.panel{background:linear-gradient(145deg,#111c2c,#0e1725);border:1px solid #26364b;border-radius:16px;padding:17px 18px;margin-bottom:12px}
.metric-label{color:#91a1b8;font-size:12px;text-transform:uppercase;letter-spacing:1px}
.metric-value{font-family:'Space Grotesk';font-size:25px;font-weight:700;color:#f4f8ff;margin-top:5px}
.muted{color:#91a1b8;font-size:13px}
.signal-buy{color:#2dd4a0;font-weight:800;font-size:25px}.signal-sell{color:#ff647c;font-weight:800;font-size:25px}.signal-wait{color:#f5c66b;font-weight:800;font-size:25px}.signal-none{color:#91a1b8;font-weight:800;font-size:25px}
div[data-testid="stDataFrame"]{border:1px solid #26364b;border-radius:12px;overflow:hidden}
.stButton>button{border-radius:10px;border:1px solid #2a5861;background:linear-gradient(90deg,#147d79,#1caaa0);color:white;font-weight:700}
.stButton>button:hover{border-color:#5de4d4;color:white}
[data-testid="stSidebar"]{background:#0b1320;border-right:1px solid #26364b}
[data-testid="stMetric"]{background:#111c2c;border:1px solid #26364b;padding:12px;border-radius:12px}
hr{border-color:#26364b}
small,.stCaption{color:#91a1b8!important}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
 <div class="eyebrow">◈ APEX MARKET INTELLIGENCE · BETA</div>
 <div class="hero-title">Trading signals. Clear decisions.</div>
 <div class="hero-sub">Automated technical-market scanner · Read-only research · No broker connection</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### ◈ Control center")
    selected_assets = st.multiselect("Markets", list(ASSETS.keys()), default=["EUR/USD", "GBP/USD", "USD/JPY", "BTC/USD"])
    selected_timeframes = st.multiselect("Timeframes", ["1m", "5m", "15m", "1h"], default=["1m", "5m", "15m", "1h"])
    refresh_seconds = st.select_slider("Auto refresh", options=[60, 120, 180, 300, 600], value=180, format_func=lambda x: f"{x//60} min" if x >= 60 else f"{x}s")
    auto_mode = st.toggle("Automatic scanning", value=True)
    manual_scan = st.button("↻ Scan now", use_container_width=True)
    st.divider()
    st.markdown("**Data connection**")
    st.caption("Yahoo Finance public candles")
    st.caption("Pocket Option / OTC feed: not connected")
    st.caption("Order execution: disabled")

# periodic rerun; scan on first visit, timer refresh, or manual request
refresh_count = st_autorefresh(interval=refresh_seconds * 1000, key="apex_refresh") if auto_mode else 0
should_scan = manual_scan or "results" not in st.session_state or (auto_mode and refresh_count > 0 and refresh_count != st.session_state.get("last_refresh_count", -1))
if should_scan:
    if not selected_assets or not selected_timeframes:
        st.session_state.results = []
        st.warning("Choose at least one market and one timeframe.")
    else:
        output=[]
        bar=st.progress(0, text="Connecting to public market data…")
        total=len(selected_assets)
        for i, asset in enumerate(selected_assets):
            frames=[]
            for tf in selected_timeframes:
                candles, err = fetch_candles(ASSETS[asset], tf)
                if err:
                    frames.append({"asset":asset,"timeframe":tf,"direction":"NO DATA","score":0,"reason":err,"rsi":None,"price":None,"research_expiry":"Unavailable"})
                else:
                    frames.append(analyze_timeframe(candles, asset, tf))
            output.append(choose_best_signal(frames))
            bar.progress((i+1)/total, text=f"Scanning {asset}…")
        bar.empty()
        st.session_state.results=output
        st.session_state.scan_time=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        st.session_state.last_refresh_count=refresh_count
        try:
            log=pd.DataFrame(output); log["scan_time_utc"]=st.session_state.scan_time
            if os.path.exists("signals.csv"):
                log=pd.concat([pd.read_csv("signals.csv"),log],ignore_index=True)
            log.tail(1000).to_csv("signals.csv",index=False)
        except Exception:
            pass

results=st.session_state.get("results",[])
scan_time=st.session_state.get("scan_time","Waiting for first scan")

# top-level status cards
buy=sum(x.get("direction")=="BUY" for x in results)
sell=sum(x.get("direction")=="SELL" for x in results)
wait=sum(x.get("direction")=="WAIT" for x in results)
nodata=sum(x.get("direction")=="NO DATA" for x in results)
c1,c2,c3,c4=st.columns(4)
for col,label,val,sub in [(c1,"BUY setups",buy,"Bullish technical bias"),(c2,"SELL setups",sell,"Bearish technical bias"),(c3,"WAIT",wait,"No confirmed direction"),(c4,"NO DATA",nodata,"Provider unavailable")]:
    with col: st.markdown(f'<div class="panel"><div class="metric-label">{label}</div><div class="metric-value">{val}</div><div class="muted">{sub}</div></div>',unsafe_allow_html=True)

st.markdown("### Live market scanner")
st.caption(f"Last successful scan: {scan_time}  ·  Auto refresh: {'ON' if auto_mode else 'OFF'}")
if results:
    table=[]
    for x in results:
        table.append({"MARKET":x.get("asset"),"SIGNAL":x.get("direction"),"TIMEFRAME":x.get("timeframe"),"SETUP / 5":x.get("score"),"LAST PRICE":x.get("price"),"RSI":x.get("rsi"),"READOUT":x.get("reason")})
    st.dataframe(pd.DataFrame(table),use_container_width=True,hide_index=True)
    st.markdown("### Signal intelligence")
    cols=st.columns(2)
    for i,x in enumerate(results):
        with cols[i%2]:
            direction=x.get("direction","WAIT")
            cls={"BUY":"signal-buy","SELL":"signal-sell","WAIT":"signal-wait"}.get(direction,"signal-none")
            price="—" if x.get("price") is None else f"{x['price']:.6g}"
            rsi="—" if x.get("rsi") is None else f"{x['rsi']:.1f}"
            st.markdown(f'''<div class="panel"><div class="eyebrow">{x.get('asset')} · {x.get('timeframe')}</div><div class="{cls}">{direction}</div><div class="muted">Setup agreement: {x.get('score',0)}/5 · Latest: {price} · RSI: {rsi}</div><hr><div style="color:#d9e5f5;font-size:14px">{x.get('reason','No analysis available')}</div><div class="muted" style="margin-top:9px">{x.get('research_expiry','')}</div></div>''',unsafe_allow_html=True)
else:
    st.info("Select markets and timeframes in the control center. Automatic scanning starts when the page loads.")

st.markdown("### How to read the signals")
st.markdown("- **BUY / SELL** means the selected technical checks currently lean in that direction. It is not a forecast guarantee.\n- **WAIT** means the evidence is mixed or not strong enough. The system will not force a trade.\n- **Setup agreement / 5** counts technical checks; it is not a probability or win rate.\n- This free build automatically scans public market candles. Public prices can differ from Pocket Option, especially OTC instruments.")
with st.expander("Screenshot analysis and OTC limitations"):
    st.write("This build does not yet interpret uploaded Pocket Option screenshots and does not access Pocket Option's private or OTC feed. Accurate image interpretation requires a vision model/API or a separately validated local image model; a free dashboard alone cannot guarantee that capability. Never share broker passwords, session cookies, or API secrets.")
st.caption("Educational research tool only · Demo testing recommended · No trade execution · No guaranteed accuracy")
