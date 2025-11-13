import json
import os
from datetime import datetime
import streamlit as st
import smtplib
from email.message import EmailMessage
from typing import Dict, List, Optional, Tuple

try:
    from CryptoBuddy import (
        fetch_live_data,
        merge_live_and_static,
        STATIC_INFO,
        COIN_IDS,
        coin_from_text,
    )
except Exception:
    st.error("Failed to import CryptoBuddy. Ensure CryptoBuddy.py exists and is valid.")
    st.stop()


DEFAULT_TRACKED: List[str] = ["bitcoin", "ethereum", "cardano", "solana", "ripple"]
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


def read_config() -> Dict[str, List[str]]:
    if not os.path.exists(CONFIG_PATH):
        return {"tracked": DEFAULT_TRACKED}
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"tracked": DEFAULT_TRACKED}


def save_config(tracked: List[str]) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"tracked": tracked}, f, indent=2)
    except Exception as e:
        st.warning(f"Failed to save config: {e}")


@st.cache_data(ttl=120)
def cached_get_data(tracked: List[str]) -> Dict[str, dict]:
    live = fetch_live_data(tracked)
    db = merge_live_and_static(live)
    # Filter to tracked
    filtered = {cid: db.get(cid, {}) for cid in tracked}
    return {"data": filtered, "ts": datetime.now().isoformat(timespec="seconds")}


st.set_page_config(page_title="CryptoBuddy Dashboard", layout="wide")
st.title("CryptoBuddy Dashboard")
st.caption("Live crypto overview with sustainability context (powered by CoinGecko)")

with st.sidebar:
    st.header("Controls")
    # Session init
    if "tracked" not in st.session_state:
        cfg = read_config()
        st.session_state["tracked"] = cfg.get("tracked", DEFAULT_TRACKED)

    # Global Search with suggestions
    query = st.text_input("Search coin", placeholder="Type a name or symbol (e.g., solana, xrp, bnb)")

    def resolve_coin_id(q: str) -> Optional[str]:
        q = (q or "").strip().lower()
        if not q:
            return None
        # Try local mapping
        if q in COIN_IDS:
            return COIN_IDS[q]
        # Try word match via coin_from_text
        guess = coin_from_text(q)
        if guess:
            return guess
        # CoinGecko search endpoint
        try:
            import requests
            r = requests.get("https://api.coingecko.com/api/v3/search", params={"query": q}, timeout=8)
            r.raise_for_status()
            data = r.json()
            coins = data.get("coins", [])
            if coins:
                return coins[0].get("id")
        except Exception:
            pass
        return None

    def search_suggestions(q: str) -> List[Tuple[str, str]]:
        q = (q or "").strip().lower()
        suggestions: List[Tuple[str, str]] = []
        if not q:
            return suggestions
        try:
            import requests
            r = requests.get("https://api.coingecko.com/api/v3/search", params={"query": q}, timeout=8)
            r.raise_for_status()
            data = r.json()
            for c in data.get("coins", [])[:10]:
                cid = c.get("id")
                name = c.get("name")
                sym = c.get("symbol")
                if cid and name:
                    suggestions.append((cid, f"{name} ({sym.upper()})" if sym else name))
        except Exception:
            pass
        return suggestions

    # Suggestion dropdown that updates with the query
    sugg = search_suggestions(query)
    suggestion_labels = [label for _, label in sugg]
    selected_label = st.selectbox("Suggestions", options=[""] + suggestion_labels, index=0, key="suggestions_select")
    selected_id = None
    if selected_label:
        for cid, label in sugg:
            if label == selected_label:
                selected_id = cid
                break

    col_add1, col_add2 = st.columns(2)
    with col_add1:
        if st.button("Add typed"):
            cid = resolve_coin_id(query)
            if cid:
                if cid not in st.session_state["tracked"]:
                    st.session_state["tracked"].append(cid)
                    st.success(f"Added {cid.title()} to tracked.")
                else:
                    st.info(f"{cid.title()} is already tracked.")
            else:
                st.warning("Could not resolve that coin. Try a symbol or full name.")
    with col_add2:
        if st.button("Add selected"):
            if selected_id:
                if selected_id not in st.session_state["tracked"]:
                    st.session_state["tracked"].append(selected_id)
                    st.success(f"Added {selected_id.title()} to tracked.")
                else:
                    st.info(f"{selected_id.title()} is already tracked.")
            else:
                st.info("Pick a suggestion from the dropdown above.")

    # Selection list for tracked coins
    tracked = st.multiselect(
        "Tracked coins",
        options=sorted(set(st.session_state["tracked"] + list(STATIC_INFO.keys()))),
        default=st.session_state["tracked"],
        format_func=lambda cid: cid.title(),
        help="Choose which coins to display",
        key="tracked_multiselect",
    )
    # Defer persistence to 'Save selection' (removal applies when saved)
    current_selection = tracked or st.session_state["tracked"]

    refresh = st.button("Refresh data")
    if st.button("Save selection"):
        save_config(st.session_state["tracked"])
        st.success("Selection saved.")
    # Last updated indicator
    if "last_updated" in st.session_state:
        st.caption(f"Last updated: {st.session_state['last_updated']}")

    # Manual cache invalidation
    if st.button("Clear cache"):
        try:
            st.cache_data.clear()
            st.success("Cache cleared")
        except Exception as e:
            st.warning(f"Failed to clear cache: {e}")

    # Alerts UI
    st.divider()
    st.subheader("Alerts")
    if "alerts" not in st.session_state:
        st.session_state["alerts"] = []
    alert_coin = st.selectbox(
        "Coin",
        options=st.session_state.get("tracked", []),
        format_func=lambda c: c.title(),
        key="alert_coin_select",
    )
    alert_metric = st.selectbox(
        "Metric",
        options=["Price (USD)", "24h %", "7d %"],
        key="alert_metric_select",
    )
    alert_direction = st.selectbox(
        "Direction",
        options=["Above", "Below"],
        key="alert_direction_select",
    )
    alert_threshold = st.number_input("Threshold", value=0.0, step=0.1, key="alert_threshold_input")
    cols_alert = st.columns(2)
    with cols_alert[0]:
        if st.button("Add alert"):
            st.session_state["alerts"].append({
                "coin": alert_coin,
                "metric": alert_metric,
                "direction": alert_direction,
                "threshold": float(alert_threshold),
            })
            st.success("Alert added")
    with cols_alert[1]:
        if st.button("Clear alerts"):
            st.session_state["alerts"] = []
            st.info("Alerts cleared")

    with st.expander("Email notifications (optional)"):
        if "email_settings" not in st.session_state:
            st.session_state["email_settings"] = {
                "enabled": False,
                "server": "",
                "port": 587,
                "username": "",
                "password": "",
                "recipient": "",
                "use_tls": True,
                "cooldown_min": 10,
            }
        es = st.session_state["email_settings"]
        es["enabled"] = st.checkbox("Enable email notifications", value=es.get("enabled", False), key="email_enabled")
        es["server"] = st.text_input("SMTP server", value=es.get("server", ""), key="email_server")
        es["port"] = st.number_input("SMTP port", value=int(es.get("port", 587)), step=1, key="email_port")
        es["username"] = st.text_input("SMTP username", value=es.get("username", ""), key="email_username")
        es["password"] = st.text_input("SMTP password/app password", value=es.get("password", ""), type="password", key="email_password")
        es["recipient"] = st.text_input("Recipient email", value=es.get("recipient", ""), key="email_recipient")
        es["use_tls"] = st.checkbox("Use STARTTLS", value=es.get("use_tls", True), key="email_use_tls")
        es["cooldown_min"] = st.number_input("Cooldown (minutes)", value=int(es.get("cooldown_min", 10)), step=1, key="email_cooldown")

if refresh or "db" not in st.session_state:
    result = cached_get_data(current_selection)
    st.session_state["db"] = result["data"]
    st.session_state["last_updated"] = result["ts"]
else:
    # Keep session data but reflect current tracked selection
    st.session_state["db"] = {cid: st.session_state["db"].get(cid, {}) for cid in current_selection}

db = st.session_state["db"]


def _metric_value(info: Dict[str, dict], metric: str) -> Optional[float]:
    if metric == "Price (USD)":
        return info.get("current_price")
    if metric == "24h %":
        return info.get("price_change_percentage_24h")
    if metric == "7d %":
        return info.get("price_change_percentage_7d")
    return None

# Display active alerts in sidebar based on current data
with st.sidebar:
    if st.session_state.get("alerts"):
        st.caption("Active alerts")
        for idx, alert in enumerate(st.session_state["alerts"]):
            coin = alert.get("coin")
            info = db.get(coin)
            val = _metric_value(info or {}, alert.get("metric", "")) if info else None
            if val is None:
                continue
            threshold = float(alert.get("threshold", 0))
            trig = (val >= threshold) if alert.get("direction") == "Above" else (val <= threshold)
            if trig:
                st.warning(f"{coin.title()} {alert.get('metric')} is {val:.4g} ({alert.get('direction')} {threshold})")


def send_email(subject: str, body: str) -> Optional[str]:
    es = st.session_state.get("email_settings", {})
    if not es.get("enabled"):
        return None
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = es.get("username")
        msg["To"] = es.get("recipient")
        msg.set_content(body)
        server = es.get("server") or ""
        port = int(es.get("port") or 0) or 587
        if es.get("use_tls", True):
            with smtplib.SMTP(server, port, timeout=10) as s:
                s.ehlo()
                s.starttls()
                s.login(es.get("username"), es.get("password"))
                s.send_message(msg)
        else:
            with smtplib.SMTP(server, port, timeout=10) as s:
                s.login(es.get("username"), es.get("password"))
                s.send_message(msg)
        return "sent"
    except Exception as e:
        return f"error: {e}"


# Main area notifications
if st.session_state.get("alerts"):
    st.subheader("Notifications")
    if "alert_last_sent" not in st.session_state:
        st.session_state["alert_last_sent"] = {}
    for idx, alert in enumerate(st.session_state["alerts"]):
        coin = alert.get("coin")
        info = db.get(coin)
        val = _metric_value(info or {}, alert.get("metric", "")) if info else None
        if val is None:
            continue
        threshold = float(alert.get("threshold", 0))
        trig = (val >= threshold) if alert.get("direction") == "Above" else (val <= threshold)
        if trig:
            st.warning(f"{coin.title()} {alert.get('metric')} is {val:.4g} ({alert.get('direction')} {threshold})")
            # Email with cooldown
            es = st.session_state.get("email_settings", {})
            cooldown = int(es.get("cooldown_min", 10))
            last = st.session_state["alert_last_sent"].get(idx)
            should_send = True
            if last:
                try:
                    last_dt = datetime.fromisoformat(last)
                    should_send = (datetime.now() - last_dt).total_seconds() >= cooldown * 60
                except Exception:
                    should_send = True
            if es.get("enabled") and should_send:
                subject = f"CryptoBuddy Alert: {coin.title()} {alert.get('metric')} {alert.get('direction')} {threshold}"
                body = f"Trigger: {coin.title()} {alert.get('metric')} is {val} ({alert.get('direction')} {threshold})."
                result = send_email(subject, body)
                st.session_state["alert_last_sent"][idx] = datetime.now().isoformat(timespec="seconds")
                if result == "sent":
                    st.info("Email notification sent")
                elif result:
                    st.warning(f"Email send failed: {result}")


def as_table(db: Dict[str, dict]):
    rows = []
    for cid, info in db.items():
        rows.append({
            "Coin": info.get("name", cid.title()),
            "Price (USD)": info.get("current_price"),
            "24h": info.get("price_change_percentage_24h"),
            "7d": info.get("price_change_percentage_7d"),
            "Market Cap": info.get("market_cap"),
            "Energy Use": info.get("energy_use", "n/a"),
            "Sustainability": info.get("sustainability_score", "n/a"),
            "Risk": risk_label(info),
        })
    return rows


def risk_label(info: Dict[str, dict]) -> str:
    p24 = info.get("price_change_percentage_24h")
    sus = info.get("sustainability_score", 0)
    vol = abs(p24) if isinstance(p24, (int, float)) else 0
    # Simple heuristic: higher vol and lower sustainability => higher risk
    score = vol * (1.0 - float(sus or 0))
    if score >= 0.5:
        return "High"
    if score >= 0.2:
        return "Medium"
    return "Low"


tab_overview, tab_price, tab_trending, tab_growth, tab_profit, tab_sustain, tab_compare, tab_charts, tab_history, tab_details = st.tabs(
    ["Overview", "Price", "Trending", "Growth", "Profitable", "Sustainable", "Compare", "Charts", "History", "Details"]
)

with tab_overview:
    st.subheader("Overview")
    import pandas as pd
    df_overview = pd.DataFrame(as_table(db))
    st.dataframe(df_overview, use_container_width=True)
    csv_overview = df_overview.to_csv(index=False).encode("utf-8")
    st.download_button("Download Overview CSV", data=csv_overview, file_name="overview.csv", mime="text/csv")

with tab_price:
    st.subheader("Price")
    cid = st.selectbox("Coin", options=list(db.keys()), format_func=lambda c: db[c].get("name", c.title()), key="price_coin_select")
    info = db.get(cid, {})
    col1, col2, col3 = st.columns(3)
    col1.metric("Price (USD)", f"{info.get('current_price', 'n/a')}")
    col2.metric("24h", f"{info.get('price_change_percentage_24h', 'n/a')}")
    col3.metric("7d", f"{info.get('price_change_percentage_7d', 'n/a')}")
    st.caption(f"Energy: {info.get('energy_use', 'n/a')} | Sustainability: {info.get('sustainability_score', 'n/a')}")
    st.caption(f"Risk: {risk_label(info)}")

with tab_trending:
    st.subheader("Trending (positive 24h)")
    items = [
        (cid, info.get("price_change_percentage_24h")) for cid, info in db.items()
        if info.get("price_change_percentage_24h") is not None and info.get("price_change_percentage_24h") > 0
    ]
    if not items:
        st.info("No positive 24h movers among tracked coins.")
    else:
        items.sort(key=lambda x: x[1], reverse=True)
        st.dataframe([
            {"Coin": db[cid].get("name", cid.title()), "24h": change} for cid, change in items
        ], use_container_width=True)

with tab_growth:
    st.subheader("Growth picks (positive 7d + sustainability >= 0.7)")
    items = []
    for cid, info in db.items():
        p7 = info.get("price_change_percentage_7d")
        sus = info.get("sustainability_score", 0)
        if p7 is not None and p7 > 0 and sus >= 0.7:
            items.append((cid, p7))
    if not items:
        st.info("No coins meet the growth + sustainability criteria.")
    else:
        items.sort(key=lambda x: x[1], reverse=True)
        st.dataframe([
            {"Coin": db[cid].get("name", cid.title()), "7d": change} for cid, change in items
        ], use_container_width=True)

with tab_profit:
    st.subheader("Profitable (high market cap + positive 24h)")
    items = []
    for cid, info in db.items():
        mc = info.get("market_cap")
        p24 = info.get("price_change_percentage_24h")
        if mc and p24 and p24 > 0:
            items.append((cid, mc, p24))
    if not items:
        st.info("No high-cap coins with positive 24h change.")
    else:
        items.sort(key=lambda x: (x[1], x[2]), reverse=True)
        st.dataframe([
            {"Coin": db[cid].get("name", cid.title()), "Market Cap": mc, "24h": p24}
            for cid, mc, p24 in items
        ], use_container_width=True)

with tab_sustain:
    st.subheader("Sustainable")
    best = max(db.items(), key=lambda kv: kv[1].get("sustainability_score", 0))
    info = best[1]
    st.success(f"Consider {info.get('name', best[0].title())} based on sustainability.")
    st.caption(f"Energy: {info.get('energy_use', 'n/a')} | Sustainability: {info.get('sustainability_score', 'n/a')}")

with tab_compare:
    st.subheader("Compare")
    options = list(db.keys())
    c1 = st.selectbox("Coin 1", options=options, index=0, format_func=lambda c: db[c].get("name", c.title()), key="compare_coin1_select")
    c2 = st.selectbox("Coin 2", options=options, index=min(1, len(options)-1), format_func=lambda c: db[c].get("name", c.title()), key="compare_coin2_select")
    i1 = db.get(c1, {})
    i2 = db.get(c2, {})
    col1, col2 = st.columns(2)
    with col1:
        st.caption(i1.get("name", c1.title()))
        st.metric("Price (USD)", f"{i1.get('current_price', 'n/a')}")
        st.metric("24h", f"{i1.get('price_change_percentage_24h', 'n/a')}")
        st.metric("7d", f"{i1.get('price_change_percentage_7d', 'n/a')}")
        st.caption(f"Energy: {i1.get('energy_use', 'n/a')} | Sustainability: {i1.get('sustainability_score', 'n/a')} | Risk: {risk_label(i1)}")
    with col2:
        st.caption(i2.get("name", c2.title()))
        st.metric("Price (USD)", f"{i2.get('current_price', 'n/a')}")
        st.metric("24h", f"{i2.get('price_change_percentage_24h', 'n/a')}")
        st.metric("7d", f"{i2.get('price_change_percentage_7d', 'n/a')}")
        st.caption(f"Energy: {i2.get('energy_use', 'n/a')} | Sustainability: {i2.get('sustainability_score', 'n/a')} | Risk: {risk_label(i2)}")

with tab_charts:
    st.subheader("Charts")
    try:
        import pandas as pd
        import altair as alt
        df = pd.DataFrame(as_table(db))
        df = df.replace({None: float('nan')})

        st.markdown("**24h Change (%)**")
        chart_24h = alt.Chart(df).mark_bar().encode(
            x=alt.X('Coin', sort='-y'),
            y=alt.Y('24h:Q'),
            color=alt.condition(alt.datum['24h'] > 0, alt.value('#2ca02c'), alt.value('#d62728')),
            tooltip=['Coin', '24h']
        ).properties(height=300)
        st.altair_chart(chart_24h, use_container_width=True)

        st.markdown("**7d Change (%)**")
        chart_7d = alt.Chart(df).mark_bar().encode(
            x=alt.X('Coin', sort='-y'),
            y=alt.Y('7d:Q'),
            color=alt.condition(alt.datum['7d'] > 0, alt.value('#2ca02c'), alt.value('#d62728')),
            tooltip=['Coin', '7d']
        ).properties(height=300)
        st.altair_chart(chart_7d, use_container_width=True)

        st.markdown("**Market Cap (USD)**")
        chart_mc = alt.Chart(df).mark_bar().encode(
            x=alt.X('Coin', sort='-y'),
            y=alt.Y('Market Cap:Q'),
            tooltip=['Coin', 'Market Cap']
        ).properties(height=300)
        st.altair_chart(chart_mc, use_container_width=True)
        
        st.markdown("**Volatility (abs change)**")
        df_vol = df.copy()
        df_vol['Abs 24h'] = df_vol['24h'].abs()
        df_vol['Abs 7d'] = df_vol['7d'].abs()
        chart_vol24 = alt.Chart(df_vol).mark_bar().encode(
            x=alt.X('Coin', sort='-y'),
            y=alt.Y('Abs 24h:Q'),
            tooltip=['Coin', 'Abs 24h']
        ).properties(title='Absolute 24h Change', height=280)
        chart_vol7 = alt.Chart(df_vol).mark_bar().encode(
            x=alt.X('Coin', sort='-y'),
            y=alt.Y('Abs 7d:Q'),
            tooltip=['Coin', 'Abs 7d']
        ).properties(title='Absolute 7d Change', height=280)
        st.altair_chart(chart_vol24, use_container_width=True)
        st.altair_chart(chart_vol7, use_container_width=True)
        # Export chart data
        csv_charts = df.to_csv(index=False).encode("utf-8")
        st.download_button("Download Charts CSV", data=csv_charts, file_name="charts_data.csv", mime="text/csv")
        csv_vol = df_vol.to_csv(index=False).encode("utf-8")
        st.download_button("Download Volatility CSV", data=csv_vol, file_name="volatility_data.csv", mime="text/csv")
    except Exception as e:
        st.warning(f"Chart rendering failed: {e}")

with tab_history:
    st.subheader("History")
    try:
        import pandas as pd
        import requests
        import altair as alt

        options = list(db.keys())
        if not options:
            st.info("No tracked coins. Add some from the sidebar.")
        else:
            h_coin = st.selectbox("Coin", options=options, format_func=lambda c: db[c].get("name", c.title()), key="history_coin_select")
            h_days = st.selectbox("Range (days)", options=[7, 30, 90, 365], index=1, key="history_days_select")

            @st.cache_data(ttl=300)
            def fetch_market_chart(cid: str, days: int) -> pd.DataFrame:
                url = f"https://api.coingecko.com/api/v3/coins/{cid}/market_chart"
                params = {"vs_currency": "usd", "days": str(days)}
                r = requests.get(url, params=params, timeout=10)
                r.raise_for_status()
                data = r.json()
                prices = data.get("prices", [])
                vols = data.get("total_volumes", [])
                dfp = pd.DataFrame(prices, columns=["ts", "price"]) if prices else pd.DataFrame(columns=["ts", "price"])
                dfv = pd.DataFrame(vols, columns=["ts", "volume"]) if vols else pd.DataFrame(columns=["ts", "volume"])
                df = pd.merge(dfp, dfv, on="ts", how="left")
                df["date"] = pd.to_datetime(df["ts"], unit="ms")
                return df[["date", "price", "volume"]]

            df_hist = fetch_market_chart(h_coin, int(h_days))

            show_sma = st.checkbox("Show SMA", value=True, key="history_show_sma")
            sma_period = st.selectbox("SMA period", options=[7, 14, 30], index=0, key="history_sma_period")
            show_ema = st.checkbox("Show EMA", value=False, key="history_show_ema")
            ema_period = st.selectbox("EMA period", options=[7, 14, 30], index=1, key="history_ema_period")

            df_plot = df_hist.copy()
            if show_sma:
                df_plot["SMA"] = df_plot["price"].rolling(window=int(sma_period)).mean()
            if show_ema:
                df_plot["EMA"] = df_plot["price"].ewm(span=int(ema_period), adjust=False).mean()

            # Theme and legend controls
            theme = st.selectbox("Theme", options=["Classic", "Dark", "Colorblind"], index=0, key="history_theme")
            show_legend = st.checkbox("Show legend", value=True, key="history_show_legend")
            if theme == "Classic":
                colors = {"Price": "#1f77b4", "SMA": "#ff7f0e", "EMA": "#2ca02c"}
            elif theme == "Dark":
                colors = {"Price": "#8ecae6", "SMA": "#ffb703", "EMA": "#219ebc"}
            else:
                colors = {"Price": "#0072B2", "SMA": "#D55E00", "EMA": "#009E73"}

            series_cols = ["Price"] + (["SMA"] if show_sma else []) + (["EMA"] if show_ema else [])
            df_long = pd.DataFrame({"date": df_plot["date"].values})
            df_long["Price"] = df_plot["price"].values
            if "SMA" in series_cols:
                df_long["SMA"] = df_plot["SMA"].values
            if "EMA" in series_cols:
                df_long["EMA"] = df_plot["EMA"].values
            df_long = df_long.melt(id_vars=["date"], value_vars=series_cols, var_name="Series", value_name="value")

            color_scale = alt.Scale(domain=series_cols, range=[colors[s] for s in series_cols])
            chart_price = alt.Chart(df_long).mark_line().encode(
                x=alt.X("date:T", title="Date"),
                y=alt.Y("value:Q", title="Price (USD)"),
                color=alt.Color("Series:N", scale=color_scale, legend=(alt.Legend(title="Series") if show_legend else None)),
                tooltip=["date", "Series", "value"],
            )
            if show_legend:
                selection = alt.selection_multi(fields=["Series"], bind="legend")
                chart_price = chart_price.add_selection(selection).transform_filter(selection)
            chart_price = chart_price.properties(height=320)
            st.altair_chart(chart_price, use_container_width=True)

            chart_vol = alt.Chart(df_plot).mark_bar(color="#888").encode(
                x=alt.X("date:T", title="Date"),
                y=alt.Y("volume:Q", title="Volume"),
                tooltip=["date", "volume"],
            ).properties(height=120)
            st.altair_chart(chart_vol, use_container_width=True)

            csv_hist = df_hist.to_csv(index=False).encode("utf-8")
            st.download_button("Download History CSV", data=csv_hist, file_name=f"{h_coin}_history_{h_days}d.csv", mime="text/csv")
    except Exception as e:
        st.warning(f"History rendering failed: {e}")

def get_coin_details(cid: str) -> Dict[str, Optional[str]]:
    try:
        import requests
        url = f"https://api.coingecko.com/api/v3/coins/{cid}"
        params = {
            "localization": "false",
            "tickers": "false",
            "market_data": "false",
            "community_data": "false",
            "developer_data": "true",
            "sparkline": "false",
        }
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
        links = data.get('links', {})

        def first(lst: List[str]) -> Optional[str]:
            for v in lst or []:
                if v:
                    return v
            return None

        # Best-effort whitepaper: pick any link containing 'whitepaper'
        def guess_whitepaper(links_obj: Dict) -> Optional[str]:
            for key, val in links_obj.items():
                if isinstance(val, list):
                    for u in val:
                        if isinstance(u, str) and 'whitepaper' in u.lower():
                            return u
                elif isinstance(val, str) and 'whitepaper' in val.lower():
                    return val
            return None

        homepage = first(links.get('homepage', []))
        explorer = first(links.get('blockchain_site', []))
        github = first((links.get('repos_url', {}) or {}).get('github', []))
        forum = first(links.get('official_forum_url', []))
        subreddit = links.get('subreddit_url')
        whitepaper = guess_whitepaper(links)

        return {
            'homepage': homepage,
            'explorer': explorer,
            'github': github,
            'forum': forum,
            'subreddit': subreddit,
            'whitepaper': whitepaper,
        }
    except Exception:
        return {
            'homepage': None,
            'explorer': None,
            'github': None,
            'forum': None,
            'subreddit': None,
            'whitepaper': None,
        }

with tab_details:
    st.subheader("Per-Coin Details")
    options = list(db.keys())
    if not options:
        st.info("No tracked coins. Add some from the sidebar.")
    else:
        cid = st.selectbox("Coin", options=options, format_func=lambda c: db[c].get("name", c.title()), key="details_coin_select")
        details = get_coin_details(cid)
        cold1, cold2 = st.columns(2)
        with cold1:
            st.markdown("**Homepage**")
            st.write(details.get('homepage') or 'n/a')
            st.markdown("**Explorer**")
            st.write(details.get('explorer') or 'n/a')
            st.markdown("**Github**")
            st.write(details.get('github') or 'n/a')
        with cold2:
            st.markdown("**Forum**")
            st.write(details.get('forum') or 'n/a')
            st.markdown("**Subreddit**")
            st.write(details.get('subreddit') or 'n/a')
            st.markdown("**Whitepaper**")
            st.write(details.get('whitepaper') or 'n/a')