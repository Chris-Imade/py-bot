import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

class TradingAnalytics:
    """
    Comprehensive trading analytics for backtesting and live trading results.
    Provides detailed performance metrics, risk analysis, and visualization.
    """
    
    def __init__(self):
        self.metrics = {}
        self.charts = {}
        
    def analyze_backtest_results(self, results: Dict) -> Dict:
        """
        Analyze backtest results and generate comprehensive analytics.
        
        Args:
            results: Backtest results dictionary
            
        Returns:
            Dictionary with detailed analytics
        """
        if not results or not results.get('trades'):
            return self._empty_analysis()
        
        trades_df = pd.DataFrame(results['trades'])
        equity_df = pd.DataFrame(results['equity_curve']) if results.get('equity_curve') else pd.DataFrame()
        
        analytics = {
            'basic_metrics': self._calculate_basic_metrics(results, trades_df),
            'risk_metrics': self._calculate_risk_metrics(results, trades_df, equity_df),
            'trade_analysis': self._analyze_trades(trades_df),
            'time_analysis': self._analyze_time_patterns(trades_df),
            'drawdown_analysis': self._analyze_drawdowns(equity_df),
            'monthly_returns': self._calculate_monthly_returns(trades_df),
            'performance_attribution': self._analyze_performance_attribution(trades_df)
        }
        
        return analytics
    
    def _empty_analysis(self) -> Dict:
        """Return empty analysis for cases with no trades."""
        return {
            'basic_metrics': {},
            'risk_metrics': {},
            'trade_analysis': {},
            'time_analysis': {},
            'drawdown_analysis': {},
            'monthly_returns': {},
            'performance_attribution': {}
        }
    
    def _calculate_basic_metrics(self, results: Dict, trades_df: pd.DataFrame) -> Dict:
        """Calculate basic performance metrics."""
        if trades_df.empty:
            return {}
        
        total_trades = len(trades_df)
        winning_trades = len(trades_df[trades_df['pnl'] > 0])
        losing_trades = len(trades_df[trades_df['pnl'] < 0])
        
        win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
        
        avg_win = trades_df[trades_df['pnl'] > 0]['pnl'].mean() if winning_trades > 0 else 0
        avg_loss = trades_df[trades_df['pnl'] < 0]['pnl'].mean() if losing_trades > 0 else 0
        
        largest_win = trades_df['pnl'].max() if not trades_df.empty else 0
        largest_loss = trades_df['pnl'].min() if not trades_df.empty else 0
        
        profit_factor = abs(avg_win * winning_trades / (avg_loss * losing_trades)) if losing_trades > 0 and avg_loss < 0 else float('inf')
        
        return {
            'total_trades': total_trades,
            'winning_trades': winning_trades,
            'losing_trades': losing_trades,
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'largest_win': largest_win,
            'largest_loss': largest_loss,
            'profit_factor': profit_factor,
            'avg_trade_duration': trades_df['duration_hours'].mean() if 'duration_hours' in trades_df.columns else 0,
            'total_commission': results.get('commission_paid', 0)
        }
    
    def _calculate_risk_metrics(self, results: Dict, trades_df: pd.DataFrame, equity_df: pd.DataFrame) -> Dict:
        """Calculate risk and volatility metrics."""
        if trades_df.empty:
            return {}
        
        returns = trades_df['pnl'] / results.get('initial_balance', 100000)
        
        # Sharpe ratio
        sharpe_ratio = self._calculate_sharpe_ratio(returns.tolist())
        
        # Sortino ratio
        sortino_ratio = self._calculate_sortino_ratio(returns.tolist())
        
        # Calmar ratio
        calmar_ratio = (results.get('total_return_pct', 0) / 100) / (results.get('max_drawdown', 1) / 100) if results.get('max_drawdown', 0) > 0 else 0
        
        # Value at Risk (VaR)
        var_95 = np.percentile(returns, 5) if len(returns) > 0 else 0
        var_99 = np.percentile(returns, 1) if len(returns) > 0 else 0
        
        # Expected Shortfall (Conditional VaR)
        es_95 = returns[returns <= var_95].mean() if len(returns[returns <= var_95]) > 0 else 0
        
        # Maximum consecutive losses
        max_consecutive_losses = self._calculate_max_consecutive_losses(trades_df['pnl'].tolist())
        
        # Recovery factor
        recovery_factor = results.get('total_return', 0) / results.get('max_drawdown', 1) if results.get('max_drawdown', 0) > 0 else 0
        
        return {
            'sharpe_ratio': sharpe_ratio,
            'sortino_ratio': sortino_ratio,
            'calmar_ratio': calmar_ratio,
            'var_95': var_95 * 100,
            'var_99': var_99 * 100,
            'expected_shortfall_95': es_95 * 100,
            'max_consecutive_losses': max_consecutive_losses,
            'recovery_factor': recovery_factor,
            'volatility': returns.std() * np.sqrt(252) * 100,  # Annualized volatility
            'downside_deviation': returns[returns < 0].std() * np.sqrt(252) * 100 if len(returns[returns < 0]) > 0 else 0
        }
    
    def _analyze_trades(self, trades_df: pd.DataFrame) -> Dict:
        """Analyze individual trades."""
        if trades_df.empty:
            return {}
        
        # Trade size analysis
        avg_trade_size = trades_df['quantity'].mean()
        max_trade_size = trades_df['quantity'].max()
        min_trade_size = trades_df['quantity'].min()
        
        # P&L distribution
        pnl_std = trades_df['pnl'].std()
        pnl_skewness = trades_df['pnl'].skew()
        pnl_kurtosis = trades_df['pnl'].kurtosis()
        
        # Trade duration analysis
        if 'duration_hours' in trades_df.columns:
            avg_duration = trades_df['duration_hours'].mean()
            max_duration = trades_df['duration_hours'].max()
            min_duration = trades_df['duration_hours'].min()
        else:
            avg_duration = max_duration = min_duration = 0
        
        # Long vs Short analysis
        long_trades = trades_df[trades_df['side'] == 'long']
        short_trades = trades_df[trades_df['side'] == 'short']
        
        long_win_rate = len(long_trades[long_trades['pnl'] > 0]) / len(long_trades) * 100 if len(long_trades) > 0 else 0
        short_win_rate = len(short_trades[short_trades['pnl'] > 0]) / len(short_trades) * 100 if len(short_trades) > 0 else 0
        
        return {
            'avg_trade_size': avg_trade_size,
            'max_trade_size': max_trade_size,
            'min_trade_size': min_trade_size,
            'pnl_std': pnl_std,
            'pnl_skewness': pnl_skewness,
            'pnl_kurtosis': pnl_kurtosis,
            'avg_duration_hours': avg_duration,
            'max_duration_hours': max_duration,
            'min_duration_hours': min_duration,
            'long_trades_count': len(long_trades),
            'short_trades_count': len(short_trades),
            'long_win_rate': long_win_rate,
            'short_win_rate': short_win_rate,
            'long_avg_pnl': long_trades['pnl'].mean() if len(long_trades) > 0 else 0,
            'short_avg_pnl': short_trades['pnl'].mean() if len(short_trades) > 0 else 0
        }
    
    def _analyze_time_patterns(self, trades_df: pd.DataFrame) -> Dict:
        """Analyze time-based trading patterns."""
        if trades_df.empty or 'entry_time' not in trades_df.columns:
            return {}
        
        # Convert to datetime if not already
        trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
        
        # Hour of day analysis
        trades_df['hour'] = trades_df['entry_time'].dt.hour
        hourly_pnl = trades_df.groupby('hour')['pnl'].agg(['count', 'mean', 'sum']).to_dict()
        
        # Day of week analysis
        trades_df['day_of_week'] = trades_df['entry_time'].dt.day_name()
        daily_pnl = trades_df.groupby('day_of_week')['pnl'].agg(['count', 'mean', 'sum']).to_dict()
        
        # Monthly analysis
        trades_df['month'] = trades_df['entry_time'].dt.month_name()
        monthly_pnl = trades_df.groupby('month')['pnl'].agg(['count', 'mean', 'sum']).to_dict()
        
        return {
            'hourly_analysis': hourly_pnl,
            'daily_analysis': daily_pnl,
            'monthly_analysis': monthly_pnl,
            'best_trading_hour': trades_df.groupby('hour')['pnl'].mean().idxmax(),
            'worst_trading_hour': trades_df.groupby('hour')['pnl'].mean().idxmin(),
            'best_trading_day': trades_df.groupby('day_of_week')['pnl'].mean().idxmax(),
            'worst_trading_day': trades_df.groupby('day_of_week')['pnl'].mean().idxmin()
        }
    
    def _analyze_drawdowns(self, equity_df: pd.DataFrame) -> Dict:
        """Analyze drawdown patterns."""
        if equity_df.empty or 'balance' not in equity_df.columns:
            return {}
        
        # Calculate running maximum and drawdown
        equity_df['running_max'] = equity_df['balance'].expanding().max()
        equity_df['drawdown'] = (equity_df['balance'] - equity_df['running_max']) / equity_df['running_max'] * 100
        
        # Find drawdown periods
        drawdown_periods = []
        in_drawdown = False
        start_idx = None
        
        for idx, row in equity_df.iterrows():
            if row['drawdown'] < 0 and not in_drawdown:
                in_drawdown = True
                start_idx = idx
            elif row['drawdown'] >= 0 and in_drawdown:
                in_drawdown = False
                if start_idx is not None:
                    period_data = equity_df.loc[start_idx:idx]
                    drawdown_periods.append({
                        'start': start_idx,
                        'end': idx,
                        'duration': len(period_data),
                        'max_drawdown': period_data['drawdown'].min(),
                        'recovery_time': len(period_data)
                    })
        
        if not drawdown_periods:
            return {'max_drawdown': 0, 'avg_drawdown_duration': 0, 'drawdown_periods': 0}
        
        return {
            'max_drawdown': abs(min([dd['max_drawdown'] for dd in drawdown_periods])),
            'avg_drawdown_duration': np.mean([dd['duration'] for dd in drawdown_periods]),
            'drawdown_periods': len(drawdown_periods),
            'avg_recovery_time': np.mean([dd['recovery_time'] for dd in drawdown_periods]),
            'longest_drawdown_duration': max([dd['duration'] for dd in drawdown_periods])
        }
    
    def _calculate_monthly_returns(self, trades_df: pd.DataFrame) -> Dict:
        """Calculate monthly returns."""
        if trades_df.empty or 'entry_time' not in trades_df.columns:
            return {}
        
        trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
        trades_df['year_month'] = trades_df['entry_time'].dt.to_period('M')
        
        monthly_returns = trades_df.groupby('year_month')['pnl'].sum().to_dict()
        
        # Convert period index to string for JSON serialization
        monthly_returns = {str(k): v for k, v in monthly_returns.items()}
        
        return {
            'monthly_pnl': monthly_returns,
            'best_month': max(monthly_returns.values()) if monthly_returns else 0,
            'worst_month': min(monthly_returns.values()) if monthly_returns else 0,
            'positive_months': len([v for v in monthly_returns.values() if v > 0]),
            'negative_months': len([v for v in monthly_returns.values() if v < 0])
        }
    
    def _analyze_performance_attribution(self, trades_df: pd.DataFrame) -> Dict:
        """Analyze performance attribution by strategy components."""
        if trades_df.empty:
            return {}
        
        attribution = {}
        
        # Performance by trade side
        long_pnl = trades_df[trades_df['side'] == 'long']['pnl'].sum()
        short_pnl = trades_df[trades_df['side'] == 'short']['pnl'].sum()
        
        attribution['by_side'] = {
            'long_contribution': long_pnl,
            'short_contribution': short_pnl,
            'long_percentage': (long_pnl / (long_pnl + short_pnl) * 100) if (long_pnl + short_pnl) != 0 else 0,
            'short_percentage': (short_pnl / (long_pnl + short_pnl) * 100) if (long_pnl + short_pnl) != 0 else 0
        }
        
        # Performance by trade size quartiles
        if 'quantity' in trades_df.columns:
            trades_df['size_quartile'] = pd.qcut(trades_df['quantity'], 4, labels=['Q1', 'Q2', 'Q3', 'Q4'])
            size_attribution = trades_df.groupby('size_quartile')['pnl'].sum().to_dict()
            attribution['by_size'] = size_attribution
        
        return attribution
    
    def _calculate_sharpe_ratio(self, returns: List[float], risk_free_rate: float = 0.02) -> float:
        """Calculate Sharpe ratio."""
        if not returns or len(returns) < 2:
            return 0.0
        
        returns_array = np.array(returns)
        excess_returns = returns_array - risk_free_rate / 252
        
        if np.std(excess_returns) == 0:
            return 0.0
        
        return np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)
    
    def _calculate_sortino_ratio(self, returns: List[float], risk_free_rate: float = 0.02) -> float:
        """Calculate Sortino ratio."""
        if not returns or len(returns) < 2:
            return 0.0
        
        returns_array = np.array(returns)
        excess_returns = returns_array - risk_free_rate / 252
        downside_returns = excess_returns[excess_returns < 0]
        
        if len(downside_returns) == 0 or np.std(downside_returns) == 0:
            return 0.0
        
        return np.mean(excess_returns) / np.std(downside_returns) * np.sqrt(252)
    
    def _calculate_max_consecutive_losses(self, pnl_list: List[float]) -> int:
        """Calculate maximum consecutive losses."""
        max_consecutive = 0
        current_consecutive = 0
        
        for pnl in pnl_list:
            if pnl < 0:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0
        
        return max_consecutive
    
    def create_performance_charts(self, results: Dict, analytics: Dict) -> Dict:
        """Create performance visualization charts."""
        charts = {}
        
        if not results.get('trades'):
            return charts
        
        trades_df = pd.DataFrame(results['trades'])
        equity_df = pd.DataFrame(results['equity_curve']) if results.get('equity_curve') else pd.DataFrame()
        
        # Equity curve chart
        charts['equity_curve'] = self._create_equity_curve_chart(equity_df)
        
        # Drawdown chart
        charts['drawdown'] = self._create_drawdown_chart(equity_df)
        
        # Monthly returns heatmap
        charts['monthly_heatmap'] = self._create_monthly_returns_heatmap(trades_df)
        
        # Trade distribution
        charts['trade_distribution'] = self._create_trade_distribution_chart(trades_df)
        
        # Performance by time
        charts['hourly_performance'] = self._create_hourly_performance_chart(trades_df)
        
        # Win/Loss analysis
        charts['win_loss_analysis'] = self._create_win_loss_chart(trades_df)
        
        return charts
    
    def _create_equity_curve_chart(self, equity_df: pd.DataFrame) -> go.Figure:
        """Create equity curve chart."""
        if equity_df.empty:
            return go.Figure()
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=equity_df['timestamp'],
            y=equity_df['balance'],
            mode='lines',
            name='Account Balance',
            line=dict(color='blue', width=2)
        ))
        
        fig.update_layout(
            title='Equity Curve',
            xaxis_title='Time',
            yaxis_title='Account Balance ($)',
            hovermode='x unified'
        )
        
        return fig
    
    def _create_drawdown_chart(self, equity_df: pd.DataFrame) -> go.Figure:
        """Create drawdown chart."""
        if equity_df.empty:
            return go.Figure()
        
        # Calculate drawdown
        equity_df['running_max'] = equity_df['balance'].expanding().max()
        equity_df['drawdown'] = (equity_df['balance'] - equity_df['running_max']) / equity_df['running_max'] * 100
        
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=equity_df['timestamp'],
            y=equity_df['drawdown'],
            mode='lines',
            fill='tonegative',
            name='Drawdown',
            line=dict(color='red', width=1),
            fillcolor='rgba(255, 0, 0, 0.3)'
        ))
        
        fig.update_layout(
            title='Drawdown Analysis',
            xaxis_title='Time',
            yaxis_title='Drawdown (%)',
            hovermode='x unified'
        )
        
        return fig
    
    def _create_monthly_returns_heatmap(self, trades_df: pd.DataFrame) -> go.Figure:
        """Create monthly returns heatmap."""
        if trades_df.empty or 'entry_time' not in trades_df.columns:
            return go.Figure()
        
        trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
        trades_df['year'] = trades_df['entry_time'].dt.year
        trades_df['month'] = trades_df['entry_time'].dt.month
        
        monthly_returns = trades_df.groupby(['year', 'month'])['pnl'].sum().reset_index()
        
        if monthly_returns.empty:
            return go.Figure()
        
        # Create pivot table for heatmap
        heatmap_data = monthly_returns.pivot(index='year', columns='month', values='pnl')
        
        fig = go.Figure(data=go.Heatmap(
            z=heatmap_data.values,
            x=['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
            y=heatmap_data.index,
            colorscale='RdYlGn',
            colorbar=dict(title="P&L ($)")
        ))
        
        fig.update_layout(
            title='Monthly Returns Heatmap',
            xaxis_title='Month',
            yaxis_title='Year'
        )
        
        return fig
    
    def _create_trade_distribution_chart(self, trades_df: pd.DataFrame) -> go.Figure:
        """Create trade P&L distribution chart."""
        if trades_df.empty:
            return go.Figure()
        
        fig = go.Figure(data=[go.Histogram(
            x=trades_df['pnl'],
            nbinsx=30,
            name='Trade P&L Distribution'
        )])
        
        fig.update_layout(
            title='Trade P&L Distribution',
            xaxis_title='P&L ($)',
            yaxis_title='Frequency'
        )
        
        return fig
    
    def _create_hourly_performance_chart(self, trades_df: pd.DataFrame) -> go.Figure:
        """Create hourly performance chart."""
        if trades_df.empty or 'entry_time' not in trades_df.columns:
            return go.Figure()
        
        trades_df['entry_time'] = pd.to_datetime(trades_df['entry_time'])
        trades_df['hour'] = trades_df['entry_time'].dt.hour
        
        hourly_stats = trades_df.groupby('hour')['pnl'].agg(['sum', 'count']).reset_index()
        
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        
        fig.add_trace(
            go.Bar(x=hourly_stats['hour'], y=hourly_stats['sum'], name='Total P&L'),
            secondary_y=False,
        )
        
        fig.add_trace(
            go.Scatter(x=hourly_stats['hour'], y=hourly_stats['count'], 
                      mode='lines+markers', name='Trade Count'),
            secondary_y=True,
        )
        
        fig.update_xaxes(title_text="Hour of Day")
        fig.update_yaxes(title_text="P&L ($)", secondary_y=False)
        fig.update_yaxes(title_text="Trade Count", secondary_y=True)
        
        fig.update_layout(title_text="Performance by Hour of Day")
        
        return fig
    
    def _create_win_loss_chart(self, trades_df: pd.DataFrame) -> go.Figure:
        """Create win/loss analysis chart."""
        if trades_df.empty:
            return go.Figure()
        
        wins = trades_df[trades_df['pnl'] > 0]['pnl']
        losses = trades_df[trades_df['pnl'] < 0]['pnl']
        
        fig = go.Figure()
        
        fig.add_trace(go.Box(
            y=wins,
            name='Winning Trades',
            boxpoints='all',
            jitter=0.3,
            pointpos=-1.8
        ))
        
        fig.add_trace(go.Box(
            y=losses,
            name='Losing Trades',
            boxpoints='all',
            jitter=0.3,
            pointpos=-1.8
        ))
        
        fig.update_layout(
            title='Win/Loss Distribution',
            yaxis_title='P&L ($)'
        )
        
        return fig
