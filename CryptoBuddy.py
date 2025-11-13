# -*- coding: utf-8 -*-
"""
CryptoBuddy - Live Data + Expanded Features (Emoji-Free)

Features:
- Live market data via CoinGecko (price, market cap, 24h/7d change)
- Intents: help, price <coin>, trending, growth, profitable, sustainable,
  compare <coin1> vs <coin2>, refresh, exit
- Simple sustainability model retained for educational guidance

Note: This script uses the public CoinGecko API via requests.
"""

import sys
import time
from typing import Dict, List, Optional

try:
    import requests
except Exception:
    requests = None  # We'll handle missing dependency gracefully


# Static sustainability/energy info
STATIC_INFO = {
    "bitcoin": {"energy_use": "high", "sustainability_score": 0.3},
    "ethereum": {"energy_use": "medium", "sustainability_score": 0.6},
    "cardano": {"energy_use": "low", "sustainability_score": 0.8},
    # Additional coins (heuristic sustainability estimates)
    "solana": {"energy_use": "low", "sustainability_score": 0.75},
    "ripple": {"energy_use": "low", "sustainability_score": 0.7},
    "polkadot": {"energy_use": "medium", "sustainability_score": 0.65},
    "litecoin": {"energy_use": "medium", "sustainability_score": 0.55},
    "binancecoin": {"energy_use": "medium", "sustainability_score": 0.6},
}


# Map common names/symbols to CoinGecko ids
COIN_IDS = {
    "bitcoin": "bitcoin",
    "btc": "bitcoin",
    "ethereum": "ethereum",
    "eth": "ethereum",
    "cardano": "cardano",
    "ada": "cardano",
    "solana": "solana",
    "sol": "solana",
    "ripple": "ripple",
    "xrp": "ripple",
    "polkadot": "polkadot",
    "dot": "polkadot",
    "litecoin": "litecoin",
    "ltc": "litecoin",
    "binance": "binancecoin",
    "bnb": "binancecoin",
}


def format_percent(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.2f}%"


def fetch_live_data(ids: List[str]) -> Dict[str, dict]:
    """Fetch live market data for given CoinGecko ids.

    Returns dict keyed by id with fields: current_price, market_cap,
    price_change_percentage_24h, price_change_percentage_7d.
    """
    unique_ids = sorted(set(ids))
    result: Dict[str, dict] = {}

    if not unique_ids:
        return result

    if requests is None:
        print("CryptoBuddy: 'requests' not installed. Run 'pip install requests'.")
        return result

    url = "https://api.coingecko.com/api/v3/coins/markets"
    params = {
        "vs_currency": "usd",
        "ids": ",".join(unique_ids),
        "order": "market_cap_desc",
        "per_page": len(unique_ids),
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h,7d",
    }
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print(f"CryptoBuddy: Failed to fetch live data: {e}")
        return result

    for item in data:
        cid = item.get("id")
        if not cid:
            continue
        result[cid] = {
            "name": item.get("name"),
            "symbol": item.get("symbol"),
            "current_price": item.get("current_price"),
            "market_cap": item.get("market_cap"),
            # CoinGecko fields can vary; guard for missing keys
            "price_change_percentage_24h": item.get("price_change_percentage_24h"),
            "price_change_percentage_7d": item.get("price_change_percentage_7d_in_currency")
            or item.get("price_change_percentage_7d"),
        }

    return result


def merge_live_and_static(live: Dict[str, dict]) -> Dict[str, dict]:
    """Merge live data with static sustainability info."""
    merged: Dict[str, dict] = {}
    for cid in set(list(STATIC_INFO.keys()) + list(live.keys())):
        merged[cid] = {
            **{"name": cid.title()},
            **live.get(cid, {}),
            **STATIC_INFO.get(cid, {}),
        }
    return merged


def print_help():
    print(
        "\nCommands you can try:\n"
        "- help                                  Show this menu\n"
        "- price <coin>                          Current price (usd)\n"
        "- trending                              Positive 24h movers\n"
        "- growth                                Positive 7d movers with sustainability\n"
        "- profitable                            High market cap with positive 24h\n"
        "- sustainable                           Highest sustainability score\n"
        "- compare <coin1> vs <coin2>            Compare two coins\n"
        "- refresh                               Refresh live data\n"
        "- exit                                  Quit\n"
    )


def coin_from_text(text: str) -> Optional[str]:
    text = text.lower()
    for k, v in COIN_IDS.items():
        if k in text:
            return v
    return None


def parse_compare(text: str) -> Optional[List[str]]:
    text = text.lower().replace(" and ", " vs ")
    if "compare" in text and " vs " in text:
        parts = text.split("compare", 1)[-1].strip()
        left, right = [p.strip() for p in parts.split(" vs ", 1)]
        c1 = COIN_IDS.get(left, coin_from_text(left))
        c2 = COIN_IDS.get(right, coin_from_text(right))
        if c1 and c2:
            return [c1, c2]
    return None


def show_price(db: Dict[str, dict], coin: str):
    info = db.get(coin)
    if not info or info.get("current_price") is None:
        print("CryptoBuddy: Price unavailable. Try 'refresh' to fetch live data.")
        return
    print(
        f"CryptoBuddy: {info.get('name')} price is ${info['current_price']:,} "
        f"(24h {format_percent(info.get('price_change_percentage_24h'))}, "
        f"7d {format_percent(info.get('price_change_percentage_7d'))})."
    )


def show_trending(db: Dict[str, dict]):
    items = [
        (cid, info.get("price_change_percentage_24h")) for cid, info in db.items()
    ]
    items = [i for i in items if i[1] is not None and i[1] > 0]
    if not items:
        print("CryptoBuddy: No positive 24h movers right now.")
        return
    items.sort(key=lambda x: x[1], reverse=True)
    names = [db[cid].get("name", cid.title()) for cid, _ in items]
    print(f"CryptoBuddy: Trending up (24h): {', '.join(names)}")


def show_growth(db: Dict[str, dict]):
    items = []
    for cid, info in db.items():
        p7 = info.get("price_change_percentage_7d")
        sus = info.get("sustainability_score", 0)
        if p7 is not None and p7 > 0 and sus >= 0.7:
            items.append((cid, p7))
    if not items:
        print("CryptoBuddy: No coins meet growth + sustainability criteria now.")
        return
    items.sort(key=lambda x: x[1], reverse=True)
    names = [db[cid].get("name", cid.title()) for cid, _ in items]
    print(f"CryptoBuddy: Long-term growth picks: {', '.join(names)}")


def show_profitable(db: Dict[str, dict]):
    # Heuristic: high market cap + positive 24h change
    items = []
    for cid, info in db.items():
        mc = info.get("market_cap")
        p24 = info.get("price_change_percentage_24h")
        if mc and p24 and p24 > 0:
            items.append((cid, mc, p24))
    if not items:
        print("CryptoBuddy: No high-cap coins with positive 24h change now.")
        return
    items.sort(key=lambda x: (x[1], x[2]), reverse=True)
    names = [db[cid].get("name", cid.title()) for cid, _, _ in items]
    print(f"CryptoBuddy: Most profitable options right now: {', '.join(names)}")


def show_sustainable(db: Dict[str, dict]):
    best = max(db.items(), key=lambda kv: kv[1].get("sustainability_score", 0))
    print(f"CryptoBuddy: Based on sustainability, consider {best[1].get('name', best[0].title())}.")


def show_compare(db: Dict[str, dict], c1: str, c2: str):
    i1 = db.get(c1, {})
    i2 = db.get(c2, {})
    def row(info):
        return (
            f"${info.get('current_price', 'n/a'):,}" if info.get('current_price') is not None else "n/a",
            format_percent(info.get("price_change_percentage_24h")),
            format_percent(info.get("price_change_percentage_7d")),
            info.get("energy_use", "n/a"),
            info.get("sustainability_score", "n/a"),
        )
    p1 = row(i1)
    p2 = row(i2)
    print("CryptoBuddy: Compare")
    print(
        f"- {i1.get('name', c1.title())}: price {p1[0]}, 24h {p1[1]}, 7d {p1[2]}, "
        f"energy {p1[3]}, sustainability {p1[4]}"
    )
    print(
        f"- {i2.get('name', c2.title())}: price {p2[0]}, 24h {p2[1]}, 7d {p2[2]}, "
        f"energy {p2[3]}, sustainability {p2[4]}"
    )


def main():
    print("Hello! I'm CryptoBuddy - your green & growth-friendly crypto guide!")
    print_help()

    # Initial live fetch
    tracked = ["bitcoin", "ethereum", "cardano"]
    live = fetch_live_data(tracked)
    db = merge_live_and_static(live)

    try:
        while True:
            user_query = input("You: ").strip().lower()

            if not user_query:
                continue

            if "exit" in user_query or "bye" in user_query or user_query == "quit":
                print("CryptoBuddy: Stay sharp! Always do your own research. Goodbye!")
                break

            if user_query in {"help", "menu", "commands"}:
                print_help()
                continue

            if user_query.startswith("price "):
                coin = coin_from_text(user_query)
                if coin:
                    show_price(db, coin)
                else:
                    print("CryptoBuddy: Please specify a known coin (bitcoin, ethereum, cardano).")
                continue

            if "compare" in user_query and (" vs " in user_query or " and " in user_query):
                pair = parse_compare(user_query)
                if pair:
                    show_compare(db, pair[0], pair[1])
                else:
                    print("CryptoBuddy: Try 'compare bitcoin vs ethereum'.")
                continue

            if "refresh" in user_query:
                live = fetch_live_data(tracked)
                db = merge_live_and_static(live)
                print("CryptoBuddy: Live data refreshed.")
                continue

            if "trending" in user_query or "rising" in user_query:
                show_trending(db)
                continue

            if "long-term" in user_query or "growth" in user_query:
                show_growth(db)
                continue

            if "most profitable" in user_query or "best investment" in user_query or "profitable" in user_query:
                show_profitable(db)
                continue

            if "sustainable" in user_query or "sustainability" in user_query:
                show_sustainable(db)
                continue

            # If a coin name is present, default to showing price
            coin_guess = coin_from_text(user_query)
            if coin_guess:
                show_price(db, coin_guess)
                continue

            print("CryptoBuddy: Not sure about that. Type 'help' for commands.")
    except KeyboardInterrupt:
        print("\nCryptoBuddy: Interrupted. Goodbye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
