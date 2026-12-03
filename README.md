# MarketMind AI — prediction-market research MVP

A read-only Streamlit starter app for Polymarket/Kalshi public market data, AI screenshot/context analysis, a manually verified cross-platform price calculator, public Polymarket wallet positions, and session-only paper trading.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
```

Set `GEMINI_API_KEY` to enable Gemini analysis. Optional `GEMINI_MODEL` overrides the default model.

For Streamlit Community Cloud, add the key under App settings → Secrets:

```toml
GEMINI_API_KEY = "your-key"
GEMINI_MODEL = "gemini-2.5-flash"
```

## Important
This is a functional starter/MVP, not a production trading system. It does not connect wallets, custody funds, place orders, or guarantee free/unlimited API usage. Verify market rules and price timestamps yourself. Apparent arbitrage can disappear after fees, slippage, partial fills, liquidity, collateral and settlement differences. Never treat AI output as a guaranteed signal.
