"""
Response Formatter - Production-Ready
Formats all responses in clean, professional financial analyst style
"""
from typing import Dict, Any, List


class ResponseFormatter:
    """
    Formats query results into clean, structured responses
    Matches the expected output format from requirements
    """
    
    @staticmethod
    def format_response(query_result: Dict[str, Any]) -> str:
        """
        Format query result into professional response
        """
        response_type = query_result.get('type', 'UNKNOWN')
        
        if response_type == 'METRIC_RESPONSE':
            return ResponseFormatter._format_metric_response(query_result)
        
        elif response_type == 'TREND_RESPONSE':
            return ResponseFormatter._format_trend_response(query_result)
        
        elif response_type == 'BREAKDOWN_RESPONSE':
            return ResponseFormatter._format_breakdown_response(query_result)
        
        elif response_type == 'RISK_RESPONSE':
            return ResponseFormatter._format_risk_response(query_result)
        
        elif response_type == 'FORECAST_RESPONSE':
            return ResponseFormatter._format_forecast_response(query_result)
        
        elif response_type == 'COMPARISON_RESPONSE':
            return ResponseFormatter._format_comparison_response(query_result)
        
        elif response_type == 'SCENARIO_RESPONSE':
            return ResponseFormatter._format_scenario_response(query_result)
        
        elif response_type == 'CLARIFICATION_NEEDED':
            return ResponseFormatter._format_clarification(query_result)
        
        elif response_type == 'SUGGESTION':
            return ResponseFormatter._format_suggestion(query_result)
        
        elif response_type == 'ERROR':
            return ResponseFormatter._format_error(query_result)
        
        else:
            return "I apologize, but I couldn't process that query. Please try rephrasing."
    
    @staticmethod
    def _format_metric_response(result: Dict[str, Any]) -> str:
        """Format simple metric response"""
        lines = []
        
        # Main metric
        lines.append(f"**{result['metric']}: {result['value']}**")
        
        # Source
        lines.append(f"Source: {result['source']}")
        
        # Additional details
        if 'formula' in result:
            lines.append(f"Formula: {result['formula']}")
        
        if 'margin' in result:
            lines.append(f"Margin: {result['margin']}")
        
        if 'breakdown_text' in result:
            lines.append(f"\n{result['breakdown_text']}")
        
        if 'definition' in result:
            lines.append(f"\n{result['definition']}")
        
        # Interpretation
        if result.get('interpretation'):
            lines.append(f"\n{result['interpretation']}")
        
        # Discrepancy if any
        if result.get('discrepancy'):
            lines.append(f"\n{result['discrepancy']}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_trend_response(result: Dict[str, Any]) -> str:
        """Format trend response"""
        lines = []
        
        lines.append(f"**{result['metric']} Trend**\n")
        
        # Trend data
        for trend_line in result['trend_data']:
            lines.append(trend_line)
        
        # Observation
        lines.append(f"\n{result['observation']}")
        
        # Note
        if result.get('note'):
            lines.append(f"\nNote: {result['note']}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_breakdown_response(result: Dict[str, Any]) -> str:
        """Format breakdown response"""
        lines = []
        
        lines.append(f"**{result['metric']}**\n")
        lines.append(f"Total: {result['total']}\n")
        
        for breakdown_line in result['breakdown']:
            lines.append(breakdown_line)
        
        lines.append(f"\n**Highest Cost Driver:** {result['highest_cost_driver']}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_risk_response(result: Dict[str, Any]) -> str:
        """Format risk response"""
        lines = []
        
        if not result.get('risks'):
            return result.get('message', 'No risks detected.')
        
        lines.append("**⚠️ Risk Indicators:**\n")
        
        for risk in result['risks']:
            lines.append(risk)
        
        if result.get('recommendations'):
            lines.append("\n**Recommendations:**\n")
            for rec in result['recommendations']:
                lines.append(f"• {rec}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_forecast_response(result: Dict[str, Any]) -> str:
        """Format forecast response"""
        lines = []
        
        lines.append(f"**📈 {result['metric']}**\n")
        
        for forecast_line in result['forecast']:
            lines.append(forecast_line)
        
        lines.append(f"\n**Method:** {result['method']}")
        lines.append(f"**Confidence:** {result['confidence']}")
        
        if result.get('confidence_note'):
            lines.append(f"Note: {result['confidence_note']}")
        
        if result.get('assumption'):
            lines.append(f"\nAssumption: {result['assumption']}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_comparison_response(result: Dict[str, Any]) -> str:
        """Format comparison response"""
        lines = []
        
        lines.append("**Revenue Comparison: Sales vs PnL**\n")
        lines.append(f"Sales Revenue: {result['sales_revenue']}")
        lines.append(f"PnL Revenue: {result['pnl_revenue']}")
        
        lines.append(f"\n**🔎 Difference Detected:** {result['difference']} ({result['difference_pct']:.1f}%)")
        
        lines.append("\n**Possible Causes:**")
        for cause in result['possible_causes']:
            lines.append(f"• {cause}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_scenario_response(result: Dict[str, Any]) -> str:
        """Format scenario analysis response"""
        lines = []
        
        lines.append(f"**Scenario: {result['scenario']}**\n")
        
        lines.append(f"Current Profit: {result['current_profit']}")
        lines.append(f"Projected Profit: {result['projected_profit']}")
        lines.append(f"Impact: {result['impact']} ({result['impact_pct']})")
        
        lines.append(f"\n{result['interpretation']}")
        
        if result.get('assumptions'):
            lines.append("\n**Assumptions:**")
            for assumption in result['assumptions']:
                lines.append(f"• {assumption}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_clarification(result: Dict[str, Any]) -> str:
        """Format clarification request"""
        lines = []
        
        lines.append(result['message'])
        
        if result.get('prompt'):
            lines.append(f"\n{result['prompt']}")
        
        if result.get('suggestions'):
            for suggestion in result['suggestions']:
                lines.append(f"• {suggestion}")
        
        if result.get('example'):
            lines.append(f"\nExample: {result['example']}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_suggestion(result: Dict[str, Any]) -> str:
        """Format suggestion response"""
        lines = []
        
        lines.append(result['message'])
        
        if result.get('suggestions'):
            lines.append("")
            for suggestion in result['suggestions']:
                lines.append(f"• {suggestion}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_error(result: Dict[str, Any]) -> str:
        """Format error response"""
        return f"⚠️ {result.get('message', 'An error occurred')}"
    
    @staticmethod
    def format_for_chatbot(query_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format response for chatbot API (structured format)
        """
        formatted_message = ResponseFormatter.format_response(query_result)
        
        return {
            'message': formatted_message,
            'response_type': query_result.get('type', 'TEXT'),
            'confidence': 'HIGH',
            'suggested_questions': [
                'What is the total revenue?',
                'Show monthly profit trend',
                'What is the profit margin?'
            ]
        }
