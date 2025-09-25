import pandas as pd
import numpy as np
from typing import List, Dict
from .base_strategy import BaseStrategy, TradingSignal, SignalType

class ICCStrategy(BaseStrategy):
    """
    Indication-Correction-Continuation (ICC) Scalping Strategy
    
    This strategy identifies:
    1. Indication: Initial price movement in one direction
    2. Correction: Small pullback against the trend
    3. Continuation: Entry when price continues in original direction
    
    Optimized for gold (XAUUSD) scalping on 1-5 minute timeframes.
    """
    
    def __init__(self, 
                 timeframe: str = "1m",
                 ema_fast: int = 9,
                 ema_slow: int = 21,
                 atr_period: int = 14,
                 atr_multiplier: float = 1.5,
                 rsi_period: int = 14,
                 rsi_overbought: float = 70,
                 rsi_oversold: float = 30,
                 min_correction_pips: int = 5,
                 max_correction_pips: int = 20,
                 **kwargs):
        
        super().__init__("ICC_Strategy", timeframe, **kwargs)
        self.ema_fast = ema_fast
        self.ema_slow = ema_slow
        self.atr_period = atr_period
        self.atr_multiplier = atr_multiplier
        self.rsi_period = rsi_period
        self.rsi_overbought = rsi_overbought
        self.rsi_oversold = rsi_oversold
        self.min_correction_pips = min_correction_pips
        self.max_correction_pips = max_correction_pips
        
        # Strategy state
        self.indication_phase = False
        self.correction_phase = False
        self.continuation_phase = False
        self.trend_direction = 0  # 1 for up, -1 for down
        self.indication_high = None
        self.indication_low = None
        
    def initialize(self, data: pd.DataFrame) -> None:
        """Initialize strategy indicators."""
        self.data = data.copy()
        
        # Calculate EMAs
        self.data['ema_fast'] = self.calculate_ema(self.data['close'], self.ema_fast)
        self.data['ema_slow'] = self.calculate_ema(self.data['close'], self.ema_slow)
        
        # Calculate ATR for dynamic stop loss
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        
        # Calculate RSI for momentum confirmation
        self.data['rsi'] = self.calculate_rsi(self.data['close'], self.rsi_period)
        
        # Calculate MACD for trend confirmation
        macd, signal, histogram = self.calculate_macd(self.data['close'])
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        self.is_initialized = True
        
    def generate_signals(self, data: pd.DataFrame) -> List[TradingSignal]:
        """Generate ICC trading signals."""
        if not self.is_initialized:
            self.initialize(data)
            
        signals = []
        
        # Update data with latest bars
        self.data = data.copy()
        self.data['ema_fast'] = self.calculate_ema(self.data['close'], self.ema_fast)
        self.data['ema_slow'] = self.calculate_ema(self.data['close'], self.ema_slow)
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        self.data['rsi'] = self.calculate_rsi(self.data['close'], self.rsi_period)
        
        macd, signal, histogram = self.calculate_macd(self.data['close'])
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        # Process each bar for ICC pattern
        for i in range(max(self.ema_slow, self.atr_period, self.rsi_period), len(self.data)):
            current_bar = self.data.iloc[i]
            prev_bar = self.data.iloc[i-1]
            
            # Phase 1: Indication Detection
            if not self.indication_phase:
                indication_signal = self._detect_indication(i)
                if indication_signal:
                    self.indication_phase = True
                    self.trend_direction = indication_signal
                    self.indication_high = current_bar['high'] if indication_signal == 1 else None
                    self.indication_low = current_bar['low'] if indication_signal == -1 else None
                    
            # Phase 2: Correction Detection
            elif self.indication_phase and not self.correction_phase:
                if self._detect_correction(i):
                    self.correction_phase = True
                    
            # Phase 3: Continuation Entry
            elif self.correction_phase and not self.continuation_phase:
                continuation_signal = self._detect_continuation(i)
                if continuation_signal:
                    # Generate entry signal
                    signal = self._create_entry_signal(i, continuation_signal)
                    if signal:
                        signals.append(signal)
                        self.continuation_phase = True
                        self.update_position(continuation_signal, current_bar['close'], current_bar.name)
                        
            # Reset phases if pattern fails
            if self._should_reset_pattern(i):
                self._reset_phases()
                
        return signals
    
    def _detect_indication(self, index: int) -> int:
        """Detect initial indication phase."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        # EMA crossover for trend direction
        ema_bullish = current['ema_fast'] > current['ema_slow'] and prev['ema_fast'] <= prev['ema_slow']
        ema_bearish = current['ema_fast'] < current['ema_slow'] and prev['ema_fast'] >= prev['ema_slow']
        
        # MACD confirmation
        macd_bullish = current['macd'] > current['macd_signal'] and current['macd_histogram'] > 0
        macd_bearish = current['macd'] < current['macd_signal'] and current['macd_histogram'] < 0
        
        # Strong price movement
        price_movement = abs(current['close'] - current['open']) / current['open'] * 10000  # in pips
        strong_movement = price_movement > 10  # At least 10 pips movement
        
        if ema_bullish and macd_bullish and strong_movement and current['close'] > current['open']:
            return 1  # Bullish indication
        elif ema_bearish and macd_bearish and strong_movement and current['close'] < current['open']:
            return -1  # Bearish indication
            
        return 0
    
    def _detect_correction(self, index: int) -> bool:
        """Detect correction phase."""
        current = self.data.iloc[index]
        
        if self.trend_direction == 1:  # Bullish trend
            # Look for pullback from indication high
            if self.indication_high:
                correction_pips = (self.indication_high - current['low']) * 10000
                return self.min_correction_pips <= correction_pips <= self.max_correction_pips
                
        elif self.trend_direction == -1:  # Bearish trend
            # Look for pullback from indication low
            if self.indication_low:
                correction_pips = (current['high'] - self.indication_low) * 10000
                return self.min_correction_pips <= correction_pips <= self.max_correction_pips
                
        return False
    
    def _detect_continuation(self, index: int) -> int:
        """Detect continuation phase for entry."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        if self.trend_direction == 1:  # Bullish continuation
            # Price breaks above correction high
            price_breakout = current['close'] > prev['high']
            # RSI not overbought
            rsi_ok = current['rsi'] < self.rsi_overbought
            # EMA still bullish
            ema_bullish = current['ema_fast'] > current['ema_slow']
            
            if price_breakout and rsi_ok and ema_bullish:
                return 1
                
        elif self.trend_direction == -1:  # Bearish continuation
            # Price breaks below correction low
            price_breakout = current['close'] < prev['low']
            # RSI not oversold
            rsi_ok = current['rsi'] > self.rsi_oversold
            # EMA still bearish
            ema_bearish = current['ema_fast'] < current['ema_slow']
            
            if price_breakout and rsi_ok and ema_bearish:
                return -1
                
        return 0
    
    def _create_entry_signal(self, index: int, direction: int) -> TradingSignal:
        """Create entry signal with stop loss and take profit."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        if direction == 1:  # Long entry
            entry_price = current['close']
            stop_loss = entry_price - (atr_value * self.atr_multiplier)
            take_profit = entry_price + (atr_value * self.atr_multiplier * 2)  # 1:2 risk/reward
            
            return TradingSignal(
                signal_type=SignalType.BUY,
                price=entry_price,
                timestamp=current.name,
                stop_loss=stop_loss,
                take_profit=take_profit,
                confidence=0.8,
                metadata={
                    "strategy": "ICC",
                    "phase": "continuation",
                    "atr": atr_value,
                    "risk_reward": 2.0
                }
            )
            
        elif direction == -1:  # Short entry
            entry_price = current['close']
            stop_loss = entry_price + (atr_value * self.atr_multiplier)
            take_profit = entry_price - (atr_value * self.atr_multiplier * 2)  # 1:2 risk/reward
            
            return TradingSignal(
                signal_type=SignalType.SELL,
                price=entry_price,
                timestamp=current.name,
                stop_loss=stop_loss,
                take_profit=take_profit,
                confidence=0.8,
                metadata={
                    "strategy": "ICC",
                    "phase": "continuation",
                    "atr": atr_value,
                    "risk_reward": 2.0
                }
            )
            
        return None
    
    def _should_reset_pattern(self, index: int) -> bool:
        """Check if pattern should be reset."""
        current = self.data.iloc[index]
        
        # Reset if RSI reaches extreme levels
        if current['rsi'] > 80 or current['rsi'] < 20:
            return True
            
        # Reset if EMA trend changes
        if self.trend_direction == 1 and current['ema_fast'] < current['ema_slow']:
            return True
        elif self.trend_direction == -1 and current['ema_fast'] > current['ema_slow']:
            return True
            
        # Reset after too many bars without continuation
        if self.indication_phase and index > 20:  # Max 20 bars for pattern completion
            return True
            
        return False
    
    def _reset_phases(self):
        """Reset all ICC phases."""
        self.indication_phase = False
        self.correction_phase = False
        self.continuation_phase = False
        self.trend_direction = 0
        self.indication_high = None
        self.indication_low = None
    
    def calculate_position_size(self, account_balance: float, risk_per_trade: float) -> float:
        """Calculate position size based on ATR and risk management."""
        if not hasattr(self, 'data') or self.data.empty:
            return 0.01  # Default minimum lot size
            
        current_atr = self.data['atr'].iloc[-1]
        risk_amount = account_balance * risk_per_trade
        
        # Calculate position size based on ATR stop loss
        stop_loss_pips = current_atr * self.atr_multiplier * 10000  # Convert to pips
        pip_value = 1  # For XAUUSD, 1 pip = $1 per 0.01 lot
        
        position_size = risk_amount / (stop_loss_pips * pip_value)
        
        # Round to valid lot sizes (0.01, 0.02, etc.)
        position_size = round(position_size, 2)
        
        # Ensure minimum and maximum lot sizes
        return max(0.01, min(position_size, 10.0))
