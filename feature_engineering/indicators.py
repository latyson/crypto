from __future__ import annotations

import pandas as pd
import ta


def add_trend_indicators(df: pd.DataFrame, fast_ema: int = 21, slow_ema: int = 55) -> pd.DataFrame:
    df = df.copy()
    df[f"ema_{fast_ema}"] = ta.trend.ema_indicator(df["close"], window=fast_ema)
    df[f"ema_{slow_ema}"] = ta.trend.ema_indicator(df["close"], window=slow_ema)
    macd = ta.trend.MACD(df["close"])
    df["macd"] = macd.macd()
    df["macd_signal"] = macd.macd_signal()
    df["macd_hist"] = macd.macd_diff()
    return df


def add_oscillators(
    df: pd.DataFrame,
    rsi_period: int = 14,
    stoch_k: int = 14,
    stoch_d: int = 3,
) -> pd.DataFrame:
    df = df.copy()
    df["rsi"] = ta.momentum.rsi(df["close"], window=rsi_period)
    stoch = ta.momentum.StochasticOscillator(
        high=df["high"],
        low=df["low"],
        close=df["close"],
        window=stoch_k,
        smooth_window=stoch_d,
    )
    df["stoch_k"] = stoch.stoch()
    df["stoch_d"] = stoch.stoch_signal()
    return df


def add_volatility_indicators(df: pd.DataFrame, atr_period: int = 14) -> pd.DataFrame:
    df = df.copy()
    atr = ta.volatility.average_true_range(
        high=df["high"],
        low=df["low"],
        close=df["close"],
        window=atr_period,
    )
    df["atr"] = atr
    boll = ta.volatility.BollingerBands(close=df["close"])
    df["bb_high"] = boll.bollinger_hband()
    df["bb_low"] = boll.bollinger_lband()
    df["bb_width"] = (df["bb_high"] - df["bb_low"]) / df["close"]
    return df


def add_volume_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["obv"] = ta.volume.on_balance_volume(close=df["close"], volume=df["volume"])
    return df


def build_feature_frame(
    df: pd.DataFrame,
    fast_ema: int = 21,
    slow_ema: int = 55,
    rsi_period: int = 14,
    atr_period: int = 14,
) -> pd.DataFrame:
    df_feat = add_trend_indicators(df, fast_ema=fast_ema, slow_ema=slow_ema)
    df_feat = add_oscillators(df_feat, rsi_period=rsi_period)
    df_feat = add_volatility_indicators(df_feat, atr_period=atr_period)
    df_feat = add_volume_indicators(df_feat)
    return df_feat
