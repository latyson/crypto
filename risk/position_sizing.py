from __future__ import annotations

from dataclasses import dataclass

from config.settings import RiskSettings


@dataclass
class PositionSizingResult:
    size_in_base: float
    notional_in_quote: float
    stop_loss_price: float
    take_profit_price: float | None


class RiskManager:
    def __init__(self, settings: RiskSettings):
        self.settings = settings

    def compute_position_size(
        self,
        account_balance: float,
        entry_price: float,
        atr: float,
        side: str,
        reward_risk: float = 2.0,
    ) -> PositionSizingResult:
        if atr <= 0 or entry_price <= 0 or account_balance <= 0:
            return PositionSizingResult(0.0, 0.0, entry_price, None)

        risk_amount = account_balance * self.settings.risk_per_trade_pct / 100.0
        stop_distance = self.settings.hard_stop_atr_multiplier * atr
        if stop_distance <= 0:
            return PositionSizingResult(0.0, 0.0, entry_price, None)

        qty = risk_amount / stop_distance
        notional = qty * entry_price

        if side == "buy":
            stop_loss_price = entry_price - stop_distance
            take_profit_price = entry_price + stop_distance * reward_risk
        else:
            stop_loss_price = entry_price + stop_distance
            take_profit_price = entry_price - stop_distance * reward_risk

        return PositionSizingResult(
            size_in_base=qty,
            notional_in_quote=notional,
            stop_loss_price=stop_loss_price,
            take_profit_price=take_profit_price,
        )
