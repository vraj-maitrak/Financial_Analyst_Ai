"""
Session Analysis Manager
Stores the single source of truth for uploaded data analysis
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
import json

class SessionAnalysis:
    """
    Single source of truth for analysis session
    Stores all computed metrics, profiling, and user interactions
    """
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.created_at = datetime.now().isoformat()
        self.files = []
        self.parsed_data = {}  # Store raw parsed data for query engine
        self.column_profiles = {}
        self.computed_metrics = {}
        self.top_kpis = []
        self.signals = {
            "strongest_trends": [],
            "highest_volatility": [],
            "top_increases": [],
            "top_decreases": [],
            "correlations": []
        }
        self.chatbot_history = []
        self.data_gaps = []
    
    def set_parsed_data(self, parsed_data: Dict[str, Any]):
        """Store parsed data for query engine"""
        self.parsed_data = parsed_data
        
    def add_file(self, filename: str, row_count: int, columns: List[str]):
        """Register an uploaded file"""
        self.files.append({
            "filename": filename,
            "row_count": row_count,
            "columns": columns,
            "uploaded_at": datetime.now().isoformat()
        })
    
    def set_column_profile(self, filename: str, column: str, profile: Dict[str, Any]):
        """Store column profiling results"""
        if filename not in self.column_profiles:
            self.column_profiles[filename] = {}
        self.column_profiles[filename][column] = profile
    
    def set_computed_metrics(self, metrics: Dict[str, Any]):
        """Store computed metrics"""
        self.computed_metrics = metrics
    
    def set_top_kpis(self, kpis: List[Dict[str, Any]]):
        """Store top 3 KPIs"""
        self.top_kpis = kpis
    
    def set_signals(self, signals: Dict[str, List]):
        """Store strongest data signals"""
        self.signals = signals
    

    def add_chatbot_interaction(self, user_message: str, bot_response: Dict[str, Any]):
        """Track chatbot conversation with enriched memory context."""
        # Extract last topic + result for follow-up resolution
        query_type = ""
        last_value = None
        last_metric = None
        last_entities: Dict[str, Any] = {}

        if isinstance(bot_response, dict):
            qr = bot_response.get("query_result") or {}
            if isinstance(qr, dict):
                query_type = qr.get("query_type", "")
                data = qr.get("data") or {}
                if isinstance(data, dict):
                    last_value  = data.get("value") or data.get("total") or data.get("aggregate")
                    last_metric = data.get("metric") or data.get("column")
                    last_entities = {
                        k: v for k, v in data.items()
                        if k not in ("value", "total", "aggregate", "metric", "column")
                        and not isinstance(v, (list, dict))
                    }

        self.chatbot_history.append({
            "timestamp": datetime.now().isoformat(),
            "user": user_message,
            "assistant": bot_response,
            # Memory fields
            "query_type":    query_type,
            "last_value":    last_value,
            "last_metric":   last_metric,
            "last_entities": last_entities,
        })

    # ── Memory helpers ──

    def get_last_topic(self) -> Optional[str]:
        """Return the query type from the most recent successful turn."""
        for turn in reversed(self.chatbot_history):
            if turn.get("query_type"):
                return turn["query_type"]
        return None

    def get_last_metric(self) -> Optional[str]:
        """Return the metric name discussed most recently."""
        for turn in reversed(self.chatbot_history):
            if turn.get("last_metric"):
                return str(turn["last_metric"])
        return None

    def get_last_value(self) -> Optional[float]:
        """Return the numerical result from the most recent answer."""
        for turn in reversed(self.chatbot_history):
            if turn.get("last_value") is not None:
                try:
                    return float(turn["last_value"])
                except (TypeError, ValueError):
                    pass
        return None

    def get_recent_entities(self, n: int = 3) -> Dict[str, Any]:
        """Collect named entities (group, region, product…) from last n turns."""
        entities: Dict[str, Any] = {}
        for turn in reversed(self.chatbot_history[-n:]):
            entities.update(turn.get("last_entities", {}))
        return entities

    def get_recent_questions(self, n: int = 5) -> List[str]:
        """Return the last n user questions."""
        return [h["user"] for h in self.chatbot_history[-n:]]

    def get_context_for_chatbot(self) -> Dict[str, Any]:
        """Get relevant context for chatbot — includes rich memory."""
        all_metrics = []
        for filename, file_metrics in self.computed_metrics.get('summary_statistics', {}).items():
            for metric in file_metrics.keys():
                if metric != 'inferred_type':
                    all_metrics.append(metric)

        return {
            "available_metrics":  list(set(all_metrics)),
            "files_uploaded":     [{"filename": f["filename"], "columns": f["columns"]} for f in self.files],
            "recent_questions":   self.get_recent_questions(),
            "top_kpis":           self.top_kpis,
            "data_gaps":          self.data_gaps,
            # ── Chat memory ──
            "last_topic":         self.get_last_topic(),
            "last_metric":        self.get_last_metric(),
            "last_value":         self.get_last_value(),
            "recent_entities":    self.get_recent_entities(),
            "turn_count":         len(self.chatbot_history),
        }

    def set_data_gaps(self, gaps: List[str]):
        """Store detected data gaps."""
        self.data_gaps = gaps

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "session_id":      self.session_id,
            "created_at":      self.created_at,
            "files":           self.files,
            "parsed_data":     self.parsed_data,
            "column_profiles": self.column_profiles,
            "computed_metrics": self.computed_metrics,
            "top_kpis":        self.top_kpis,
            "signals":         self.signals,
            "chatbot_history": self.chatbot_history,
            "data_gaps":       self.data_gaps,
        }


# Global session store (in production, use Redis or database)
_sessions: Dict[str, SessionAnalysis] = {}

def create_session(session_id: str) -> SessionAnalysis:
    """Create a new analysis session"""
    session = SessionAnalysis(session_id)
    _sessions[session_id] = session
    return session

def get_session(session_id: str) -> Optional[SessionAnalysis]:
    """Retrieve an existing session"""
    return _sessions.get(session_id)

def delete_session(session_id: str):
    """Delete a session"""
    if session_id in _sessions:
        del _sessions[session_id]
