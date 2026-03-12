from pydantic import BaseModel
from typing import List, Dict, Any, Optional

# LEGACY MODELS (Keep for compatibility)
class AnalysisResponse(BaseModel):
    data_overview: str
    insights: List[str]
    risks_opportunities: str
    recommendations: List[str]
    assumptions: str
    charts: List[Dict[str, str]]
    raw_metrics: Dict[str, Any]

class ChatRequest(BaseModel):
    message: str
    analysis_context: Optional[Dict[str, Any]] = {}
    session_id: Optional[str] = None # Added session support

class ChatResponse(BaseModel):
    data_coverage: Optional[str] = "PARTIAL"
    observations: Optional[List[str]] = []
    conclusions: Optional[List[str]] = []
    cannot_conclude: Optional[List[str]] = []
    risks_opportunities: Optional[List[str]] = []
    recommended_next_data: Optional[List[str]] = []
    response_type: str
    chart_spec: Optional[Dict[str, Any]] = None
    suggested_questions: Optional[List[str]] = None
    message: Optional[str] = None
    confidence: Optional[str] = "MEDIUM"

class AnalyzeResponse(BaseModel):
    session_id: str
    top_kpis: List[Dict[str, Any]]
    data_gaps: List[str]
    bi_analytics: Optional[Dict[str, Any]] = {}
    dashboard: Optional[Dict[str, Any]] = {}
