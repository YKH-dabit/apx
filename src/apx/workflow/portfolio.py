"""PortfolioRiskRunner - portfolio risk budget backtest."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

import polars as pl

from apx.contract import ContractSpec
from apx.core import FeatureKey
from apx.profile import ContainerProfile, FeatureSpec, StageProfile
from apx.wire import Wire
from apx.evaluation.metrics import PerformanceMetrics
from apx.workflow.sink import OutcomeSink

if TYPE_CHECKING:
    from apx.context import Context
    from apx.data.registry import DataRegistry


PORTFOLIO_EXECUTION_PROFILE = StageProfile(
    name="portfolio",
    stage="execution",
    features=[
        FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
        FeatureSpec("pnl_notional", {}, "compute_pnl_notional", [], 1),
        FeatureSpec("equity", {"initial": 1.0, "pnl_key": "pnl_notional"}, "compute_equity", [], 0),
        FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
    ],
)


@dataclass
class PortfolioInstrument:
    """Instrument in a portfolio."""

    asset_class: str
    symbol: str
    profile: ContainerProfile
    contract_spec: ContractSpec
    risk_weight: float = 1.0


@dataclass
class PortfolioConfig:
    """Portfolio configuration."""

    instruments: list[PortfolioInstrument]
    total_risk_budget: float = 1.0
    rebalance_frequency: str = "daily"
    start: str | None = None
    end: str | None = None


class RiskModel(Protocol):
    """Risk model interface."""

    def compute_weights(
        self,
        target_positions: dict[str, pl.Series],
        prices: dict[str, pl.Series],
        config: PortfolioConfig,
    ) -> dict[str, pl.Series]:
        """Return adjusted position series per instrument."""
        ...


class RiskBudgetModel:
    """Risk budget: allocate by risk_weight ratio."""

    def compute_weights(
        self,
        target_positions: dict[str, pl.Series],
        prices: dict[str, pl.Series],
        config: PortfolioConfig,
    ) -> dict[str, pl.Series]:
        total_weight = sum(inst.risk_weight for inst in config.instruments)
        result = {}
        for inst in config.instruments:
            if inst.symbol not in target_positions:
                continue
            ratio = inst.risk_weight / total_weight * config.total_risk_budget
            result[inst.symbol] = target_positions[inst.symbol] * ratio
        return result


@dataclass
class PortfolioResult:
    """Result of portfolio run."""

    instrument_contexts: dict[str, Context]
    portfolio_pnl: pl.Series
    portfolio_equity: pl.Series
    metrics: PerformanceMetrics
    sink: OutcomeSink


class PortfolioRiskRunner:
    """Run portfolio risk budget backtest."""

    def __init__(
        self,
        config: PortfolioConfig,
        registry: DataRegistry,
        risk_model: RiskModel | None = None,
    ):
        self._config = config
        self._registry = registry
        self._risk_model = risk_model or RiskBudgetModel()

    def run(self) -> PortfolioResult:
        """Execute portfolio backtest."""
        target_positions: dict[str, pl.Series] = {}
        prices: dict[str, pl.Series] = {}
        ctxs_sizing: dict[str, Context] = {}
        sink = OutcomeSink()

        for inst in self._config.instruments:
            bars = self._registry.load(
                asset_class=inst.asset_class,
                symbol=inst.symbol,
                start=self._config.start,
                end=self._config.end,
            )
            if bars.is_empty():
                continue
            wire = Wire(inst.profile)
            wire.contract_spec = inst.contract_spec
            ctx = wire.run(bars, until_stage="sizing")
            ctxs_sizing[inst.symbol] = ctx
            target_positions[inst.symbol] = ctx.get_by_stage_name("sizing", "target_position")
            prices[inst.symbol] = ctx.get(FeatureKey("raw", "close"))

        adjusted = self._risk_model.compute_weights(
            target_positions, prices, self._config
        )

        instrument_contexts: dict[str, Context] = {}
        pnl_series: list[tuple[str, pl.Series]] = []

        for inst in self._config.instruments:
            if inst.symbol not in ctxs_sizing or inst.symbol not in adjusted:
                continue
            ctx_sizing = ctxs_sizing[inst.symbol]
            pos = adjusted[inst.symbol]
            child = ctx_sizing.fork(label=f"{inst.symbol}_exec")
            child._contract_spec = inst.contract_spec
            child.put(
                FeatureKey("risk", "final_position"),
                pos,
                deps=[("sizing", "target_position")],
                warmup=0,
                description="Risk-adjusted position",
            )
            wire_exec = Wire(
                ContainerProfile(
                    name="portfolio_exec",
                    stages={"execution": PORTFOLIO_EXECUTION_PROFILE},
                )
            )
            wire_exec.contract_spec = inst.contract_spec
            ctx_final = wire_exec.continue_from(child, from_stage="execution")
            instrument_contexts[inst.symbol] = ctx_final
            pnl_series.append((inst.symbol, ctx_final.get_by_stage_name("execution", "pnl_notional")))
            sink.collect(
                ctx_final,
                label=inst.symbol,
                metadata={"symbol": inst.symbol},
            )

        if not pnl_series:
            return PortfolioResult(
                instrument_contexts={},
                portfolio_pnl=pl.Series("pnl", []),
                portfolio_equity=pl.Series("equity", []),
                metrics=PerformanceMetrics(0.0, 0.0, 0.0, 0.0, 0),
                sink=sink,
            )

        min_len = min(len(s) for _, s in pnl_series)
        portfolio_pnl = pl.Series("pnl", [0.0] * min_len)
        for _, s in pnl_series:
            portfolio_pnl = portfolio_pnl + s.head(min_len)
        portfolio_equity = 1.0 + portfolio_pnl.cum_sum()

        metrics = _metrics_from_series(portfolio_pnl, portfolio_equity)

        return PortfolioResult(
            instrument_contexts=instrument_contexts,
            portfolio_pnl=portfolio_pnl,
            portfolio_equity=portfolio_equity,
            metrics=metrics,
            sink=sink,
        )

    def to_markdown(self, title: str):
        """Run and return MarkdownReport."""
        result = self.run()
        from apx.reporting.markdown import MarkdownReport
        report = MarkdownReport(title)
        report.add_metrics("Portfolio Metrics", result.metrics)
        report.add_outcome_sink("Instrument Results", result.sink)
        return report


def _metrics_from_series(pnl: pl.Series, equity: pl.Series) -> PerformanceMetrics:
    """Compute performance metrics from pnl and equity series."""
    n_bars = len(pnl)
    first_eq = float(equity[0]) if n_bars > 0 else 1.0
    last_eq = float(equity[-1]) if n_bars > 0 else 1.0
    total_return = (last_eq / first_eq - 1.0) if first_eq != 0 else 0.0
    pnl_clean = pnl.drop_nulls()
    sharpe = 0.0
    if len(pnl_clean) > 1:
        std = pnl_clean.std()
        if std is not None and float(std) != 0:
            sharpe = float(pnl_clean.mean() / std * (252**0.5))
    peak = equity.cum_max()
    dd = (peak - equity) / peak.replace(0.0, float("nan"))
    max_dd = float(dd.max()) if len(dd) > 0 and dd.max() is not None else 0.0
    wins = int((pnl > 0).sum())
    total = int((pnl != 0).sum())
    win_rate = float(wins / total) if total > 0 else 0.0
    calmar = (total_return * (252 / n_bars) / abs(max_dd)) if max_dd != 0 and n_bars > 0 else 0.0
    downside = pnl.filter(pnl < 0)
    sortino = 0.0
    if len(downside) > 1:
        ds_std = downside.std()
        if ds_std is not None and float(ds_std) != 0:
            sortino = float(pnl_clean.mean() / ds_std * (252**0.5))
    pos_sum = float(pnl.filter(pnl > 0).sum())
    neg_sum = float(pnl.filter(pnl < 0).sum())
    profit_factor = pos_sum / abs(neg_sum) if neg_sum != 0 else 0.0
    return PerformanceMetrics(
        total_return=total_return,
        sharpe_ratio=sharpe,
        max_drawdown=max_dd,
        win_rate=win_rate,
        n_bars=n_bars,
        calmar_ratio=calmar,
        sortino_ratio=sortino,
        profit_factor=profit_factor,
        n_trades=0,
        avg_holding_period=0.0,
    )
