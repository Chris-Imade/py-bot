import pandas as pd
import numpy as np
from typing import List, Dict
from .base_strategy import BaseStrategy, TradingSignal, SignalType

class TrendFollowingStrategy(BaseStrategy):
    """
    Advanced Trend Following Strategy for Gold
    
    This strategy identifies and follows strong trends using:
    - Multiple timeframe analysis
    - ADX for trend strength
    - Supertrend indicator for entries and exits
    - Volume confirmation
    - Dynamic position sizing based on trend strength
    
    Designed for longer-term positions (5m-1h timeframes)
    """
    
    def __init__(self, 
                 timeframe: str = "15m",
                 atr_period: int = 14,
                 supertrend_multiplier: float = 3.0,
                 adx_period: int = 14,
                 adx_threshold: int = 25,
                 ema_trend: int = 50,
                 volume_ma_period: int = 20,
                 volume_threshold: float = 1.5,
                 risk_reward_ratio: float = 3.0,
                 trailing_stop_atr: float = 2.0,
                 **kwargs):
        
        super().__init__("Trend_Following", timeframe, **kwargs)
        self.atr_period = atr_period
        self.supertrend_multiplier = supertrend_multiplier
        self.adx_period = adx_period
        self.adx_threshold = adx_threshold
        self.ema_trend = ema_trend
        self.volume_ma_period = volume_ma_period
        self.volume_threshold = volume_threshold
        self.risk_reward_ratio = risk_reward_ratio
        self.trailing_stop_atr = trailing_stop_atr
        
        # Trend following specific
        self.trend_direction = 0
        self.trailing_stop = None
        
    def initialize(self, data: pd.DataFrame) -> None:
        """Initialize strategy indicators."""
        self.data = data.copy()
        
        # Calculate ATR
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        
        # Calculate Supertrend
        self.data['supertrend'], self.data['supertrend_direction'] = self._calculate_supertrend()
        
        # Calculate ADX for trend strength
        self.data['adx'], self.data['di_plus'], self.data['di_minus'] = self._calculate_adx()
        
        # Calculate trend EMA
        self.data['ema_trend'] = self.calculate_ema(self.data['close'], self.ema_trend)
        
        # Calculate volume indicators
        if 'volume' in self.data.columns:
            self.data['volume_ma'] = self.calculate_sma(self.data['volume'], self.volume_ma_period)
            self.data['volume_ratio'] = self.data['volume'] / self.data['volume_ma']
        
        # Calculate momentum indicators
        self.data['rsi'] = self.calculate_rsi(self.data['close'], 14)
        macd, signal, histogram = self.calculate_macd(self.data['close'])
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        # Calculate price channels
        self.data['highest_20'] = self.data['high'].rolling(20).max()
        self.data['lowest_20'] = self.data['low'].rolling(20).min()
        
        self.is_initialized = True
        
    def generate_signals(self, data: pd.DataFrame) -> List[TradingSignal]:
        """Generate trend following signals."""
        if not self.is_initialized:
            self.initialize(data)
            
        signals = []
        
        # Update data
        self.data = data.copy()
        self.data['atr'] = self.calculate_atr(self.data, self.atr_period)
        self.data['supertrend'], self.data['supertrend_direction'] = self._calculate_supertrend()
        self.data['adx'], self.data['di_plus'], self.data['di_minus'] = self._calculate_adx()
        self.data['ema_trend'] = self.calculate_ema(self.data['close'], self.ema_trend)
        
        if 'volume' in self.data.columns:
            self.data['volume_ma'] = self.calculate_sma(self.data['volume'], self.volume_ma_period)
            self.data['volume_ratio'] = self.data['volume'] / self.data['volume_ma']
            
        self.data['rsi'] = self.calculate_rsi(self.data['close'], 14)
        macd, signal, histogram = self.calculate_macd(self.data['close'])
        self.data['macd'] = macd
        self.data['macd_signal'] = signal
        self.data['macd_histogram'] = histogram
        
        self.data['highest_20'] = self.data['high'].rolling(20).max()
        self.data['lowest_20'] = self.data['low'].rolling(20).min()
        
        # Process signals
        for i in range(max(self.ema_trend, self.adx_period, 20) + 1, len(self.data)):
            current = self.data.iloc[i]
            
            # Update trailing stop if in position
            if self.current_position != 0:
                self._update_trailing_stop(i)
                
                # Check trailing stop exit
                if self._check_trailing_stop_exit(i):
                    signal = self._create_exit_signal(i, "trailing_stop")
                    if signal:
                        signals.append(signal)
                        self.update_position(0)
                        self.trailing_stop = None
                        continue
                        
                # Check trend reversal exit
                if self._check_trend_reversal_exit(i):
                    signal = self._create_exit_signal(i, "trend_reversal")
                    if signal:
                        signals.append(signal)
                        self.update_position(0)
                        self.trailing_stop = None
                        continue
            
            # Look for new trend entries
            if self.current_position == 0:
                # Check for strong uptrend entry
                if self._detect_uptrend_entry(i):
                    signal = self._create_long_signal(i)
                    if signal:
                        signals.append(signal)
                        self.update_position(1, current['close'], current.name)
                        self.trend_direction = 1
                        self._initialize_trailing_stop(i, 1)
                        
                # Check for strong downtrend entry
                elif self._detect_downtrend_entry(i):
                    signal = self._create_short_signal(i)
                    if signal:
                        signals.append(signal)
                        self.update_position(-1, current['close'], current.name)
                        self.trend_direction = -1
                        self._initialize_trailing_stop(i, -1)
                        
        return signals
    
    def _calculate_supertrend(self) -> tuple:
        """Calculate Supertrend indicator."""
        hl2 = (self.data['high'] + self.data['low']) / 2
        atr = self.data['atr']
        
        upper_band = hl2 + (self.supertrend_multiplier * atr)
        lower_band = hl2 - (self.supertrend_multiplier * atr)
        
        supertrend = pd.Series(index=self.data.index, dtype=float)
        direction = pd.Series(index=self.data.index, dtype=int)
        
        for i in range(1, len(self.data)):
            # Calculate basic upper and lower bands
            if pd.isna(upper_band.iloc[i-1]):
                final_upper = upper_band.iloc[i]
            else:
                final_upper = upper_band.iloc[i] if upper_band.iloc[i] < upper_band.iloc[i-1] or self.data['close'].iloc[i-1] > upper_band.iloc[i-1] else upper_band.iloc[i-1]
                
            if pd.isna(lower_band.iloc[i-1]):
                final_lower = lower_band.iloc[i]
            else:
                final_lower = lower_band.iloc[i] if lower_band.iloc[i] > lower_band.iloc[i-1] or self.data['close'].iloc[i-1] < lower_band.iloc[i-1] else lower_band.iloc[i-1]
            
            # Determine supertrend direction
            if pd.isna(supertrend.iloc[i-1]):
                direction.iloc[i] = 1 if self.data['close'].iloc[i] <= final_upper else -1
            else:
                if supertrend.iloc[i-1] == upper_band.iloc[i-1] and self.data['close'].iloc[i] <= final_upper:
                    direction.iloc[i] = 1
                elif supertrend.iloc[i-1] == upper_band.iloc[i-1] and self.data['close'].iloc[i] > final_upper:
                    direction.iloc[i] = -1
                elif supertrend.iloc[i-1] == lower_band.iloc[i-1] and self.data['close'].iloc[i] >= final_lower:
                    direction.iloc[i] = -1
                elif supertrend.iloc[i-1] == lower_band.iloc[i-1] and self.data['close'].iloc[i] < final_lower:
                    direction.iloc[i] = 1
                else:
                    direction.iloc[i] = direction.iloc[i-1]
            
            # Set supertrend value
            supertrend.iloc[i] = final_upper if direction.iloc[i] == 1 else final_lower
            
        return supertrend, direction
    
    def _calculate_adx(self) -> tuple:
        """Calculate ADX and Directional Indicators."""
        high = self.data['high']
        low = self.data['low']
        close = self.data['close']
        
        # Calculate True Range
        tr = pd.concat([
            high - low,
            abs(high - close.shift()),
            abs(low - close.shift())
        ], axis=1).max(axis=1)
        
        # Calculate Directional Movement
        dm_plus = pd.Series(index=self.data.index, dtype=float)
        dm_minus = pd.Series(index=self.data.index, dtype=float)
        
        for i in range(1, len(self.data)):
            up_move = high.iloc[i] - high.iloc[i-1]
            down_move = low.iloc[i-1] - low.iloc[i]
            
            if up_move > down_move and up_move > 0:
                dm_plus.iloc[i] = up_move
            else:
                dm_plus.iloc[i] = 0
                
            if down_move > up_move and down_move > 0:
                dm_minus.iloc[i] = down_move
            else:
                dm_minus.iloc[i] = 0
        
        # Smooth the values
        atr_smooth = tr.rolling(self.adx_period).mean()
        dm_plus_smooth = dm_plus.rolling(self.adx_period).mean()
        dm_minus_smooth = dm_minus.rolling(self.adx_period).mean()
        
        # Calculate DI+ and DI-
        di_plus = 100 * dm_plus_smooth / atr_smooth
        di_minus = 100 * dm_minus_smooth / atr_smooth
        
        # Calculate DX and ADX
        dx = 100 * abs(di_plus - di_minus) / (di_plus + di_minus)
        adx = dx.rolling(self.adx_period).mean()
        
        return adx, di_plus, di_minus
    
    def _detect_uptrend_entry(self, index: int) -> bool:
        """Detect strong uptrend entry conditions."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        # Supertrend bullish signal
        supertrend_bullish = (current['supertrend_direction'] == -1 and 
                             prev['supertrend_direction'] == 1)
        
        # ADX shows strong trend
        adx_strong = current['adx'] > self.adx_threshold
        
        # DI+ > DI- (bullish directional movement)
        di_bullish = current['di_plus'] > current['di_minus']
        
        # Price above trend EMA
        price_above_ema = current['close'] > current['ema_trend']
        
        # EMA trending up
        ema_trending_up = current['ema_trend'] > prev['ema_trend']
        
        # Volume confirmation
        volume_ok = True
        if 'volume_ratio' in self.data.columns:
            volume_ok = current['volume_ratio'] > self.volume_threshold
        
        # MACD bullish
        macd_bullish = current['macd'] > current['macd_signal']
        
        # Price breakout above recent highs
        breakout = current['close'] > current['highest_20'] * 0.999  # Small buffer
        
        return (supertrend_bullish and adx_strong and di_bullish and 
                price_above_ema and ema_trending_up and volume_ok and 
                macd_bullish and breakout)
    
    def _detect_downtrend_entry(self, index: int) -> bool:
        """Detect strong downtrend entry conditions."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        # Supertrend bearish signal
        supertrend_bearish = (current['supertrend_direction'] == 1 and 
                             prev['supertrend_direction'] == -1)
        
        # ADX shows strong trend
        adx_strong = current['adx'] > self.adx_threshold
        
        # DI- > DI+ (bearish directional movement)
        di_bearish = current['di_minus'] > current['di_plus']
        
        # Price below trend EMA
        price_below_ema = current['close'] < current['ema_trend']
        
        # EMA trending down
        ema_trending_down = current['ema_trend'] < prev['ema_trend']
        
        # Volume confirmation
        volume_ok = True
        if 'volume_ratio' in self.data.columns:
            volume_ok = current['volume_ratio'] > self.volume_threshold
        
        # MACD bearish
        macd_bearish = current['macd'] < current['macd_signal']
        
        # Price breakdown below recent lows
        breakdown = current['close'] < current['lowest_20'] * 1.001  # Small buffer
        
        return (supertrend_bearish and adx_strong and di_bearish and 
                price_below_ema and ema_trending_down and volume_ok and 
                macd_bearish and breakdown)
    
    def _initialize_trailing_stop(self, index: int, direction: int):
        """Initialize trailing stop."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        if direction == 1:  # Long position
            self.trailing_stop = current['close'] - (atr_value * self.trailing_stop_atr)
        else:  # Short position
            self.trailing_stop = current['close'] + (atr_value * self.trailing_stop_atr)
    
    def _update_trailing_stop(self, index: int):
        """Update trailing stop."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        if self.current_position == 1:  # Long position
            new_stop = current['close'] - (atr_value * self.trailing_stop_atr)
            if new_stop > self.trailing_stop:
                self.trailing_stop = new_stop
        elif self.current_position == -1:  # Short position
            new_stop = current['close'] + (atr_value * self.trailing_stop_atr)
            if new_stop < self.trailing_stop:
                self.trailing_stop = new_stop
    
    def _check_trailing_stop_exit(self, index: int) -> bool:
        """Check if trailing stop should trigger exit."""
        current = self.data.iloc[index]
        
        if self.current_position == 1:  # Long position
            return current['close'] < self.trailing_stop
        elif self.current_position == -1:  # Short position
            return current['close'] > self.trailing_stop
            
        return False
    
    def _check_trend_reversal_exit(self, index: int) -> bool:
        """Check for trend reversal exit."""
        current = self.data.iloc[index]
        prev = self.data.iloc[index-1]
        
        # Supertrend reversal
        if self.current_position == 1:
            return (current['supertrend_direction'] == 1 and 
                   prev['supertrend_direction'] == -1)
        elif self.current_position == -1:
            return (current['supertrend_direction'] == -1 and 
                   prev['supertrend_direction'] == 1)
                   
        return False
    
    def _create_long_signal(self, index: int) -> TradingSignal:
        """Create long entry signal."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        entry_price = current['close']
        stop_loss = current['supertrend']
        take_profit = entry_price + (abs(entry_price - stop_loss) * self.risk_reward_ratio)
        
        return TradingSignal(
            signal_type=SignalType.BUY,
            price=entry_price,
            timestamp=current.name,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=0.9,
            metadata={
                "strategy": "Trend_Following",
                "adx": current['adx'],
                "supertrend": current['supertrend'],
                "trend_strength": "strong" if current['adx'] > 40 else "moderate"
            }
        )
    
    def _create_short_signal(self, index: int) -> TradingSignal:
        """Create short entry signal."""
        current = self.data.iloc[index]
        atr_value = current['atr']
        
        entry_price = current['close']
        stop_loss = current['supertrend']
        take_profit = entry_price - (abs(stop_loss - entry_price) * self.risk_reward_ratio)
        
        return TradingSignal(
            signal_type=SignalType.SELL,
            price=entry_price,
            timestamp=current.name,
            stop_loss=stop_loss,
            take_profit=take_profit,
            confidence=0.9,
            metadata={
                "strategy": "Trend_Following",
                "adx": current['adx'],
                "supertrend": current['supertrend'],
                "trend_strength": "strong" if current['adx'] > 40 else "moderate"
            }
        )
    
    def _create_exit_signal(self, index: int, reason: str) -> TradingSignal:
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
            confidence=0.95,
            metadata={
                "strategy": "Trend_Following",
                "exit_reason": reason
            }
        )
    
    def calculate_position_size(self, account_balance: float, risk_per_trade: float) -> float:
        """Calculate position size based on trend strength."""
        if not hasattr(self, 'data') or self.data.empty:
            return 0.01
            
        current_adx = self.data['adx'].iloc[-1]
        current_atr = self.data['atr'].iloc[-1]
        
        # Base position size
        risk_amount = account_balance * risk_per_trade
        stop_loss_pips = current_atr * self.trailing_stop_atr * 10000
        position_size = risk_amount / (stop_loss_pips * 1)  # $1 per pip for XAUUSD
        
        # Adjust based on trend strength
        if current_adx > 40:  # Very strong trend
            position_size *= 1.2
        elif current_adx > 30:  # Strong trend
            position_size *= 1.1
        elif current_adx < 20:  # Weak trend
            position_size *= 0.8
        
        position_size = round(position_size, 2)
        return max(0.01, min(position_size, 5.0))
