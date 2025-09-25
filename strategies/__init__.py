from .base_strategy import BaseStrategy, TradingSignal, SignalType
from .icc_strategy import ICCStrategy
from .ema_breakout import EMABreakoutStrategy
from .gold_scalper import GoldScalperStrategy
from .trend_following import TrendFollowingStrategy

# Strategy registry for easy access
STRATEGY_REGISTRY = {
    "ICC_Strategy": ICCStrategy,
    "EMA_Breakout": EMABreakoutStrategy,
    "Gold_Scalper": GoldScalperStrategy,
    "Trend_Following": TrendFollowingStrategy
}

def get_strategy(strategy_name: str, **kwargs):
    """Get strategy instance by name."""
    if strategy_name not in STRATEGY_REGISTRY:
        raise ValueError(f"Strategy '{strategy_name}' not found. Available strategies: {list(STRATEGY_REGISTRY.keys())}")
    
    return STRATEGY_REGISTRY[strategy_name](**kwargs)

def list_strategies():
    """List all available strategies."""
    return list(STRATEGY_REGISTRY.keys())

__all__ = [
    'BaseStrategy',
    'TradingSignal', 
    'SignalType',
    'ICCStrategy',
    'EMABreakoutStrategy',
    'GoldScalperStrategy',
    'TrendFollowingStrategy',
    'STRATEGY_REGISTRY',
    'get_strategy',
    'list_strategies'
]
