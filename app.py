import os
import re
import json
import math
import requests
import pandas as pd
import streamlit as st
from PIL import Image

st.set_page_config(page_title="MarketMind AI", page_icon="📊", layout="wide")
st.title("📊 MarketMind AI")
st.caption("Prediction-market research, price comparison, wallet intelligence and paper trading")

POLY_GAMMA = "https://gamma-api.polymarket.com"
POLY_DATA = "https://data-api.polymarket.com"
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
try:
    GEMINI_KEY = st.secrets.get("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", ""))
except Exception:
    GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")

st.sidebar.header("Configuration")
st.sidebar.write("Public market data works without an API key.")
if GEMINI_KEY:
    st.sidebar.success("Gemini API key detected")
else:
    st.sidebar.info("Add GEMINI_API_KEY for AI analysis and screenshot reading.")
st.sidebar.caption("Research tool only. No wallet connection, custody or live order execution.")

def get_json(url, params=None, timeout=20):
    try:
        r = requests.get(url, params=params, timeout=timeout, headers={"User-Agent":"MarketMindAI/1.0"})
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.warning(f"Could not load {url}: {e}")
        return None

@st.cache_data(ttl=45, show_spinner=False)
def poly_markets(limit=100):
    data = get_json(f"{POLY_GAMMA}/markets", {"limit":limit, "active":"true", "closed":"false", "order":"volume24hr", "ascending":"false"})
    return data if isinstance(data, list) else []

@st.cache_data(ttl=60, show_spinner=False)
def kalshi_markets(limit=100):
    data = get_json(f"{KALSHI}/markets", {"limit":limit, "status":"open"})
    if isinstance(data, dict):
        return data.get("markets", [])
    return []

def as_list(value):
    if isinstance(value, list): return value
    if isinstance(value, str):
        try:
            x=json.loads(value)
            return x if isinstance(x,list) else []
        except Exception: return []
    return []

def poly_rows(markets):
    rows=[]
    for m in markets:
        outcomes=as_list(m.get("outcomes"))
        prices=as_list(m.get("outcomePrices"))
        for i, outcome in enumerate(outcomes):
            try: p=float(prices[i])
            except Exception: p=None
            rows.append({"Platform":"Polymarket","Market":m.get("question",""),"Outcome":outcome,
                         "Price":p,"Volume 24h":m.get("volume24hr"),"Liquidity":m.get("liquidity"),
                         "URL":"https://polymarket.com/event/"+str(m.get("slug",""))})
    return rows

def kalshi_rows(markets):
    rows=[]
    for m in markets:
        title=m.get("title") or m.get("subtitle") or m.get("ticker","")
        yes=m.get("yes_ask")
        try: p=float(yes)/100
        except Exception: p=None
        rows.append({"Platform":"Kalshi","Market":title,"Outcome":"Yes","Price":p,
                     "Volume 24h":m.get("volume_24h"),"Liquidity":m.get("open_interest"),
                     "URL":"https://kalshi.com/markets/"+str(m.get("ticker",""))})
    return rows

def gemini(prompt, image=None, use_search=False):
    if not GEMINI_KEY:
        return "Add GEMINI_API_KEY in your environment or Streamlit secrets to enable AI analysis."
    parts=[{"text":prompt}]
    if image is not None:
        import io, base64
        buf=io.BytesIO()
        image.save(buf, format="PNG")
        parts.append({"inline_data":{"mime_type":"image/png","data":base64.b64encode(buf.getvalue()).decode()}})
    body={"contents":[{"parts":parts}]}
    if use_search:
        body["tools"]=[{"google_search":{}}]
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_KEY}"
    try:
        resp=requests.post(url,json=body,timeout=90)
        resp.raise_for_status()
        data=resp.json()
        return "\n".join(p.get("text","") for p in data["candidates"][0]["content"]["parts"] if "text" in p)
    except Exception as e:
        return f"AI request failed: {e}"

def probability(x):
    try:
        v=float(x)
        return v if 0 <= v <= 1 else None
    except Exception: return None

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🧠 AI Analyst", "📈 Live Markets & Arbitrage", "🐋 Wallet Tracker",
    "🧪 Paper Trading", "⚙️ Data & Setup"
])

with tab1:
    st.subheader("AI market and screenshot analyst")
    uploaded=st.file_uploader("Upload a Polymarket or Kalshi screenshot", type=["png","jpg","jpeg","webp"])
    market_context=st.text_area("Market question, URL, or resolution rules (recommended)", height=100)
    research=st.checkbox("Use Google Search grounding for current news (Gemini availability dependent)", value=True)
    if uploaded:
        img=Image.open(uploaded).convert("RGB")
        st.image(img, caption="Uploaded market screenshot", use_container_width=True)
    if st.button("Analyze market", type="primary", disabled=(uploaded is None and not market_context.strip())):
        prompt=("Act as a cautious prediction-market research analyst. Analyze the supplied screenshot and/or text. "
        "Extract the market question, prices, outcomes, dates and resolution rules only when visible or supplied. "
        "Separate observed facts from assumptions. Research catalysts and counterarguments if search is enabled. "
        "Estimate a probability only with an explicit evidence-based rationale; otherwise say insufficient evidence. "
        "Discuss liquidity, spread, fees, slippage, settlement ambiguity, time horizon and downside. "
        "Do not promise returns or call something risk-free. End with a concise checklist of what a human must verify.\\n\\n"
        "User-provided context:\\n"+market_context)
        with st.spinner("Analyzing evidence..."):
            st.markdown(gemini(prompt, img if uploaded else None, research))
    st.info("For reliable analysis, include the exact contract resolution rules and deadline. A screenshot alone may omit critical settlement details.")

with tab2:
    st.subheader("Live public market data")
    c1,c2=st.columns(2)
    with c1: p_limit=st.selectbox("Polymarket markets", [50,100,200], index=1)
    with c2: k_limit=st.selectbox("Kalshi markets", [50,100,200], index=1)
    if st.button("Refresh market data"):
        poly_markets.clear(); kalshi_markets.clear()
    with st.spinner("Loading public market data..."):
        pm=poly_markets(p_limit)
        km=kalshi_markets(k_limit)
    rows=poly_rows(pm)+kalshi_rows(km)
    df=pd.DataFrame(rows)
    if not df.empty:
        search=st.text_input("Filter markets by keyword")
        view=df[df["Market"].str.contains(search,case=False,na=False)] if search else df
        st.dataframe(view, use_container_width=True, hide_index=True,
                     column_config={"Price":st.column_config.NumberColumn(format="%.1%"),"URL":st.column_config.LinkColumn()})
        st.caption(f"Loaded {len(pm)} Polymarket markets and {len(km)} Kalshi markets. Prices and coverage vary by API.")
    else:
        st.warning("No market data returned. Check connectivity or try refreshing.")

    st.divider()
    st.subheader("Cross-platform price / arbitrage calculator")
    st.write("Enter prices for contracts that have been manually verified to resolve to the same event and equivalent outcomes.")
    a,b=st.columns(2)
    with a:
        yes_a=st.number_input("Outcome A price (decimal)", min_value=0.001,max_value=0.999,value=0.42,step=0.01,format="%.3f")
        fee_a=st.number_input("Venue A fee + expected slippage (%)",min_value=0.0,max_value=20.0,value=1.0,step=0.1)
    with b:
        no_b=st.number_input("Opposite outcome price (decimal)",min_value=0.001,max_value=0.999,value=0.53,step=0.01,format="%.3f")
        fee_b=st.number_input("Venue B fee + expected slippage (%)",min_value=0.0,max_value=20.0,value=1.0,step=0.1)
    total=yes_a*(1+fee_a/100)+no_b*(1+fee_b/100)
    st.metric("Combined estimated cost per $1 payout", f"${total:.4f}", delta=f"{(1-total)*100:.2f}% theoretical margin before other risks")
    if total < 1:
        st.success("Potential mathematical arbitrage before unmodeled costs — verify contract equivalence, limits, fills, settlement and withdrawal risks.")
    else:
        st.warning("No positive margin using these inputs.")
    st.caption("This calculator does not discover or execute arbitrage. Different wording, settlement sources, fees, partial fills and collateral constraints can eliminate apparent spreads.")

with tab3:
    st.subheader("Public Polymarket wallet lookup")
    wallet=st.text_input("Wallet address or public username / profile identifier")
    if st.button("Look up wallet", disabled=not wallet.strip()):
        params={"user":wallet.strip(),"limit":100,"sortBy":"CURRENT"}
        positions=get_json(f"{POLY_DATA}/positions",params)
        if isinstance(positions,list) and positions:
            wdf=pd.DataFrame(positions)
            st.dataframe(wdf,use_container_width=True,hide_index=True)
            st.caption("Positions endpoint output. This is not a verified profitability ranking.")
        else:
            st.warning("No positions returned. Check that the identifier is a public wallet address and try again.")
    st.write("For wallet-level realized P&L, win rate and historical performance, use the platform's public activity/trades endpoints and reconcile deposits, withdrawals, fees and closed positions. This starter version intentionally avoids presenting incomplete position data as a verified win rate.")

with tab4:
    st.subheader("Paper trading simulator")
    st.caption("Local session-only simulation. No real orders are placed.")
    if "paper_trades" not in st.session_state: st.session_state.paper_trades=[]
    with st.form("paper_form"):
        question=st.text_input("Market / thesis")
        side=st.selectbox("Position",["YES","NO"])
        entry=st.number_input("Entry price",min_value=0.001,max_value=0.999,value=0.50,step=0.01)
        stake=st.number_input("Stake ($)",min_value=1.0,value=10.0,step=1.0)
        exit_price=st.number_input("Current / exit price",min_value=0.0,max_value=1.0,value=0.50,step=0.01)
        submitted=st.form_submit_button("Record paper position")
    if submitted and question:
        st.session_state.paper_trades.append({"Market":question,"Side":side,"Entry":entry,"Stake":stake,"Mark":exit_price})
    if st.session_state.paper_trades:
        tdf=pd.DataFrame(st.session_state.paper_trades)
        def pnl(r):
            shares=r["Stake"]/r["Entry"]
            return (r["Mark"]-r["Entry"])*shares if r["Side"]=="YES" else ((1-r["Mark"])-(1-r["Entry"]))*shares
        tdf["Unrealized P&L ($)"]=tdf.apply(pnl,axis=1)
        st.dataframe(tdf,use_container_width=True,hide_index=True)
        st.metric("Simulated unrealized P&L",f"${tdf['Unrealized P&L ($)'].sum():.2f}")
        csv=tdf.to_csv(index=False).encode()
        st.download_button("Download paper-trading CSV",csv,"marketmind_paper_trades.csv","text/csv")
        if st.button("Clear paper trading session"):
            st.session_state.paper_trades=[]
            st.rerun()
    else:
        st.info("No simulated positions yet.")

with tab5:
    st.subheader("Setup and limitations")
    st.markdown("""
**Environment variable**
- `GEMINI_API_KEY`: optional key from Google AI Studio.
- `GEMINI_MODEL`: optional model override (defaults to `gemini-2.5-flash`).

**Run locally**
```bash
pip install -r requirements.txt
streamlit run app.py
```

**Deploy**
1. Put the project in a private or public GitHub repository.
2. Create a Streamlit Community Cloud app pointing to `app.py`.
3. Add `GEMINI_API_KEY` under App settings → Secrets.
4. Deploy and test the public API calls from the hosted app.

**Current MVP boundaries**
- Read-only market data; no exchange account connection or order execution.
- Cross-platform market matching is manual because similar titles do not guarantee identical settlement terms.
- Wallet lookup displays public positions, not audited ROI or win-rate analytics.
- News grounding depends on Gemini model/API availability and quotas.
- Streamlit session paper trades are temporary; they reset when the session ends.
- Public APIs can change, rate-limit, or return incomplete data. Add caching, monitoring and error handling before relying on it.
""")
