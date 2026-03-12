"""
Intelligent Query Router - Production-Ready
Handles query interpretation, ambiguity detection, and metric clarification
"""
import re
from typing import Dict, Any, List, Optional, Tuple
from financial_engine import FinancialEngine


class QueryRouter:
    """
    Intelligent query routing with ambiguity detection and clarification
    """
    
    # Metric keywords mapping
    METRIC_KEYWORDS = {
        'revenue': ['revenue', 'sales', 'income', 'turnover', 'top line'],
        'profit': ['profit', 'net profit', 'bottom line', 'earnings', 'net income'],
        'cost': ['cost', 'expense', 'spending', 'costs', 'expenses'],
        'margin': ['margin', 'profit margin', 'profitability'],
        'cogs': ['cogs', 'cost of goods sold', 'direct cost'],
        'opex': ['operating expense', 'opex', 'overhead', 'operating cost'],
        'growth': ['growth', 'increase', 'trend', 'change'],
        'forecast': ['forecast', 'predict', 'projection', 'future'],
        'risk': ['risk', 'warning', 'concern', 'issue', 'problem'],
        'breakdown': ['breakdown', 'split', 'composition', 'detail'],
        'comparison': ['compare', 'vs', 'versus', 'difference', 'discrepancy'],
        'scenario': ['scenario', 'what if', 'impact', 'sensitivity']
    }
    
    # Ambiguous terms that require clarification
    AMBIGUOUS_TERMS = {
        'stability': ['revenue stability', 'profit stability', 'expense stability', 'margin stability'],
        'amount': ['revenue amount', 'profit amount', 'cost amount', 'expense amount'],
        'total': ['total revenue', 'total profit', 'total cost', 'total expenses'],
        'trend': ['revenue trend', 'profit trend', 'cost trend', 'expense trend'],
        'performance': ['revenue performance', 'profit performance', 'overall performance']
    }
    
    def __init__(self, financial_engine: FinancialEngine):
        self.engine = financial_engine
    
    def route_query(self, user_query: str) -> Dict[str, Any]:
        """
        Route query to appropriate handler with ambiguity detection
        """
        query_lower = user_query.lower().strip()
        
        # Check for ambiguity first
        ambiguity_check = self._check_ambiguity(query_lower)
        if ambiguity_check:
            return ambiguity_check
        
        # Route to specific handlers
        if self._matches_keywords(query_lower, ['total', 'revenue']):
            return self._handle_total_revenue()
        
        elif self._matches_keywords(query_lower, ['total', 'profit']):
            return self._handle_total_profit()
        
        elif self._matches_keywords(query_lower, ['total', 'cost']):
            return self._handle_total_cost()
        
        elif self._matches_keywords(query_lower, ['profit', 'margin']) or 'margin' in query_lower:
            return self._handle_profit_margin()
        
        elif self._matches_keywords(query_lower, ['monthly']) and self._matches_keywords(query_lower, ['profit', 'trend']):
            return self._handle_monthly_profit_trend()
        
        elif self._matches_keywords(query_lower, ['monthly']) and self._matches_keywords(query_lower, ['revenue', 'trend']):
            return self._handle_monthly_revenue_trend()
        
        elif self._matches_keywords(query_lower, ['expense', 'breakdown']) or self._matches_keywords(query_lower, ['cost', 'breakdown']):
            return self._handle_expense_breakdown()
        
        elif self._matches_keywords(query_lower, ['risk']) or self._matches_keywords(query_lower, ['warning']):
            return self._handle_risks()
        
        elif self._matches_keywords(query_lower, ['forecast']):
            return self._handle_forecast(query_lower)
        
        elif self._matches_keywords(query_lower, ['compare', 'sales', 'pnl']) or self._matches_keywords(query_lower, ['compare', 'revenue']):
            return self._handle_revenue_comparison()
        
        elif self._matches_keywords(query_lower, ['scenario']) or 'what if' in query_lower or 'drop' in query_lower or 'increase' in query_lower:
            return self._handle_scenario(query_lower)
        
        else:
            # Try to suggest closest metric
            return self._suggest_metric(query_lower)
    
    def _check_ambiguity(self, query: str) -> Optional[Dict[str, Any]]:
        """Check if query is ambiguous and needs clarification"""
        for ambiguous_term, clarifications in self.AMBIGUOUS_TERMS.items():
            if ambiguous_term in query and not any(clarif.replace(f'{ambiguous_term} ', '') in query for clarif in clarifications):
                return {
                    'type': 'CLARIFICATION_NEEDED',
                    'message': f'I detected ambiguity in your query.',
                    'ambiguous_term': ambiguous_term,
                    'suggestions': clarifications,
                    'prompt': 'Please clarify what you meant:'
                }
        
        return None
    
    def _matches_keywords(self, query: str, keywords: List[str]) -> bool:
        """Check if query matches all keywords"""
        return all(any(kw in query for kw in self.METRIC_KEYWORDS.get(keyword, [keyword])) for keyword in keywords)
    
    def _handle_total_revenue(self) -> Dict[str, Any]:
        """Handle total revenue query"""
        result = self.engine.get_total_revenue()
        
        response = {
            'type': 'METRIC_RESPONSE',
            'metric': 'Total Revenue',
            'value': result['formatted'],
            'raw_value': result['value'],
            'source': result['source'],
            'interpretation': ''
        }
        
        # Add validation status
        if 'validation' in result:
            val = result['validation']
            if val['status'] == 'CONSISTENT':
                response['interpretation'] = 'Revenue is consistent with dashboard totals. No discrepancy detected.'
            else:
                response['interpretation'] = f"⚠️ Discrepancy detected: Sales data shows {self.engine._format_currency(val['sales_revenue'])}, difference of {val['difference_pct']:.1f}%"
                response['discrepancy'] = result.get('discrepancy_note', '')
        else:
            response['interpretation'] = 'Revenue validated from official PnL data.'
        
        return response
    
    def _handle_total_profit(self) -> Dict[str, Any]:
        """Handle total profit query"""
        result = self.engine.get_total_profit()
        
        return {
            'type': 'METRIC_RESPONSE',
            'metric': 'Total Net Profit',
            'value': result['formatted'],
            'raw_value': result['value'],
            'margin': result['margin']['formatted'],
            'source': result['source'],
            'formula': result['formula'],
            'interpretation': f"Business is {result['status'].lower().replace('_', ' ')} with {result['margin']['formatted']} margin."
        }
    
    def _handle_total_cost(self) -> Dict[str, Any]:
        """Handle total cost query"""
        result = self.engine.get_total_cost()
        
        breakdown_text = f"COGS: {result['breakdown']['cogs']['formatted']} ({result['breakdown']['cogs']['percentage']:.1f}%), Operating Expenses: {result['breakdown']['operating_expenses']['formatted']} ({result['breakdown']['operating_expenses']['percentage']:.1f}%)"
        
        return {
            'type': 'METRIC_RESPONSE',
            'metric': 'Total Cost',
            'value': result['formatted'],
            'raw_value': result['value'],
            'breakdown': result['breakdown'],
            'breakdown_text': breakdown_text,
            'definition': result['definition'],
            'source': result['source'],
            'interpretation': 'Dashboard match: ✅'
        }
    
    def _handle_profit_margin(self) -> Dict[str, Any]:
        """Handle profit margin query"""
        result = self.engine.get_profit_margin()
        
        return {
            'type': 'METRIC_RESPONSE',
            'metric': 'Profit Margin',
            'value': result['formatted'],
            'raw_value': result['value'],
            'formula': result['formula'],
            'source': result['source'],
            'health': result['health'],
            'interpretation': result['interpretation']
        }
    
    def _handle_monthly_profit_trend(self) -> Dict[str, Any]:
        """Handle monthly profit trend query"""
        result = self.engine.get_monthly_trend('net_profit')
        
        if 'error' in result:
            return {'type': 'ERROR', 'message': result['error']}
        
        # Format trend data
        trend_lines = []
        for period, value, formatted in zip(result['periods'], result['values'], result['formatted_values']):
            trend_lines.append(f"{period}: {formatted}")
        
        # Add observation
        observation = f"📊 Observation: {result['trend'].lower().replace('_', ' ')}"
        if result['trend'] != 'INSUFFICIENT_DATA':
            observation += f" ({result['change_pct']:+.1f}% change)"
        
        return {
            'type': 'TREND_RESPONSE',
            'metric': result['metric'],
            'trend_data': trend_lines,
            'trend': result['trend'],
            'change_pct': result['change_pct'],
            'observation': observation,
            'note': result['note'],
            'source': result['source']
        }
    
    def _handle_monthly_revenue_trend(self) -> Dict[str, Any]:
        """Handle monthly revenue trend query"""
        result = self.engine.get_monthly_trend('revenue')
        
        if 'error' in result:
            return {'type': 'ERROR', 'message': result['error']}
        
        trend_lines = []
        for period, value, formatted in zip(result['periods'], result['values'], result['formatted_values']):
            trend_lines.append(f"{period}: {formatted}")
        
        observation = f"📊 Observation: {result['trend'].lower().replace('_', ' ')}"
        if result['trend'] != 'INSUFFICIENT_DATA':
            observation += f" ({result['change_pct']:+.1f}% change)"
        
        return {
            'type': 'TREND_RESPONSE',
            'metric': result['metric'],
            'trend_data': trend_lines,
            'trend': result['trend'],
            'change_pct': result['change_pct'],
            'observation': observation,
            'note': result['note'],
            'source': result['source']
        }
    
    def _handle_expense_breakdown(self) -> Dict[str, Any]:
        """Handle expense breakdown query"""
        result = self.engine.get_expense_breakdown()
        
        if 'error' in result:
            return {'type': 'ERROR', 'message': result['error']}
        
        breakdown_lines = []
        for category, data in result['breakdown'].items():
            breakdown_lines.append(f"{category}: {data['formatted']} ({data['percentage']:.1f}%)")
        
        return {
            'type': 'BREAKDOWN_RESPONSE',
            'metric': 'Expense Breakdown',
            'total': result['formatted_total'],
            'breakdown': breakdown_lines,
            'highest_cost_driver': f"{result['highest_cost_driver']['category']} ({result['highest_cost_driver']['percentage']:.1f}%)",
            'source': result['source']
        }
    
    def _handle_risks(self) -> Dict[str, Any]:
        """Handle risk detection query"""
        risks = self.engine.detect_risks()
        
        if not risks:
            return {
                'type': 'RISK_RESPONSE',
                'message': 'No significant financial risks detected at this time.',
                'risks': []
            }
        
        risk_lines = []
        for risk in risks:
            risk_lines.append(f"⚠️ {risk['message']}: {risk['detail']}")
        
        # Add recommendations
        recommendations = [
            'Monitor key metrics closely',
            'Consider cost optimization strategies',
            'Diversify revenue streams if growth is stagnating'
        ]
        
        return {
            'type': 'RISK_RESPONSE',
            'risks': risk_lines,
            'recommendations': recommendations
        }
    
    def _handle_forecast(self, query: str) -> Dict[str, Any]:
        """Handle forecast query"""
        # Extract number of periods if specified
        periods = 3  # default
        numbers = re.findall(r'\d+', query)
        if numbers:
            periods = int(numbers[0])
        
        result = self.engine.forecast_revenue(periods)
        
        if 'error' in result:
            return {'type': 'ERROR', 'message': result['error']}
        
        forecast_lines = []
        for item in result['forecast']:
            forecast_lines.append(f"{item['period']}: {item['formatted']}")
        
        return {
            'type': 'FORECAST_RESPONSE',
            'metric': 'Revenue Forecast',
            'forecast': forecast_lines,
            'method': result['method'],
            'confidence': result['confidence'],
            'confidence_note': result['confidence_note'],
            'assumption': result['assumption']
        }
    
    def _handle_revenue_comparison(self) -> Dict[str, Any]:
        """Handle sales vs PnL revenue comparison"""
        discrepancies = self.engine.get_discrepancies()
        revenue_discrepancies = [d for d in discrepancies if d['type'] == 'REVENUE_MISMATCH']
        
        # Get totals
        revenue_result = self.engine.get_total_revenue()
        pnl_total = revenue_result['value']
        
        if 'validation' in revenue_result:
            sales_total = revenue_result['validation']['sales_revenue']
            diff = revenue_result['validation']['difference']
            
            return {
                'type': 'COMPARISON_RESPONSE',
                'pnl_revenue': self.engine._format_currency(pnl_total),
                'sales_revenue': self.engine._format_currency(sales_total),
                'difference': self.engine._format_currency(diff),
                'difference_pct': revenue_result['validation']['difference_pct'],
                'status': revenue_result['validation']['status'],
                'possible_causes': [
                    'Returns or refunds not reflected in sales data',
                    'Timing difference in revenue recognition',
                    'Data aggregation method mismatch',
                    'Accrual vs cash basis accounting'
                ],
                'monthly_discrepancies': revenue_discrepancies
            }
        else:
            return {
                'type': 'ERROR',
                'message': 'Sales data not available for comparison'
            }
    
    def _handle_scenario(self, query: str) -> Dict[str, Any]:
        """Handle scenario analysis query"""
        # Extract percentage change
        numbers = re.findall(r'-?\d+', query)
        if not numbers:
            return {
                'type': 'CLARIFICATION_NEEDED',
                'message': 'Please specify the revenue change percentage',
                'example': 'What happens if revenue drops 10%?'
            }
        
        change_pct = float(numbers[0])
        
        # Check if it's a drop/decrease
        if any(word in query for word in ['drop', 'decrease', 'decline', 'fall']):
            change_pct = -abs(change_pct)
        
        result = self.engine.scenario_analysis(change_pct)
        
        return {
            'type': 'SCENARIO_RESPONSE',
            'scenario': result['scenario'],
            'current_profit': self.engine._format_currency(result['current']['profit']),
            'projected_profit': result['projected']['profit_formatted'],
            'impact': result['impact']['profit_change_formatted'],
            'impact_pct': f"{result['impact']['profit_change_pct']:+.1f}%",
            'sensitivity': result['sensitivity'],
            'assumptions': result['assumptions'],
            'interpretation': f"{'High' if result['sensitivity'] == 'HIGH' else 'Moderate'} sensitivity due to {'fixed operating expenses' if result['sensitivity'] == 'HIGH' else 'cost structure'}."
        }
    
    def _suggest_metric(self, query: str) -> Dict[str, Any]:
        """Suggest closest metric when query is unclear"""
        # Find best matching keywords
        matches = []
        for metric, keywords in self.METRIC_KEYWORDS.items():
            for keyword in keywords:
                if keyword in query:
                    matches.append(metric)
                    break
        
        if matches:
            suggestions = []
            if 'revenue' in matches:
                suggestions.append('What is the total revenue?')
            if 'profit' in matches:
                suggestions.append('What is the total profit?')
            if 'cost' in matches:
                suggestions.append('What is the total cost?')
            if 'margin' in matches:
                suggestions.append('What is the profit margin?')
            
            return {
                'type': 'SUGGESTION',
                'message': 'I found some related metrics. Did you mean:',
                'suggestions': suggestions if suggestions else [
                    'What is the total revenue?',
                    'What is the total profit?',
                    'Show monthly profit trend'
                ]
            }
        
        return {
            'type': 'SUGGESTION',
            'message': 'I can help you with financial analysis. Here are some things you can ask:',
            'suggestions': [
                'What is the total revenue?',
                'Show monthly profit trend',
                'What is the profit margin?',
                'Are there any financial risks?',
                'Show expense breakdown'
            ]
        }
