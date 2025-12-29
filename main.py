import yfinance as yf
import requests, json, os

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

def tg(msg):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg})

STATE_FILE = "state.json"

state = json.load(open(STATE_FILE)) if os.path.exists(STATE_FILE) else {}

def save_state():
    json.dump(state, open(STATE_FILE, "w"))

# ---------- YIELD REGIME ----------
def check_yield():
    try:
        s5fi = yf.Ticker("^S5FI").history(period="1d")["Close"][-1]
        s5th = yf.Ticker("^S5TH").history(period="1d")["Close"][-1]
        if s5fi < 10 and s5th < 10:
            tg(f"🚨 LOW YIELD REGIME\nS5FI: {s5fi:.2f}\nS5TH: {s5th:.2f}")
    except:
        pass

# ---------- BUSINESS STABILITY ----------
def stable_business(t):
    s = yf.Ticker(t)
    fin, cf = s.financials, s.cashflow
    if fin.empty or cf.empty:
        return False

    revenue = fin.loc["Total Revenue"]
    op = fin.loc["Operating Income"]
    fcf = cf.loc["Free Cash Flow"]

    if revenue.pct_change(-1).min() < -0.15:
        return False
    if (op <= 0).sum() > 1:
        return False
    if (fcf <= 0).sum() > 1:
        return False

    return True

# ---------- CAPITAL DISCIPLINE ----------
def capital_ok(i):
    debt = i.get("totalDebt", 0)
    cash = i.get("totalCash", 0)
    ebit = i.get("ebitda", 0)
    interest = abs(i.get("interestExpense", 1))

    if debt == 0:
        return True
    if ebit / interest < 5:
        return False
    if cash / debt < 0.3:
        return False

    return True

# ---------- EARNINGS QUALITY ----------
def earnings_quality(fin, cf):
    ni = fin.loc["Net Income"]
    fcf = cf.loc["Free Cash Flow"]

    if ni.pct_change(-1).mean() > 0 and fcf.pct_change(-1).mean() < 0:
        return False
    return True

# ---------- MAIN QUALIFIER ----------
def qualifies(t):
    try:
        s = yf.Ticker(t)
        i = s.info

        roe = i.get("returnOnEquity", 0)
        margin = i.get("operatingMargins", 0)
        debt_eq = i.get("debtToEquity", 999)
        pe = i.get("trailingPE", 999)
        growth = i.get("earningsQuarterlyGrowth", 0)
        mcap = i.get("marketCap", 0)

        if not (roe > 0.15 and margin > 0.15 and debt_eq < 60):
            return False
        if not stable_business(t):
            return False
        if not capital_ok(i):
            return False
        if not earnings_quality(s.financials, s.cashflow):
            return False

        moat = 0
        if i.get("grossMargins", 0) > 0.4: moat += 1
        if roe > 0.2: moat += 1
        if margin > 0.2: moat += 1
        if mcap > 10_000_000_000: moat += 1

        if moat < 3:
            return False

        if pe < 30 and growth > 0.05:
            return True

    except:
        pass

    return False

# ---------- STOCK UNIVERSE ----------
stocks = [
    # US
    "AAPL","MSFT","GOOGL","AMZN","V",
    # HK
    "0700.HK","9988.HK","3690.HK",
    # SG
    "D05.SI","U11.SI","C38U.SI"
]

alerts = []

for t in stocks:
    passed = qualifies(t)
    count = state.get(t, 0)

    if passed:
        state[t] = count + 1
        if state[t] == 2:
            alerts.append(t)
    else:
        state.pop(t, None)

if alerts:
    tg("📈 NEW BUFFETT + MUNGER PICKS\n" + "\n".join(alerts))

save_state()
check_yield()
