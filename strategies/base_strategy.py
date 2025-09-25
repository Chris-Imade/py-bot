from abc import ABC, abstractmethod
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

class SignalType(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    CLOSE_LONG = "CLOSE_LONG"
    CLOSE_SHORT = "CLOSE_SHORT"

@dataclass
class TradingSignal:
    signal_type: SignalType
    price: float
    timestamp: pd.Timestamp
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    confidence: float = 1.0
    metadata: Dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.
    All strategies must inherit from this class and implement the required methods.
    """
    
    def __init__(self, name: str, timeframe: str = "1m", **kwargs):
        self.name = name
        self.timeframe = timeframe
        self.parameters = kwargs
        self.is_initialized = False
        self.current_position = 0  # 1 for long, -1 for short, 0 for no position
        self.entry_price = None
        self.entry_time = None
        
    @abstractmethod
    def initialize(self, data: pd.DataFrame) -> None:
        """
        Initialize the strategy with historical data.
        Calculate any required indicators or setup initial state.
        """
        pass
    
    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> List[TradingSignal]:
        """
        Generate trading signals based on the provided data.
        
        Args:
            data: DataFrame with OHLCV data
            
        Returns:
            List of TradingSignal objects
        """
        pass
    
    @abstractmethod
    def calculate_position_size(self, account_balance: float, risk_per_trade: float) -> float:
        """
        Calculate position size based on account balance and risk management rules.
        
        Args:
            account_balance: Current account balance
            risk_per_trade: Risk percentage per trade (e.g., 0.02 for 2%)
            
        Returns:
            Position size in lots
        """
        pass
    
    def get_strategy_info(self) -> Dict:
        """Return strategy information and parameters."""
        return {
            "name": self.name,
            "timeframe": self.timeframe,
            "parameters": self.parameters,
            "current_position": self.current_position
        }
    
    def update_position(self, position: int, entry_price: float = None, entry_time: pd.Timestamp = None):
        """Update current position state."""
        self.current_position = position
        if entry_price:
            self.entry_price = entry_price
        if entry_time:
            self.entry_time = entry_time
    
    def calculate_atr(self, data: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range."""
        high = data['high']
        low = data['low']
        close = data['close']
        
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return true_range.rolling(window=period).mean()
    
    def calculate_ema(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average."""
        return data.ewm(span=period).mean()
    
    def calculate_sma(self, data: pd.Series, period: int) -> pd.Series:
        """Calculate Simple Moving Average."""
        return data.rolling(window=period).mean()
    
    def calculate_rsi(self, data: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index."""
        delta = data.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))
    
    def calculate_macd(self, data: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate MACD indicator."""
        ema_fast = self.calculate_ema(data, fast)
        ema_slow = self.calculate_ema(data, slow)
        macd_line = ema_fast - ema_slow
        signal_line = self.calculate_ema(macd_line, signal)
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram
    
    def calculate_bollinger_bands(self, data: pd.Series, period: int = 20, std_dev: float = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate Bollinger Bands."""
        sma = self.calculate_sma(data, period)
        std = data.rolling(window=period).std()
        upper_band = sma + (std * std_dev)
        lower_band = sma - (std * std_dev)
        return upper_band, sma, lower_band
