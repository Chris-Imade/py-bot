import pandas as pd
import numpy as np
from typing import List, Dict
from .base_strategy import BaseStrategy, TradingSignal, SignalType

class GoldScalperStrategy(BaseStrategy):
    """
    Advanced Gold Scalping Strategy
    
    Based on research from successful prop trading strategies:
    - Uses ATR and EMA for dynamic entries and exits
    - Incorporates Bollinger Bands for volatility-based entries
    - RSI and MACD for momentum confirmation
    - Designed for 1-minute timeframe scalping
    - Optimized for FTMO and prop firm challenge rules
    """
    
    def __init__(self, 
                 timeframe: str = "1m",
                 ema_fast: int = 14,
                 ema_slow: int = 28,
                 atr_period: int = 14,
                 atr_multiplier: float = 1.5,
                 bb_period: int = 20,
                 bb_std: float = 2.0,
                 rsi_period: int = 14,
                 rsi_overbought: float = 75,
                 rsi_oversold: float = 25,
                 macd_fast: int = 12,
                 macd_slow: int = 26,
                 macd_signal: int = 9,
                 risk_reward_ratio: float = 2.0,
                 max_spread_pips: int = 3,
                 **kwargs):
        
        super().__init__("Gold_Scalper", timeframe, **kwargs)
        self.ema_fast = ema_fast
        self.ema_slow = ema_slow
        self.atr_period = atr_period
        self.atr_multiplier = atr_multiplier
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.rsi_period = rsi_period
        self.rsi_overbought = rsi_overbought
        self.rsi_oversold = rsi_oversold
        self.macd_fast = macd_fast
        self.macd_slow = macd_slow
        self.macd_signal = macd_signal
        self.risk_reward_ratio = risk_reward_ratio
        self.max_spread_pips = max_spread_pips
        
        # Scalping specific parameters
        self.min_profit_pips = 5
        self.max_holding_bars = 10  # Maximum bars to hold a position
        self.entry_bar = None
        
    def initialize(self, data: pd.DataFrame) -> None:
        """Initialize strategy indicators."""
        self.data = data.copy()
        
        # Calculate EMAs
        self.data['ema_fast'] = self.calculate_ema(self.data['close'], self.ema_fast)
        self.data['ema_slow'] = self.calculate_ema(self.data['close'], self.ema_slow)
        
        # Calculate ATR for dynamic stop loss
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        
        # Calculate Bollinger Bands
        bb_upper, bb_middle, bb_lower = self.calculate_bollinger_bands(
            self.data['close'], self.bb_period, self.bb_std
        )
        self.data['bb_upper'] = bb_upper
        self.data['bb_middle'] = bb_middle
        self.data['bb_lower'] = bb_lower
        self.data['bb_width'] = (bb_upper - bb_lower) / bb_middle
        
        # Calculate RSI
        self.data['rsi'] = self.calculate_rsi(self.data['close'], self.rsi_period)
        
        # Calculate MACD
        macd, signal, histogram = self.calculate_macd(
            self.data['close'], self.macd_fast, self.macd_slow, self.macd_signal
        )
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        # Calculate price momentum
        self.data['momentum'] = self.data['close'].pct_change(5) * 100
        
        # Calculate volatility filter
        self.data['volatility'] = self.data['atr'] / self.data['close'] * 10000  # in pips
        
        self.is_initialized = True
        
    def generate_signals(self, data: pd.DataFrame) -> List[TradingSignal]:
        """Generate scalping signals."""
        if not self.is_initialized:
            self.initialize(data)
            
        signals = []
        
        # Update data with latest bars
        self.data = data.copy()
        self.data['ema_fast'] = self.calculate_ema(self.data['close'], self.ema_fast)
        self.data['ema_slow'] = self.calculate_ema(self.data['close'], self.ema_slow)
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        
        bb_upper, bb_middle, bb_lower = self.calculate_bollinger_bands(
            self.data['close'], self.bb_period, self.bb_std
        )
        self.data['bb_upper'] = bb_upper
        self.data['bb_middle'] = bb_middle
        self.data['bb_lower'] = bb_lower
        self.data['bb_width'] = (bb_upper - bb_lower) / bb_middle
        
        self.data['rsi'] = self.calculate_rsi(self.data['close'], self.rsi_period)
        
        macd, signal, histogram = self.calculate_macd(
            self.data['close'], self.macd_fast, self.macd_slow, self.macd_signal
        )
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        self.data['momentum'] = self.data['close'].pct_change(5) * 100
        self.data['volatility'] = self.data['atr'] / self.data['close'] * 10000
        
        # Process signals
        for i in range(max(self.ema_slow, self.bb_period, self.rsi_period) + 1, len(self.data)):
            current = self.data.iloc[i]
            
            # Check for exit signals first (if in position)
            if self.current_position != 0:
                exit_signal = self._check_exit_conditions(i)
                if exit_signal:
                    signal = self._create_exit_signal(i)
                    if signal:
                        signals.append(signal)
                        self.update_position(0)
                        self.entry_bar = None
                        continue
                        
                # Force exit after max holding period
                if self.entry_bar and i - self.entry_bar >= self.max_holding_bars:
                    signal = self._create_exit_signal(i, "max_holding_time")
                    if signal:
                        signals.append(signal)
                        self.update_position(0)
                        self.entry_bar = None
                        continue
            
            # Look for new entry signals (only if not in position)
            if self.current_position == 0:
                # Check market conditions first
                if not self._check_market_conditions(i):
                    continue
                    
                # Check for long entry
                if self._detect_long_entry(i):
                    signal = self._create_long_signal(i)
                    if signal:
                        signals.append(signal)
                        self.update_position(1, current['close'], current.name)
                        self.entry_bar = i
                        
                # Check for short entry
                elif self._detect_short_entry(i):
                    signal = self._create_short_signal(i)
                    if signal:
                        signals.append(signal)
                        self.update_position(-1, current['close'], current.name)
                        self.entry_bar = i
                        
        return signals
    
    def _check_market_conditions(self, index: int) -> bool:
        """Check if market conditions are suitable for scalping."""
        current = self.data.iloc[index]
        
        # Volatility filter - need sufficient volatility but not too much
        volatility_ok = 10 <= current['volatility'] <= 50  # 10-50 pips ATR
        
        # Bollinger Bands width filter - avoid low volatility periods
        bb_width_ok = current['bb_width'] > 0.001  # Minimum BB width
        
        # Spread filter (simulated - in real trading, check actual spread)
        spread_ok = True  # Assume spread is acceptable for now
        
        return volatility_ok and bb_width_ok and spread_ok
    
    def _detect_long_entry(self, index: int) -> bool:
        """Detect long entry conditions."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        prev2 = self.data.iloc[index-2]
        
        # EMA crossover signal
        ema_bullish = (current['ema_fast'] > current['ema_slow'] and 
                      prev['ema_fast'] <= prev['ema_slow'])
        
        # Alternative: EMA trend continuation
        ema_trend_bullish = (current['ema_fast'] > current['ema_slow'] and
                           current['close'] > current['ema_fast'] and
                           current['ema_fast'] > prev['ema_fast'])
        
        # Bollinger Bands bounce from lower band
        bb_bounce = (prev['close'] <= prev['bb_lower'] and 
                    current['close'] > current['bb_lower'])
        
        # RSI conditions
        rsi_bullish = (current['rsi'] > 30 and current['rsi'] < 70 and
                      current['rsi'] > prev['rsi'])
        
        # MACD bullish momentum
        macd_bullish = (current['macd'] > current['macd_signal'] and
                       current['macd_histogram'] > prev['macd_histogram'])
        
        # Price momentum
        momentum_bullish = current['momentum'] > 0
        
        # Combine conditions
        primary_signal = ema_bullish or ema_trend_bullish or bb_bounce
        confirmation = rsi_bullish and macd_bullish and momentum_bullish
        
        return primary_signal and confirmation
    
    def _detect_short_entry(self, index: int) -> bool:
        """Detect short entry conditions."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        prev2 = self.data.iloc[index-2]
        
        # EMA crossover signal
        ema_bearish = (current['ema_fast'] < current['ema_slow'] and 
                      prev['ema_fast'] >= prev['ema_slow'])
        
        # Alternative: EMA trend continuation
        ema_trend_bearish = (current['ema_fast'] < current['ema_slow'] and
                           current['close'] < current['ema_fast'] and
                           current['ema_fast'] < prev['ema_fast'])
        
        # Bollinger Bands bounce from upper band
        bb_bounce = (prev['close'] >= prev['bb_upper'] and 
                    current['close'] < current['bb_upper'])
        
        # RSI conditions
        rsi_bearish = (current['rsi'] < 70 and current['rsi'] > 30 and
                      current['rsi'] < prev['rsi'])
        
        # MACD bearish momentum
        macd_bearish = (current['macd'] < current['macd_signal'] and
                       current['macd_histogram'] < prev['macd_histogram'])
        
        # Price momentum
        momentum_bearish = current['momentum'] < 0
        
        # Combine conditions
        primary_signal = ema_bearish or ema_trend_bearish or bb_bounce
        confirmation = rsi_bearish and macd_bearish and momentum_bearish
        
        return primary_signal and confirmation
    
    def _check_exit_conditions(self, index: int) -> bool:
        """Check exit conditions for current position."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        if self.current_position == 1:  # Long position
            # EMA reversal
            ema_exit = current['ema_fast'] < current['ema_slow']
            # RSI overbought
            rsi_exit = current['rsi'] > self.rsi_overbought
            # MACD bearish crossover
            macd_exit = (current['macd'] < current['macd_signal'] and
                        prev['macd'] >= prev['macd_signal'])
            # Price below EMA fast
            price_exit = current['close'] < current['ema_fast']
            
            return ema_exit or rsi_exit or macd_exit or price_exit
            
        elif self.current_position == -1:  # Short position
            # EMA reversal
            ema_exit = current['ema_fast'] > current['ema_slow']
            # RSI oversold
            rsi_exit = current['rsi'] < self.rsi_oversold
            # MACD bullish crossover
            macd_exit = (current['macd'] > current['macd_signal'] and
                        prev['macd'] <= prev['macd_signal'])
            # Price above EMA fast
            price_exit = current['close'] > current['ema_fast']
            
            return ema_exit or rsi_exit or macd_exit or price_exit
            
        return False
    
    def _create_long_signal(self, index: int) -> TradingSignal:
        """Create long entry signal."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        entry_price = current['close']
        stop_loss = entry_price - (atr_value * self.atr_multiplier)
        take_profit = entry_price + (atr_value * self.atr_multiplier * self.risk_reward_ratio)
        
        return TradingSignal(
            signal_type=SignalType.BUY,
            price=entry_price,
            timestamp=current.name,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=0.85,
            metadata={
                "strategy": "Gold_Scalper",
                "atr": atr_value,
                "rsi": current['rsi'],
                "bb_position": (current['close'] - current['bb_lower']) / (current['bb_upper'] - current['bb_lower']),
                "risk_reward": self.risk_reward_ratio
            }
        )
    
    def _create_short_signal(self, index: int) -> TradingSignal:
        """Create short entry signal."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        entry_price = current['close']
        stop_loss = entry_price + (atr_value * self.atr_multiplier)
        take_profit = entry_price - (atr_value * self.atr_multiplier * self.risk_reward_ratio)
        
        return TradingSignal(
            signal_type=SignalType.SELL,
            price=entry_price,
            timestamp=current.name,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=0.85,
            metadata={
                "strategy": "Gold_Scalper",
                "atr": atr_value,
                "rsi": current['rsi'],
                "bb_position": (current['close'] - current['bb_lower']) / (current['bb_upper'] - current['bb_lower']),
                "risk_reward": self.risk_reward_ratio
            }
        )
    
    def _create_exit_signal(self, index: int, reason: str = "technical") -> TradingSignal:
        """Create exit signal."""
        current = self.data.iloc[index]
        
        if self.current_position == 1:
            signal_type = SignalType.CLOSE_LONG
        else:
            signal_type = SignalType.CLOSE_SHORT
            
        return TradingSignal(
            signal_type=signal_type,
            price=current['close'],
            timestamp=current.name,
            confidence=0.9,
            metadata={
                "strategy": "Gold_Scalper",
                "exit_reason": reason
            }
        )
    
    def calculate_position_size(self, account_balance: float, risk_per_trade: float) -> float:
        """Calculate position size for scalping."""
        if not hasattr(self, 'data') or self.data.empty:
            return 0.01
            
        current_atr = self.data['atr'].iloc[-1]
        risk_amount = account_balance * risk_per_trade
        
        # For scalping, use tighter risk management
        stop_loss_pips = current_atr * self.atr_multiplier * 10000
        pip_value = 1  # XAUUSD
        
        position_size = risk_amount / (stop_loss_pips * pip_value)
        position_size = round(position_size, 2)
        
        # Conservative position sizing for scalping
        return max(0.01, min(position_size, 2.0))
