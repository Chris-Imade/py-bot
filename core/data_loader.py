import pandas as pd
import numpy as np
import yfinance as yf
import MetaTrader5 as mt5
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
import logging

logger = logging.getLogger(__name__)

class DataLoader:
    """
    Data loader for historical and live market data.
    Supports multiple data sources: Yahoo Finance, MetaTrader 5, and CSV files.
    """
    
    def __init__(self):
        self.mt5_initialized = False
        
    def initialize_mt5(self, login: int = None, password: str = None, server: str = None) -> bool:
        """Initialize MetaTrader 5 connection."""
        try:
            if not mt5.initialize():
                logger.error("MT5 initialization failed")
                return False
                
            if login and password and server:
                if not mt5.login(login, password, server):
                    logger.error(f"MT5 login failed: {mt5.last_error()}")
                    return False
                    
            self.mt5_initialized = True
            logger.info("MT5 initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"MT5 initialization error: {e}")
            return False
    
    def get_historical_data(self, 
                          symbol: str = "XAUUSD",
                          timeframe: str = "1m",
                          start_date: datetime = None,
                          end_date: datetime = None,
                          count: int = 1000,
                          source: str = "yahoo") -> pd.DataFrame:
        """
        Get historical market data.
        
        Args:
            symbol: Trading symbol (e.g., "XAUUSD", "GC=F")
            timeframe: Timeframe (1m, 5m, 15m, 1h, 4h, 1d)
            start_date: Start date for data
            end_date: End date for data
            count: Number of bars to retrieve
            source: Data source ("yahoo", "mt5", "csv")
            
        Returns:
            DataFrame with OHLCV data
        """
        try:
            if source == "yahoo":
                return self._get_yahoo_data(symbol, timeframe, start_date, end_date, count)
            elif source == "mt5":
                return self._get_mt5_data(symbol, timeframe, start_date, end_date, count)
            elif source == "csv":
                return self._get_csv_data(symbol)
            else:
                raise ValueError(f"Unsupported data source: {source}")
                
        except Exception as e:
            logger.error(f"Error getting historical data: {e}")
            return pd.DataFrame()
    
    def _get_yahoo_data(self, symbol: str, timeframe: str, start_date: datetime, 
                       end_date: datetime, count: int) -> pd.DataFrame:
        """Get data from Yahoo Finance."""
        # Convert symbol for Yahoo Finance
        yahoo_symbol = self._convert_symbol_for_yahoo(symbol)
        
        # Convert timeframe
        interval = self._convert_timeframe_for_yahoo(timeframe)
        
        # Set default dates if not provided
        if not end_date:
            end_date = datetime.now()
        if not start_date:
            start_date = end_date - timedelta(days=30)
            
        try:
            ticker = yf.Ticker(yahoo_symbol)
            data = ticker.history(start=start_date, end=end_date, interval=interval)
            
            if data.empty:
                logger.warning(f"No data retrieved for {yahoo_symbol}")
                return pd.DataFrame()
            
            # Standardize column names
            data.columns = [col.lower() for col in data.columns]
            data = data.rename(columns={
                'adj close': 'adj_close'
            })
            
            # Ensure we have the required columns
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            for col in required_columns:
                if col not in data.columns:
                    if col == 'volume':
                        data[col] = 0  # Set volume to 0 if not available
                    else:
                        logger.error(f"Missing required column: {col}")
                        return pd.DataFrame()
            
            # Limit to requested count
            if count and len(data) > count:
                data = data.tail(count)
                
            logger.info(f"Retrieved {len(data)} bars for {yahoo_symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Yahoo Finance data error: {e}")
            return pd.DataFrame()
    
    def _get_mt5_data(self, symbol: str, timeframe: str, start_date: datetime,
                     end_date: datetime, count: int) -> pd.DataFrame:
        """Get data from MetaTrader 5."""
        if not self.mt5_initialized:
            logger.error("MT5 not initialized")
            return pd.DataFrame()
            
        try:
            # Convert timeframe
            mt5_timeframe = self._convert_timeframe_for_mt5(timeframe)
            
            if start_date and end_date:
                rates = mt5.copy_rates_range(symbol, mt5_timeframe, start_date, end_date)
            else:
                rates = mt5.copy_rates_from_pos(symbol, mt5_timeframe, 0, count)
                
            if rates is None or len(rates) == 0:
                logger.warning(f"No MT5 data retrieved for {symbol}")
                return pd.DataFrame()
            
            # Convert to DataFrame
            data = pd.DataFrame(rates)
            data['time'] = pd.to_datetime(data['time'], unit='s')
            data.set_index('time', inplace=True)
            
            # Rename columns to match standard format
            data = data.rename(columns={
                'tick_volume': 'volume'
            })
            
            logger.info(f"Retrieved {len(data)} bars from MT5 for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"MT5 data error: {e}")
            return pd.DataFrame()
    
    def _get_csv_data(self, file_path: str) -> pd.DataFrame:
        """Load data from CSV file."""
        try:
            data = pd.read_csv(file_path)
            
            # Try to parse datetime column
            datetime_columns = ['time', 'timestamp', 'date', 'datetime']
            for col in datetime_columns:
                if col in data.columns:
                    data[col] = pd.to_datetime(data[col])
                    data.set_index(col, inplace=True)
                    break
            
            # Standardize column names
            data.columns = [col.lower() for col in data.columns]
            
            logger.info(f"Loaded {len(data)} bars from CSV: {file_path}")
            return data
            
        except Exception as e:
            logger.error(f"CSV data error: {e}")
            return pd.DataFrame()
    
    def get_live_data(self, symbol: str = "XAUUSD", source: str = "mt5") -> Dict:
        """
        Get current live market data.
        
        Returns:
            Dictionary with current price data
        """
        try:
            if source == "mt5":
                return self._get_mt5_live_data(symbol)
            elif source == "yahoo":
                return self._get_yahoo_live_data(symbol)
            else:
                raise ValueError(f"Unsupported live data source: {source}")
                
        except Exception as e:
            logger.error(f"Error getting live data: {e}")
            return {}
    
    def _get_mt5_live_data(self, symbol: str) -> Dict:
        """Get live data from MT5."""
        if not self.mt5_initialized:
            logger.error("MT5 not initialized")
            return {}
            
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick is None:
                logger.error(f"No tick data for {symbol}")
                return {}
                
            return {
                'symbol': symbol,
                'bid': tick.bid,
                'ask': tick.ask,
                'last': tick.last,
                'volume': tick.volume,
                'time': datetime.fromtimestamp(tick.time),
                'spread': tick.ask - tick.bid
            }
            
        except Exception as e:
            logger.error(f"MT5 live data error: {e}")
            return {}
    
    def _get_yahoo_live_data(self, symbol: str) -> Dict:
        """Get live data from Yahoo Finance."""
        try:
            yahoo_symbol = self._convert_symbol_for_yahoo(symbol)
            ticker = yf.Ticker(yahoo_symbol)
            info = ticker.info
            
            return {
                'symbol': symbol,
                'bid': info.get('bid', 0),
                'ask': info.get('ask', 0),
                'last': info.get('regularMarketPrice', 0),
                'volume': info.get('regularMarketVolume', 0),
                'time': datetime.now(),
                'spread': info.get('ask', 0) - info.get('bid', 0)
            }
            
        except Exception as e:
            logger.error(f"Yahoo live data error: {e}")
            return {}
    
    def _convert_symbol_for_yahoo(self, symbol: str) -> str:
        """Convert trading symbol to Yahoo Finance format."""
        symbol_map = {
            'XAUUSD': 'GC=F',  # Gold futures
            'EURUSD': 'EURUSD=X',
            'GBPUSD': 'GBPUSD=X',
            'USDJPY': 'USDJPY=X',
            'USDCHF': 'USDCHF=X',
            'AUDUSD': 'AUDUSD=X',
            'USDCAD': 'USDCAD=X',
            'NZDUSD': 'NZDUSD=X'
        }
        return symbol_map.get(symbol, symbol)
    
    def _convert_timeframe_for_yahoo(self, timeframe: str) -> str:
        """Convert timeframe to Yahoo Finance format."""
        timeframe_map = {
            '1m': '1m',
            '2m': '2m',
            '5m': '5m',
            '15m': '15m',
            '30m': '30m',
            '1h': '1h',
            '2h': '2h',
            '4h': '4h',
            '1d': '1d',
            '1w': '1wk',
            '1M': '1mo'
        }
        return timeframe_map.get(timeframe, '1h')
    
    def _convert_timeframe_for_mt5(self, timeframe: str):
        """Convert timeframe to MT5 format."""
        timeframe_map = {
            '1m': mt5.TIMEFRAME_M1,
            '2m': mt5.TIMEFRAME_M2,
            '3m': mt5.TIMEFRAME_M3,
            '4m': mt5.TIMEFRAME_M4,
            '5m': mt5.TIMEFRAME_M5,
            '6m': mt5.TIMEFRAME_M6,
            '10m': mt5.TIMEFRAME_M10,
            '12m': mt5.TIMEFRAME_M12,
            '15m': mt5.TIMEFRAME_M15,
            '20m': mt5.TIMEFRAME_M20,
            '30m': mt5.TIMEFRAME_M30,
            '1h': mt5.TIMEFRAME_H1,
            '2h': mt5.TIMEFRAME_H2,
            '3h': mt5.TIMEFRAME_H3,
            '4h': mt5.TIMEFRAME_H4,
            '6h': mt5.TIMEFRAME_H6,
            '8h': mt5.TIMEFRAME_H8,
            '12h': mt5.TIMEFRAME_H12,
            '1d': mt5.TIMEFRAME_D1,
            '1w': mt5.TIMEFRAME_W1,
            '1M': mt5.TIMEFRAME_MN1
        }
        return timeframe_map.get(timeframe, mt5.TIMEFRAME_H1)
    
    def validate_data(self, data: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        Validate market data quality.
        
        Returns:
            Tuple of (is_valid, list_of_issues)
        """
        issues = []
        
        if data.empty:
            issues.append("Data is empty")
            return False, issues
        
        required_columns = ['open', 'high', 'low', 'close']
        missing_columns = [col for col in required_columns if col not in data.columns]
        if missing_columns:
            issues.append(f"Missing columns: {missing_columns}")
        
        # Check for invalid OHLC relationships
        invalid_ohlc = data[(data['high'] < data['low']) | 
                           (data['high'] < data['open']) | 
                           (data['high'] < data['close']) |
                           (data['low'] > data['open']) | 
                           (data['low'] > data['close'])]
        
        if not invalid_ohlc.empty:
            issues.append(f"Invalid OHLC relationships in {len(invalid_ohlc)} rows")
        
        # Check for missing values
        null_counts = data.isnull().sum()
        if null_counts.any():
            issues.append(f"Missing values: {null_counts.to_dict()}")
        
        # Check for duplicate timestamps
        if data.index.duplicated().any():
            issues.append("Duplicate timestamps found")
        
        # Check for extreme price movements (potential data errors)
        price_changes = data['close'].pct_change().abs()
        extreme_changes = price_changes > 0.1  # 10% change
        if extreme_changes.any():
            issues.append(f"Extreme price changes detected: {extreme_changes.sum()} instances")
        
        is_valid = len(issues) == 0
        return is_valid, issues
    
    def resample_data(self, data: pd.DataFrame, target_timeframe: str) -> pd.DataFrame:
        """
        Resample data to different timeframe.
        
        Args:
            data: Input OHLCV data
            target_timeframe: Target timeframe (5m, 15m, 1h, etc.)
            
        Returns:
            Resampled DataFrame
        """
        try:
            # Convert timeframe to pandas frequency
            freq_map = {
                '1m': '1T',
                '2m': '2T',
                '5m': '5T',
                '15m': '15T',
                '30m': '30T',
                '1h': '1H',
                '2h': '2H',
                '4h': '4H',
                '1d': '1D',
                '1w': '1W',
                '1M': '1M'
            }
            
            freq = freq_map.get(target_timeframe)
            if not freq:
                raise ValueError(f"Unsupported timeframe: {target_timeframe}")
            
            # Resample OHLCV data
            resampled = data.resample(freq).agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
            
            logger.info(f"Resampled data from {len(data)} to {len(resampled)} bars")
            return resampled
            
        except Exception as e:
            logger.error(f"Resampling error: {e}")
            return pd.DataFrame()
    
    def cleanup(self):
        """Cleanup resources."""
        if self.mt5_initialized:
            mt5.shutdown()
            self.mt5_initialized = False
            logger.info("MT5 connection closed")
