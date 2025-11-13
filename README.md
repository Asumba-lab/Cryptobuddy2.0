# CryptoBuddy

CryptoBuddy is a Streamlit-powered dashboard for tracking cryptocurrency prices with sustainability context, volatility insights, and research links. It integrates live data from CoinGecko, enriches it with static sustainability information, and provides interactive tools for comparison, alerts, charting, and export.

## Highlights

- Live overview of selected coins with 24h/7d changes, market cap, energy use, and a simple risk heuristic.
- Global search with autocomplete to add new coins from CoinGecko.
- Persist tracked coin selections via `config.json`.
- Charts tab for 24h/7d performance and market cap, plus volatility (absolute change) bars.
- History tab with price/volume charts, SMA/EMA overlays, legend toggle, and theme options.
- Per-coin details with official links (homepage, explorer, GitHub, forum, subreddit, whitepaper).
- Alerts for price and percent changes, shown in the sidebar and main area. Optional email notifications.
- CSV export for overview, charts, volatility, and historical data.
- Caching for API calls with manual clear button and last updated indicator.

## Folder Structure

- `CryptoBuddy.py`: Backend utilities for fetching live data and merging with static coin info.
- `streamlit_app.py`: Streamlit UI with search, tabs, charts, alerts, and details.
- `requirements.txt`: Python dependencies for the app.
- `config.json` (generated): Stores your tracked coin selections.
- `README.md`: Project documentation.

## Setup

1. Install Python 3.10+.
2. Create a virtual environment (optional but recommended).
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Run the app:

   ```bash
   streamlit run streamlit_app.py --server.headless true --browser.gatherUsageStats false --server.port 8501
   ```

5. Open the app in your browser at `http://localhost:8501`.

## Using the App

### Sidebar

- Search: Type a name or symbol; pick a suggestion and add it to tracked.
- Tracked coins: Multiselect to control which coins appear in tabs.
- Refresh data: Fetches fresh data immediately (otherwise cached for ~120s).
- Save selection: Persists tracked coins to `config.json`.
- Last updated: Shows the timestamp of the latest cached pull.
- Clear cache: Manually invalidates cached data for a full refresh on next load.

### Alerts

- Configure an alert: Choose coin, metric (`Price (USD)`, `24h %`, `7d %`), direction (Above/Below), and a threshold.
- Active alerts display in the sidebar and under a “Notifications” section in the main area when triggered.
- Email notifications (optional): In the sidebar expander, provide SMTP settings and credentials, enable notifications, and set a cooldown to prevent spam. Alerts send a simple email when triggered.
  - Note: Credentials are not persisted and remain in memory for the session.

### Tabs

- Overview: Table of key metrics and a button to export to CSV.
- Price: Quick look at metrics for a selected coin.
- Trending: Positive 24h movers among tracked coins.
- Growth: Positive 7d movers with good sustainability scores.
- Profitable: High market cap coins with positive 24h change.
- Sustainable: Highlights the most sustainable coin.
- Compare: Side-by-side metrics for two coins.
- Charts: Bar charts for 24h/7d change and market cap, plus volatility bars. Export chart and volatility data to CSV.
- History: Interactive price/volume chart with:
  - Range selection (7/30/90/365 days)
  - SMA/EMA overlays with configurable periods
  - Legend toggle and color themes (`Classic`, `Dark`, `Colorblind`)
  - CSV export of the historical series
- Details: Official links for research (homepage, explorer, GitHub, forum, subreddit, whitepaper).

## Configuration

- `config.json` holds your tracked coin list. It’s created automatically after you save a selection.
- Email settings are stored only in memory via Streamlit’s session state for security.

## Caching

- API responses for tracked coin data and historical charts are cached to reduce rate-limits and improve responsiveness.
- Use the “Clear cache” button in the sidebar to invalidate cached data.
- The sidebar shows the “Last updated” timestamp for the tracked coin data.

## Risk and Sustainability

- Risk label is a simple heuristic: higher 24h volatility and lower sustainability score increases risk.
- Sustainability information is static and heuristic; always verify with reputable sources.

## Extending

- Add more indicators (RSI, MACD) to the History tab.
- Add portfolio tracking and P&L with allocation charts.
- Implement correlation heatmaps across tracked coins.
- Persist UI theme, alert presets, and favorites.

## Troubleshooting

- If you see duplicate widget ID errors, assign unique `key=` values to similar widgets across tabs.
- If charts don’t expand, use `use_container_width=True` on `st.altair_chart` rather than Altair’s `.properties()`.
- If CoinGecko rate-limits, refresh after a short delay or rely on cached data.

## License

This project is intended for educational and personal use. Do your own research; cryptocurrency investments carry risk.