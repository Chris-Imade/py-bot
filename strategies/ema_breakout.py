import pandas as pd
import numpy as np
from typing import List, Dict
from .base_strategy import BaseStrategy, TradingSignal, SignalType

class EMABreakoutStrategy(BaseStrategy):
    """
    EMA Breakout Strategy for Gold Trading
    
    This strategy uses multiple EMAs to identify trend breakouts:
    - Fast EMA (9) crosses above/below Medium EMA (21) for initial signal
    - Medium EMA (21) crosses above/below Slow EMA (50) for trend confirmation
    - RSI and MACD for additional confirmation
    - ATR-based dynamic stop loss and take profit
    
    Optimized for gold (XAUUSD) trading on multiple timeframes.
    """
    
    def __init__(self, 
                 timeframe: str = "5m",
                 ema_fast: int = 9,
                 ema_medium: int = 21,
                 ema_slow: int = 50,
                 atr_period: int = 14,
                 atr_sl_multiplier: float = 2.0,
                 atr_tp_multiplier: float = 3.0,
                 rsi_period: int = 14,
                 rsi_overbought: float = 70,
                 rsi_oversold: float = 30,
                 volume_threshold: float = 1.2,
                 **kwargs):
        
        super().__init__("EMA_Breakout", timeframe, **kwargs)
        self.ema_fast = ema_fast
        self.ema_medium = ema_medium
        self.ema_slow = ema_slow
        self.atr_period = atr_period
        self.atr_sl_multiplier = atr_sl_multiplier
        self.atr_tp_multiplier = atr_tp_multiplier
        self.rsi_period = rsi_period
        self.rsi_overbought = rsi_overbought
        self.rsi_oversold = rsi_oversold
        self.volume_threshold = volume_threshold
        
    def initialize(self, data: pd.DataFrame) -> None:
        """Initialize strategy indicators."""
        self.data = data.copy()
        
        # Calculate EMAs
        self.data['ema_fast'] = self.calculate_ema(self.data['close'], self.ema_fast)
        self.data['ema_medium'] = self.calculate_ema(self.data['close'], self.ema_medium)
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
        
        # Calculate volume moving average (if volume data available)
        if 'volume' in self.data.columns:
            self.data['volume_ma'] = self.calculate_sma(self.data['volume'], 20)
        
        # Calculate trend strength
        self.data['trend_strength'] = self._calculate_trend_strength()
        
        self.is_initialized = True
        
    def generate_signals(self, data: pd.DataFrame) -> List[TradingSignal]:
        """Generate EMA breakout trading signals."""
        if not self.is_initialized:
            self.initialize(data)
            
        signals = []
        
        # Update data with latest bars
        self.data = data.copy()
        self.data['ema_fast'] = self.calculate_ema(self.data['close'], self.ema_fast)
        self.data['ema_medium'] = self.calculate_ema(self.data['close'], self.ema_medium)
        self.data['ema_slow'] = self.calculate_ema(self.data['close'], self.ema_slow)
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        self.data['rsi'] = self.calculate_rsi(self.data['close'], self.rsi_period)
        
        macd, signal, histogram = self.calculate_macd(self.data['close'])
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        if 'volume' in self.data.columns:
            self.data['volume_ma'] = self.calculate_sma(self.data['volume'], 20)
            
        self.data['trend_strength'] = self._calculate_trend_strength()
        
        # Look for breakout signals
        for i in range(max(self.ema_slow, self.atr_period, self.rsi_period) + 1, len(self.data)):
            current = self.data.iloc[i]
            prev = self.data.iloc[i-1]
            
            # Check for bullish breakout
            bullish_signal = self._detect_bullish_breakout(i)
            if bullish_signal:
                signal = self._create_long_signal(i)
                if signal:
                    signals.append(signal)
                    self.update_position(1, current['close'], current.name)
                    
            # Check for bearish breakout
            bearish_signal = self._detect_bearish_breakout(i)
            if bearish_signal:
                signal = self._create_short_signal(i)
                if signal:
                    signals.append(signal)
                    self.update_position(-1, current['close'], current.name)
                    
            # Check for exit signals if in position
            if self.current_position != 0:
                exit_signal = self._detect_exit_signal(i)
                if exit_signal:
                    signal = self._create_exit_signal(i)
                    if signal:
                        signals.append(signal)
                        self.update_position(0)
                        
        return signals
    
    def _detect_bullish_breakout(self, index: int) -> bool:
        """Detect bullish EMA breakout pattern."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        prev2 = self.data.iloc[index-2]
        
        # Primary condition: Fast EMA crosses above Medium EMA
        fast_cross_medium = (current['ema_fast'] > current['ema_medium'] and 
                           prev['ema_fast'] <= prev['ema_medium'])
        
        # Confirmation: Medium EMA above Slow EMA (or trending up)
        medium_above_slow = current['ema_medium'] > current['ema_slow']
        medium_trending_up = current['ema_medium'] > prev['ema_medium']
        
        # Price confirmation: Close above all EMAs
        price_above_emas = (current['close'] > current['ema_fast'] and 
                          current['close'] > current['ema_medium'])
        
        # RSI confirmation: Not overbought and showing momentum
        rsi_ok = (current['rsi'] < self.rsi_overbought and 
                 current['rsi'] > 50 and 
                 current['rsi'] > prev['rsi'])
        
        # MACD confirmation: Bullish momentum
        macd_bullish = (current['macd'] > current['macd_signal'] and 
                       current['macd_histogram'] > prev['macd_histogram'])
        
        # Volume confirmation (if available)
        volume_ok = True
        if 'volume' in self.data.columns and 'volume_ma' in self.data.columns:
            volume_ok = current['volume'] > current['volume_ma'] * self.volume_threshold
        
        # Trend strength confirmation
        trend_strength_ok = current['trend_strength'] > 0.3
        
        return (fast_cross_medium and 
                (medium_above_slow or medium_trending_up) and 
                price_above_emas and 
                rsi_ok and 
                macd_bullish and 
                volume_ok and 
                trend_strength_ok and
                self.current_position == 0)  # Not already in position
    
    def _detect_bearish_breakout(self, index: int) -> bool:
        """Detect bearish EMA breakout pattern."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        prev2 = self.data.iloc[index-2]
        
        # Primary condition: Fast EMA crosses below Medium EMA
        fast_cross_medium = (current['ema_fast'] < current['ema_medium'] and 
                           prev['ema_fast'] >= prev['ema_medium'])
        
        # Confirmation: Medium EMA below Slow EMA (or trending down)
        medium_below_slow = current['ema_medium'] < current['ema_slow']
        medium_trending_down = current['ema_medium'] < prev['ema_medium']
        
        # Price confirmation: Close below all EMAs
        price_below_emas = (current['close'] < current['ema_fast'] and 
                          current['close'] < current['ema_medium'])
        
        # RSI confirmation: Not oversold and showing momentum
        rsi_ok = (current['rsi'] > self.rsi_oversold and 
                 current['rsi'] < 50 and 
                 current['rsi'] < prev['rsi'])
        
        # MACD confirmation: Bearish momentum
        macd_bearish = (current['macd'] < current['macd_signal'] and 
                       current['macd_histogram'] < prev['macd_histogram'])
        
        # Volume confirmation (if available)
        volume_ok = True
        if 'volume' in self.data.columns and 'volume_ma' in self.data.columns:
            volume_ok = current['volume'] > current['volume_ma'] * self.volume_threshold
        
        # Trend strength confirmation
        trend_strength_ok = current['trend_strength'] < -0.3
        
        return (fast_cross_medium and 
                (medium_below_slow or medium_trending_down) and 
                price_below_emas and 
                rsi_ok and 
                macd_bearish and 
                volume_ok and 
                trend_strength_ok and
                self.current_position == 0)  # Not already in position
    
    def _detect_exit_signal(self, index: int) -> bool:
        """Detect exit signal for current position."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        if self.current_position == 1:  # Long position
            # Exit if fast EMA crosses below medium EMA
            ema_exit = current['ema_fast'] < current['ema_medium']
            # Exit if RSI becomes overbought
            rsi_exit = current['rsi'] > self.rsi_overbought
            # Exit if MACD turns bearish
            macd_exit = current['macd'] < current['macd_signal']
            
            return ema_exit or rsi_exit or macd_exit
            
        elif self.current_position == -1:  # Short position
            # Exit if fast EMA crosses above medium EMA
            ema_exit = current['ema_fast'] > current['ema_medium']
            # Exit if RSI becomes oversold
            rsi_exit = current['rsi'] < self.rsi_oversold
            # Exit if MACD turns bullish
            macd_exit = current['macd'] > current['macd_signal']
            
            return ema_exit or rsi_exit or macd_exit
            
        return False
    
    def _create_long_signal(self, index: int) -> TradingSignal:
        """Create long entry signal."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        entry_price = current['close']
        stop_loss = entry_price - (atr_value * self.atr_sl_multiplier)
        take_profit = entry_price + (atr_value * self.atr_tp_multiplier)
        
        confidence = self._calculate_signal_confidence(index, 1)
        
        return TradingSignal(
            signal_type=SignalType.BUY,
            price=entry_price,
            timestamp=current.name,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=confidence,
            metadata={
                "strategy": "EMA_Breakout",
                "trend_strength": current['trend_strength'],
                "rsi": current['rsi'],
                "atr": atr_value,
                "risk_reward": self.atr_tp_multiplier / self.atr_sl_multiplier
            }
        )
    
    def _create_short_signal(self, index: int) -> TradingSignal:
        """Create short entry signal."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        entry_price = current['close']
        stop_loss = entry_price + (atr_value * self.atr_sl_multiplier)
        take_profit = entry_price - (atr_value * self.atr_tp_multiplier)
        
        confidence = self._calculate_signal_confidence(index, -1)
        
        return TradingSignal(
            signal_type=SignalType.SELL,
            price=entry_price,
            timestamp=current.name,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=confidence,
            metadata={
                "strategy": "EMA_Breakout",
                "trend_strength": current['trend_strength'],
                "rsi": current['rsi'],
                "atr": atr_value,
                "risk_reward": self.atr_tp_multiplier / self.atr_sl_multiplier
            }
        )
    
    def _create_exit_signal(self, index: int) -> TradingSignal:
        """Create exit signal for current position."""
        current = self.data.iloc[index]
        
        if self.current_position == 1:
            signal_type = SignalType.CLOSE_LONG
        else:
            signal_type = SignalType.CLOSE_SHORT
            
        return TradingSignal(
            signal_type=signal_type,
            price=current['close'],
            timestamp=current.name,
            confidence=0.8,
            metadata={
                "strategy": "EMA_Breakout",
                "exit_reason": "EMA_reversal"
            }
        )
    
    def _calculate_trend_strength(self) -> pd.Series:
        """Calculate trend strength based on EMA alignment."""
        if not hasattr(self, 'data'):
            return pd.Series()
            
        # Calculate the relative positions of EMAs
        fast_vs_medium = (self.data['ema_fast'] - self.data['ema_medium']) / self.data['ema_medium']
        medium_vs_slow = (self.data['ema_medium'] - self.data['ema_slow']) / self.data['ema_slow']
        
        # Combine for overall trend strength
        trend_strength = (fast_vs_medium + medium_vs_slow) / 2
        
        return trend_strength
    
    def _calculate_signal_confidence(self, index: int, direction: int) -> float:
        """Calculate confidence score for the signal."""
        current = self.data.iloc[index]
        confidence = 0.5  # Base confidence
        
        # RSI confirmation
        if direction == 1 and 50 < current['rsi'] < 70:
            confidence += 0.1
        elif direction == -1 and 30 < current['rsi'] < 50:
            confidence += 0.1
            
        # MACD confirmation
        if direction == 1 and current['macd_histogram'] > 0:
            confidence += 0.1
        elif direction == -1 and current['macd_histogram'] < 0:
            confidence += 0.1
            
        # Trend strength confirmation
        if direction == 1 and current['trend_strength'] > 0.5:
            confidence += 0.2
        elif direction == -1 and current['trend_strength'] < -0.5:
            confidence += 0.2
            
        # Volume confirmation
        if 'volume' in self.data.columns and 'volume_ma' in self.data.columns:
            if current['volume'] > current['volume_ma'] * self.volume_threshold:
                confidence += 0.1
                
        return min(confidence, 1.0)
    
    def calculate_position_size(self, account_balance: float, risk_per_trade: float) -> float:
        """Calculate position size based on ATR and risk management."""
        if not hasattr(self, 'data') or self.data.empty:
            return 0.01  # Default minimum lot size
            
        current_atr = self.data['atr'].iloc[-1]
        risk_amount = account_balance * risk_per_trade
        
        # Calculate position size based on ATR stop loss
        stop_loss_pips = current_atr * self.atr_sl_multiplier * 10000  # Convert to pips
        pip_value = 1  # For XAUUSD, 1 pip = $1 per 0.01 lot
        
        position_size = risk_amount / (stop_loss_pips * pip_value)
        
        # Round to valid lot sizes (0.01, 0.02, etc.)
        position_size = round(position_size, 2)
        
        # Ensure minimum and maximum lot sizes
        return max(0.01, min(position_size, 10.0))
