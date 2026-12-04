"""Trading calendar abstraction built strictly from observed trading sessions."""

from __future__ import annotations

from dataclasses import dataclass
import pandas as pd


@dataclass
class TradingCalendar:
    """Ordered trading session calendar derived from observed benchmark/market dates."""

    sessions: pd.DatetimeIndex

    @classmethod
    def from_dates(cls, dates: pd.Series | pd.DatetimeIndex | list) -> "TradingCalendar":
        idx = pd.DatetimeIndex(pd.to_datetime(dates)).dropna().unique().sort_values()
        if len(idx) == 0:
            raise ValueError("Cannot build TradingCalendar from empty date sequence.")
        return cls(sessions=idx)

    def is_trading_day(self, dt: str | pd.Timestamp) -> bool:
        ts = pd.Timestamp(dt).normalize()
        return ts in self.sessions

    def next_trading_day(self, dt: str | pd.Timestamp, steps: int = 1) -> pd.Timestamp:
        """Map any calendar date to the strictly subsequent trading session (+steps)."""
        if steps < 1:
            raise ValueError("steps must be >= 1 for strict future trading day mapping.")
        ts = pd.Timestamp(dt).normalize()
        pos = int(self.sessions.searchsorted(ts, side="right"))
        target = pos + (steps - 1)
        if target >= len(self.sessions):
            return pd.NaT
        return self.sessions[target]

    def on_or_after(self, dt: str | pd.Timestamp) -> pd.Timestamp:
        """Return dt if it is a trading day, else the next valid trading day."""
        ts = pd.Timestamp(dt).normalize()
        pos = int(self.sessions.searchsorted(ts, side="left"))
        if pos >= len(self.sessions):
            return pd.NaT
        return self.sessions[pos]

    def align_price_matrix(
        self,
        price_frames: dict[str, pd.DataFrame],
        price_col: str = "Adj Close",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """Align ticker price series onto observed trading sessions without silent forward-filling."""
        idx = self.sessions
        if start_date:
            idx = idx[idx >= pd.Timestamp(start_date)]
        if end_date:
            idx = idx[idx <= pd.Timestamp(end_date)]

        series_map: dict[str, pd.Series] = {}
        for ticker, df in price_frames.items():
            if df.empty:
                continue
            tmp = df.copy()
            tmp["Date"] = pd.to_datetime(tmp["Date"]).dt.normalize()
            if tmp["Date"].duplicated().any():
                tmp = tmp.drop_duplicates(subset=["Date"], keep="last")
            s = tmp.set_index("Date")[price_col].astype(float)
            series_map[ticker] = s.reindex(idx)

        panel = pd.DataFrame(series_map, index=idx)
        panel.index.name = "Date"
        return panel
