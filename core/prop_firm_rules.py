import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class PropFirmType(Enum):
    FTMO = "FTMO"
    MFF = "MyForexFunds"
    TFF = "TheFundedTrader"
    APEX = "ApexTrader"
    TOPSTEP = "TopstepTrader"

@dataclass
class PropFirmRule:
    """Represents a prop firm trading rule."""
    name: str
    description: str
    limit_value: float
    current_value: float = 0.0
    is_violated: bool = False
    violation_count: int = 0

@dataclass
class PropFirmChallenge:
    """Represents a prop firm challenge configuration."""
    firm_type: PropFirmType
    account_size: float
    profit_target: float  # Percentage
    max_daily_loss: float  # Percentage
    max_total_loss: float  # Percentage
    min_trading_days: int
    max_trading_days: int
    consistency_rule: bool = False
    weekend_holding: bool = True
    news_trading: bool = True
    ea_allowed: bool = True

class PropFirmRulesEngine:
    """
    Prop firm rules engine for monitoring and validating trading performance
    against various prop firm challenge requirements.
    """
    
    def __init__(self, challenge: PropFirmChallenge):
        self.challenge = challenge
        self.rules = self._initialize_rules()
        self.daily_stats = {}
        self.violation_history = []
        
    def _initialize_rules(self) -> Dict[str, PropFirmRule]:
        """Initialize prop firm rules based on challenge type."""
        rules = {}
        
        # Profit target rule
        rules['profit_target'] = PropFirmRule(
            name="Profit Target",
            description=f"Achieve {self.challenge.profit_target}% profit",
            limit_value=self.challenge.account_size * (self.challenge.profit_target / 100)
        )
        
        # Maximum daily loss rule
        rules['max_daily_loss'] = PropFirmRule(
            name="Maximum Daily Loss",
            description=f"Do not exceed {self.challenge.max_daily_loss}% daily loss",
            limit_value=self.challenge.account_size * (self.challenge.max_daily_loss / 100)
        )
        
        # Maximum total loss rule
        rules['max_total_loss'] = PropFirmRule(
            name="Maximum Total Loss",
            description=f"Do not exceed {self.challenge.max_total_loss}% total loss",
            limit_value=self.challenge.account_size * (self.challenge.max_total_loss / 100)
        )
        
        # Minimum trading days rule
        rules['min_trading_days'] = PropFirmRule(
            name="Minimum Trading Days",
            description=f"Trade for at least {self.challenge.min_trading_days} days",
            limit_value=self.challenge.min_trading_days
        )
        
        # Maximum trading days rule
        rules['max_trading_days'] = PropFirmRule(
            name="Maximum Trading Days",
            description=f"Complete challenge within {self.challenge.max_trading_days} days",
            limit_value=self.challenge.max_trading_days
        )
        
        # Add firm-specific rules
        if self.challenge.firm_type == PropFirmType.FTMO:
            self._add_ftmo_specific_rules(rules)
        elif self.challenge.firm_type == PropFirmType.MFF:
            self._add_mff_specific_rules(rules)
        elif self.challenge.firm_type == PropFirmType.TFF:
            self._add_tff_specific_rules(rules)
        
        return rules
    
    def _add_ftmo_specific_rules(self, rules: Dict[str, PropFirmRule]):
        """Add FTMO-specific rules."""
        # Consistency rule (no single day profit > 50% of total profit target)
        if self.challenge.consistency_rule:
            rules['consistency'] = PropFirmRule(
                name="Consistency Rule",
                description="No single day profit > 50% of total profit",
                limit_value=self.challenge.account_size * (self.challenge.profit_target / 100) * 0.5
            )
    
    def _add_mff_specific_rules(self, rules: Dict[str, PropFirmRule]):
        """Add MyForexFunds-specific rules."""
        # MFF has different scaling requirements
        pass
    
    def _add_tff_specific_rules(self, rules: Dict[str, PropFirmRule]):
        """Add TheFundedTrader-specific rules."""
        # TFF specific rules
        pass
    
    def update_daily_performance(self, date: datetime, trades: List[Dict], 
                                current_balance: float, starting_balance: float):
        """Update daily performance and check rules."""
        daily_pnl = sum(trade['pnl'] for trade in trades)
        daily_return = (daily_pnl / starting_balance) * 100
        
        # Store daily stats
        self.daily_stats[date.date()] = {
            'pnl': daily_pnl,
            'return_pct': daily_return,
            'trades_count': len(trades),
            'balance': current_balance,
            'drawdown': max(0, starting_balance - current_balance)
        }
        
        # Update rules
        self._update_profit_target(current_balance)
        self._update_daily_loss(daily_pnl, date)
        self._update_total_loss(current_balance)
        self._update_trading_days()
        
        if self.challenge.consistency_rule:
            self._update_consistency_rule(daily_pnl, date)
    
    def _update_profit_target(self, current_balance: float):
        """Update profit target rule."""
        rule = self.rules['profit_target']
        current_profit = current_balance - self.challenge.account_size
        rule.current_value = current_profit
        
        # Check if target achieved
        if current_profit >= rule.limit_value:
            rule.is_violated = False  # This is a positive achievement
    
    def _update_daily_loss(self, daily_pnl: float, date: datetime):
        """Update daily loss rule."""
        rule = self.rules['max_daily_loss']
        
        # Only consider losses
        if daily_pnl < 0:
            daily_loss = abs(daily_pnl)
            rule.current_value = daily_loss
            
            if daily_loss > rule.limit_value:
                rule.is_violated = True
                rule.violation_count += 1
                self._log_violation(rule.name, date, daily_loss, rule.limit_value)
        else:
            rule.current_value = 0.0
    
    def _update_total_loss(self, current_balance: float):
        """Update total loss rule."""
        rule = self.rules['max_total_loss']
        
        if current_balance < self.challenge.account_size:
            total_loss = self.challenge.account_size - current_balance
            rule.current_value = total_loss
            
            if total_loss > rule.limit_value:
                rule.is_violated = True
                rule.violation_count += 1
                self._log_violation(rule.name, datetime.now(), total_loss, rule.limit_value)
        else:
            rule.current_value = 0.0
    
    def _update_trading_days(self):
        """Update trading days rules."""
        trading_days = len([day for day, stats in self.daily_stats.items() 
                           if stats['trades_count'] > 0])
        
        # Update minimum trading days
        min_rule = self.rules['min_trading_days']
        min_rule.current_value = trading_days
        
        # Update maximum trading days (total calendar days)
        max_rule = self.rules['max_trading_days']
        if self.daily_stats:
            start_date = min(self.daily_stats.keys())
            current_date = max(self.daily_stats.keys())
            total_days = (current_date - start_date).days + 1
            max_rule.current_value = total_days
            
            if total_days > max_rule.limit_value:
                max_rule.is_violated = True
                max_rule.violation_count += 1
    
    def _update_consistency_rule(self, daily_pnl: float, date: datetime):
        """Update consistency rule (FTMO specific)."""
        if 'consistency' not in self.rules:
            return
            
        rule = self.rules['consistency']
        
        # Only check for profitable days
        if daily_pnl > 0:
            rule.current_value = daily_pnl
            
            if daily_pnl > rule.limit_value:
                rule.is_violated = True
                rule.violation_count += 1
                self._log_violation(rule.name, date, daily_pnl, rule.limit_value)
    
    def _log_violation(self, rule_name: str, date: datetime, current_value: float, limit_value: float):
        """Log rule violation."""
        violation = {
            'rule': rule_name,
            'date': date,
            'current_value': current_value,
            'limit_value': limit_value,
            'severity': 'critical' if rule_name in ['max_daily_loss', 'max_total_loss'] else 'warning'
        }
        
        self.violation_history.append(violation)
        logger.warning(f"Rule violation: {rule_name} - {current_value:.2f} exceeds {limit_value:.2f}")
    
    def get_challenge_status(self) -> Dict:
        """Get current challenge status."""
        total_violations = sum(rule.violation_count for rule in self.rules.values())
        critical_violations = sum(1 for rule in self.rules.values() 
                                if rule.is_violated and rule.name in ['max_daily_loss', 'max_total_loss'])
        
        # Determine overall status
        if critical_violations > 0:
            status = "FAILED"
        elif self.rules['profit_target'].current_value >= self.rules['profit_target'].limit_value:
            if self._check_all_requirements_met():
                status = "PASSED"
            else:
                status = "TARGET_REACHED"
        else:
            status = "IN_PROGRESS"
        
        return {
            'status': status,
            'profit_target_progress': (self.rules['profit_target'].current_value / 
                                     self.rules['profit_target'].limit_value * 100),
            'days_traded': self.rules['min_trading_days'].current_value,
            'total_violations': total_violations,
            'critical_violations': critical_violations,
            'rules_status': {name: self._rule_status(rule) for name, rule in self.rules.items()},
            'daily_stats': self.daily_stats,
            'violation_history': self.violation_history
        }
    
    def _check_all_requirements_met(self) -> bool:
        """Check if all requirements are met for passing."""
        # Profit target achieved
        profit_achieved = (self.rules['profit_target'].current_value >= 
                          self.rules['profit_target'].limit_value)
        
        # Minimum trading days met
        min_days_met = (self.rules['min_trading_days'].current_value >= 
                       self.rules['min_trading_days'].limit_value)
        
        # No critical violations
        no_critical_violations = not any(
            rule.is_violated for name, rule in self.rules.items() 
            if name in ['max_daily_loss', 'max_total_loss']
        )
        
        return profit_achieved and min_days_met and no_critical_violations
    
    def _rule_status(self, rule: PropFirmRule) -> Dict:
        """Get detailed rule status."""
        if rule.name == 'profit_target':
            progress = (rule.current_value / rule.limit_value * 100) if rule.limit_value > 0 else 0
            status = "ACHIEVED" if progress >= 100 else "IN_PROGRESS"
        elif rule.name in ['min_trading_days']:
            progress = (rule.current_value / rule.limit_value * 100) if rule.limit_value > 0 else 0
            status = "MET" if progress >= 100 else "IN_PROGRESS"
        else:
            status = "VIOLATED" if rule.is_violated else "OK"
            progress = (rule.current_value / rule.limit_value * 100) if rule.limit_value > 0 else 0
        
        return {
            'status': status,
            'current_value': rule.current_value,
            'limit_value': rule.limit_value,
            'progress_pct': progress,
            'violation_count': rule.violation_count,
            'description': rule.description
        }
    
    def get_risk_metrics(self) -> Dict:
        """Calculate risk metrics for prop firm evaluation."""
        if not self.daily_stats:
            return {}
        
        daily_returns = [stats['return_pct'] for stats in self.daily_stats.values()]
        daily_pnls = [stats['pnl'] for stats in self.daily_stats.values()]
        
        # Calculate metrics
        total_return = sum(daily_returns)
        avg_daily_return = np.mean(daily_returns) if daily_returns else 0
        volatility = np.std(daily_returns) if len(daily_returns) > 1 else 0
        
        # Sharpe ratio (simplified)
        sharpe_ratio = avg_daily_return / volatility if volatility > 0 else 0
        
        # Maximum consecutive losses
        max_consecutive_losses = self._calculate_max_consecutive_losses(daily_pnls)
        
        # Win rate
        winning_days = len([r for r in daily_returns if r > 0])
        win_rate = (winning_days / len(daily_returns) * 100) if daily_returns else 0
        
        # Profit factor
        gross_profit = sum([pnl for pnl in daily_pnls if pnl > 0])
        gross_loss = abs(sum([pnl for pnl in daily_pnls if pnl < 0]))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        
        return {
            'total_return_pct': total_return,
            'avg_daily_return_pct': avg_daily_return,
            'volatility': volatility,
            'sharpe_ratio': sharpe_ratio,
            'max_consecutive_losses': max_consecutive_losses,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'trading_days': len([d for d in self.daily_stats.values() if d['trades_count'] > 0]),
            'total_days': len(self.daily_stats)
        }
    
    def _calculate_max_consecutive_losses(self, daily_pnls: List[float]) -> int:
        """Calculate maximum consecutive losing days."""
        max_consecutive = 0
        current_consecutive = 0
        
        for pnl in daily_pnls:
            if pnl < 0:
                current_consecutive += 1
                max_consecutive = max(max_consecutive, current_consecutive)
            else:
                current_consecutive = 0
                
        return max_consecutive
    
    def generate_report(self) -> Dict:
        """Generate comprehensive prop firm challenge report."""
        status = self.get_challenge_status()
        risk_metrics = self.get_risk_metrics()
        
        # Performance summary
        current_balance = list(self.daily_stats.values())[-1]['balance'] if self.daily_stats else self.challenge.account_size
        total_profit = current_balance - self.challenge.account_size
        
        report = {
            'challenge_info': {
                'firm': self.challenge.firm_type.value,
                'account_size': self.challenge.account_size,
                'profit_target': self.challenge.profit_target,
                'max_daily_loss': self.challenge.max_daily_loss,
                'max_total_loss': self.challenge.max_total_loss
            },
            'performance': {
                'current_balance': current_balance,
                'total_profit': total_profit,
                'total_profit_pct': (total_profit / self.challenge.account_size * 100),
                'target_progress': status['profit_target_progress']
            },
            'status': status,
            'risk_metrics': risk_metrics,
            'recommendations': self._generate_recommendations(status, risk_metrics)
        }
        
        return report
    
    def _generate_recommendations(self, status: Dict, risk_metrics: Dict) -> List[str]:
        """Generate trading recommendations based on current status."""
        recommendations = []
        
        # Profit target recommendations
        if status['profit_target_progress'] < 50:
            recommendations.append("Focus on consistent profitable trades to reach profit target")
        elif status['profit_target_progress'] > 80:
            recommendations.append("Close to profit target - consider risk management")
        
        # Risk management recommendations
        if any(rule['status'] == 'VIOLATED' for rule in status['rules_status'].values()):
            recommendations.append("CRITICAL: Rule violations detected - review risk management")
        
        # Trading frequency recommendations
        if status['days_traded'] < self.challenge.min_trading_days * 0.5:
            recommendations.append("Increase trading frequency to meet minimum trading days")
        
        # Consistency recommendations
        if risk_metrics.get('volatility', 0) > 5:
            recommendations.append("High volatility detected - focus on consistent returns")
        
        # Win rate recommendations
        if risk_metrics.get('win_rate', 0) < 50:
            recommendations.append("Improve win rate through better entry/exit timing")
        
        return recommendations

# Predefined prop firm challenges
PROP_FIRM_CHALLENGES = {
    'FTMO_10K': PropFirmChallenge(
        firm_type=PropFirmType.FTMO,
        account_size=10000,
        profit_target=10.0,
        max_daily_loss=5.0,
        max_total_loss=10.0,
        min_trading_days=4,
        max_trading_days=30,
        consistency_rule=True
    ),
    'FTMO_25K': PropFirmChallenge(
        firm_type=PropFirmType.FTMO,
        account_size=25000,
        profit_target=10.0,
        max_daily_loss=5.0,
        max_total_loss=10.0,
        min_trading_days=4,
        max_trading_days=30,
        consistency_rule=True
    ),
    'FTMO_50K': PropFirmChallenge(
        firm_type=PropFirmType.FTMO,
        account_size=50000,
        profit_target=10.0,
        max_daily_loss=5.0,
        max_total_loss=10.0,
        min_trading_days=4,
        max_trading_days=30,
        consistency_rule=True
    ),
    'FTMO_100K': PropFirmChallenge(
        firm_type=PropFirmType.FTMO,
        account_size=100000,
        profit_target=10.0,
        max_daily_loss=5.0,
        max_total_loss=10.0,
        min_trading_days=4,
        max_trading_days=30,
        consistency_rule=True
    ),
    'MFF_25K': PropFirmChallenge(
        firm_type=PropFirmType.MFF,
        account_size=25000,
        profit_target=8.0,
        max_daily_loss=4.0,
        max_total_loss=8.0,
        min_trading_days=5,
        max_trading_days=30,
        consistency_rule=False
    )
}

def get_prop_firm_challenge(challenge_name: str) -> PropFirmChallenge:
    """Get predefined prop firm challenge."""
    if challenge_name not in PROP_FIRM_CHALLENGES:
        raise ValueError(f"Unknown challenge: {challenge_name}. Available: {list(PROP_FIRM_CHALLENGES.keys())}")
    
    return PROP_FIRM_CHALLENGES[challenge_name]
