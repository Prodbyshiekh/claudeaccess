import pandas as pd


def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(0)


def calculate_ema(series, period=20):
    return series.ewm(span=period, adjust=False).mean()


def calculate_bollinger_bands(series, period=20):
    sma = series.rolling(window=period).mean()
    std = series.rolling(window=period).std()
    upper_band = sma + (std * 2)
    lower_band = sma - (std * 2)
    return upper_band.fillna(0), lower_band.fillna(0)


def categorize_market_behavior(rsi, ema_slope, latest_price, upper_band, lower_band):
    print(f"RSI: {rsi.iloc[-1]:.2f}, EMA slope: {ema_slope:.6f}, Price: {latest_price:.6f}")
    print(f"Upper BB: {upper_band.iloc[-1]:.6f}, Lower BB: {lower_band.iloc[-1]:.6f}")
    if rsi.iloc[-1] > 70 or (latest_price > upper_band.iloc[-1] and ema_slope > 0):
        return "bullish"
    elif rsi.iloc[-1] < 30 or (latest_price < lower_band.iloc[-1] and ema_slope < 0):
        return "bearish"
    else:
        return "flat"
