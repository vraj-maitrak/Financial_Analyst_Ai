from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from typing import List, Dict, Any, Optional
import os
import tempfile
import uuid
from pathlib import Path
import io

from file_loader import load_files

from metrics import compute_metrics

from session_manager import create_session, get_session, SessionAnalysis
from auto_analysis import (
    profile_column, 
    detect_strongest_signals, 
    detect_data_gaps, 
    compute_top_kpis
)
from llm_pipeline import (
    generate_comprehensive_dashboard, 
    chat_with_assistant
)
from pydantic import BaseModel
from models import (
    AnalyzeResponse,
    ChatRequest, 
    ChatResponse
)
from utils import format_currency, sanitize_for_json
from rag_engine import get_or_create_rag, delete_rag

app = FastAPI(title="Financial Analyst AI Agent")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Financial Analyst AI Agent Backend is running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze_files(files: List[UploadFile] = File(...)):
    """
    POST-UPLOAD AUTO ANALYSIS (MANDATORY)
    1. Upload files
    2. Deep profiling & signal detection

    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")
    
    temp_dir = tempfile.mkdtemp()
    temp_files = []
    
    try:
        # Create a unique session
        session_id = str(uuid.uuid4())
        session = create_session(session_id)
        
        # Save uploaded files temporarily
        for file in files:
            temp_path = os.path.join(temp_dir, file.filename)
            with open(temp_path, "wb") as f:
                content = await file.read()
                f.write(content)
            temp_files.append(temp_path)
            
        # Step 1: Load and parse files
        parsed_data = load_files(temp_files)
        if not parsed_data:
            raise HTTPException(status_code=400, detail="Could not parse any files")
        
        # Store parsed data in session for query engine
        session.set_parsed_data(parsed_data)

        # RAG: Build per-session document index asynchronously
        try:
            rag = get_or_create_rag(session_id)
            n_chunks = rag.ingest_parsed_data(parsed_data)
            print(f"  ✅ RAG: Indexed {n_chunks} chunks for session {session_id[:8]}")
        except Exception as rag_err:
            print(f"  ⚠️ RAG ingestion failed (non-critical): {rag_err}")
        
        # Step 2: Deep Profiling & Session Setup
        for filename, file_info in parsed_data.items():
            if file_info['type'] == 'tabular':
                df = file_info['data']
                session.add_file(filename, len(df), df.columns.tolist())
                for col in df.columns:
                    profile = profile_column(df[col], col)
                    session.set_column_profile(filename, col, profile)
        
        # Extract direct DataFrames for logic that expects them
        tabular_data = {k: v['data'] for k, v in parsed_data.items() if v['type'] == 'tabular'}
        
        # Step 3: Compute Metrics & Signals
        metrics = compute_metrics(parsed_data) # Assuming compute_metrics handles the wrapper
        session.set_computed_metrics(metrics)
        
        # DEBUG: Verify metrics were computed correctly
        print("=" * 60)
        print("ANALYZE ENDPOINT - METRICS DEBUG")
        print("=" * 60)
        print(f"Metrics keys: {list(metrics.keys())}")
        if "financial_metrics" in metrics:
            fm = metrics["financial_metrics"]
            print(f"✓ financial_metrics present:")
            print(f"  - has_financials: {fm.get('has_financials')}")
            print(f"  - total_revenue: {fm.get('total_revenue')}")
            print(f"  - total_profit: {fm.get('total_profit')}")
            print(f"  - profit_margin_pct: {fm.get('profit_margin_pct')}")
        else:
            print("⚠️ WARNING: financial_metrics NOT computed")
        print("=" * 60)
        
        signals = detect_strongest_signals(tabular_data, metrics)
        session.set_signals(signals)
        
        gaps = detect_data_gaps(session.column_profiles)
        session.set_data_gaps(gaps)
        
        top_kpis = compute_top_kpis(metrics, signals, parsed_data)
        session.set_top_kpis(top_kpis)
        
        # Step 4: Comprehensive Dashboard Generation
        dashboard_result = generate_comprehensive_dashboard(session.to_dict())
        
        # Extract raw metrics for direct frontend rendering
        financial_metrics = metrics.get("financial_metrics", {})
        bi_summary = metrics.get("bi_summary", {})
        
        # Merge structured results into final response
        # Merge structured results into final response
        response_payload = {
            "session_id": session_id,
            "top_kpis": top_kpis,
            "data_gaps": gaps,
            "bi_analytics": {
                "financial_metrics": financial_metrics,
                "bi_summary": bi_summary,
                "has_data": financial_metrics.get("has_financials", False),
                "data_quality": metrics.get("data_quality", {}),
            },
            "dashboard": {
                "executive_overview": dashboard_result.get("executive_overview", ""),
                "key_findings": dashboard_result.get("key_findings", []),
                "risks_opportunities": dashboard_result.get("risks_opportunities", []),
                "observations": dashboard_result.get("observations", []),
                "recommendations": dashboard_result.get("recommendations", []),
                "chart_specs": dashboard_result.get("chart_specs", []),
                "financial_metrics": dashboard_result.get("financial_metrics", {}),
                "auto_kpis": dashboard_result.get("auto_kpis", []),
                "period_comparison": dashboard_result.get("period_comparison", {}),
                "smart_alerts": dashboard_result.get("smart_alerts", []),
                "benchmark_comparison": dashboard_result.get("benchmark_comparison", {"available": False}),
                "file_comparison": dashboard_result.get("file_comparison", {"available": False}),
            }
        }
        
        # DEBUG: Print response structure
        print("\n" + "="*50)
        print("DEBUG: /analyze RESPONSE STRUCTURE")
        print("="*50)
        print(f"Top KPIs count: {len(top_kpis)}")
        for kpi in top_kpis:
            print(f"  → {kpi.get('label', '?')}: {kpi.get('value', 0)}")
        print(f"Dashboard Keys: {list(response_payload['dashboard'].keys())}")
        print(f"Financial Metrics Keys: {list(response_payload['dashboard']['financial_metrics'].keys())}")
        print(f"Chart Specs count: {len(response_payload['dashboard']['chart_specs'])}")
        period_comp = response_payload['dashboard'].get('period_comparison', {})
        print(f"Period Comparison: {period_comp.get('comparison_type', 'N/A')} available={period_comp.get('available', False)}")
        print(f"Data Quality: {metrics.get('data_quality', {})}")
        print("="*50 + "\n")
        
        # Sanitize for JSON (fixes numpy.int64 etc. serialization errors)
        return sanitize_for_json(response_payload)
        
    except Exception as e:
        import traceback
        print(f"ANALYZE ERROR: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
    
    finally:
        # Cleanup temporary files
        for temp_file in temp_files:
            try: os.remove(temp_file)
            except: pass
        try: os.rmdir(temp_dir)
        except: pass


# ═════════════════════════════════════════════════════════════
#  DATA PREVIEW ENDPOINT — schema + sample BEFORE full analysis
# ═════════════════════════════════════════════════════════════

@app.post("/preview")
async def preview_files(files: List[UploadFile] = File(...)):
    """
    Quick parse of uploaded files — returns schema, sample rows,
    detected type, and data quality info WITHOUT running full analysis.
    Used by the frontend to show a Data Preview before the user clicks Analyze.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    temp_dir = tempfile.mkdtemp()
    temp_files = []

    try:
        for file in files:
            temp_path = os.path.join(temp_dir, file.filename)
            with open(temp_path, "wb") as f:
                content = await file.read()
                f.write(content)
            temp_files.append(temp_path)

        parsed_data = load_files(temp_files)
        if not parsed_data:
            raise HTTPException(status_code=400, detail="Could not parse any files")

        import pandas as pd
        import numpy as np

        preview = {}
        for fname, fdata in parsed_data.items():
            ftype = fdata.get("type", "unknown")

            if ftype == "tabular":
                df: pd.DataFrame = fdata["data"]
                total_rows = len(df)
                total_cols = len(df.columns)

                # ── Column profiles ──
                columns = []
                for col in df.columns:
                    series = df[col]
                    null_count = int(series.isna().sum())
                    null_pct = round(null_count / total_rows * 100, 1) if total_rows > 0 else 0
                    unique_count = int(series.nunique(dropna=True))
                    is_numeric = pd.api.types.is_numeric_dtype(series)
                    is_datetime = pd.api.types.is_datetime64_any_dtype(series)

                    col_info = {
                        "name": col,
                        "type": "numeric" if is_numeric else ("datetime" if is_datetime else "text"),
                        "dtype": str(series.dtype),
                        "null_count": null_count,
                        "null_pct": null_pct,
                        "unique_count": unique_count,
                        "sample_values": [
                            str(v) for v in series.dropna().head(4).tolist()
                        ],
                    }

                    if is_numeric:
                        col_info["min"] = round(float(series.min()), 2) if not series.empty else None
                        col_info["max"] = round(float(series.max()), 2) if not series.empty else None
                        col_info["mean"] = round(float(series.mean()), 2) if not series.empty else None
                    elif not is_datetime:
                        top_vals = series.value_counts().head(3)
                        col_info["top_values"] = [
                            {"value": str(v), "count": int(c)}
                            for v, c in zip(top_vals.index, top_vals.values)
                        ]

                    columns.append(col_info)

                # ── Data quality score ──
                total_cells = total_rows * total_cols
                null_cells = sum(c["null_count"] for c in columns)
                completeness = round((1 - null_cells / total_cells) * 100, 1) if total_cells > 0 else 100

                dup_count = int(df.duplicated().sum())

                quality_score = round(
                    completeness * 0.6 +
                    (max(0, 100 - (dup_count / total_rows * 100)) if total_rows > 0 else 100) * 0.4,
                    1
                )
                quality_label = (
                    "Excellent" if quality_score >= 90 else
                    "Good" if quality_score >= 75 else
                    "Fair" if quality_score >= 60 else "Poor"
                )

                # ── Date range detection ──
                date_range = None
                for col in df.columns:
                    if any(kw in col.lower() for kw in ["date", "time", "month", "year", "period"]):
                        try:
                            dates = pd.to_datetime(df[col], errors="coerce").dropna()
                            if len(dates) >= 2:
                                date_range = {
                                    "from": dates.min().strftime("%d %b %Y"),
                                    "to": dates.max().strftime("%d %b %Y"),
                                    "column": col,
                                    "span_days": (dates.max() - dates.min()).days,
                                }
                                break
                        except Exception:
                            pass

                # ── Detected dataset type ──
                cols_lower = set(c.lower() for c in df.columns)
                if any(k in cols_lower for k in ["net_profit", "cogs", "gross_profit"]):
                    detected_type = "P&L Statement"
                elif any(k in cols_lower for k in ["orderid", "order_id"]):
                    detected_type = "E-Commerce / Orders"
                elif any(k in cols_lower for k in ["region", "country", "currency"]):
                    detected_type = "International Sales"
                elif any(k in cols_lower for k in ["revenue", "sales", "amount"]):
                    detected_type = "Sales / Revenue"
                elif any(k in cols_lower for k in ["expense", "cost", "budget"]):
                    detected_type = "Expense Report"
                else:
                    detected_type = "General Financial Data"

                # ── Sample rows (first 5) ──
                sample_rows = []
                for row in df.head(5).to_dict(orient="records"):
                    sample_rows.append({
                        k: (None if (isinstance(v, float) and np.isnan(v)) else
                            (int(v) if isinstance(v, (np.integer,)) else
                             (float(round(v, 4)) if isinstance(v, (np.floating,)) else str(v))))
                        for k, v in row.items()
                    })

                preview[fname] = {
                    "type": "tabular",
                    "format": fdata.get("format", "unknown"),
                    "detected_type": detected_type,
                    "total_rows": total_rows,
                    "total_cols": total_cols,
                    "duplicate_rows": dup_count,
                    "completeness_pct": completeness,
                    "quality_score": quality_score,
                    "quality_label": quality_label,
                    "date_range": date_range,
                    "columns": columns,
                    "sample_rows": sample_rows,
                }

            else:
                # Text file
                text_content = fdata.get("data", "")
                preview[fname] = {
                    "type": "text",
                    "format": fdata.get("format", "unknown"),
                    "detected_type": "Executive Summary / Text Document",
                    "char_count": len(text_content),
                    "word_count": len(text_content.split()),
                    "is_executive_summary": fdata.get("is_executive_summary", False),
                    "extracted_kpis": list(fdata.get("extracted_kpis", {}).keys()),
                }

        return sanitize_for_json({"preview": preview, "file_count": len(preview)})

    except Exception as e:
        import traceback
        print(f"PREVIEW ERROR: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Preview failed: {str(e)}")

    finally:
        for temp_file in temp_files:
            try: os.remove(temp_file)
            except: pass
        try: os.rmdir(temp_dir)
        except: pass



@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    INDEPENDENT CHATBOT PIPELINE
    Handles conversational requests using session memory
    """
    session_id = request.session_id
    session = None
    
    if session_id:
        session = get_session(session_id)
    
    # Context for chatbot
    context = {}
    history = []
    
    if session:
        context = session.get_context_for_chatbot()
        context["computed_metrics"] = session.computed_metrics
        context["parsed_data"] = session.parsed_data  # Add for query engine
        history = session.chatbot_history
        
        # DEBUG: Verify metrics are present
        print("=" * 60)
        print("CHAT ENDPOINT - CONTEXT DEBUG")
        print("=" * 60)
        print(f"Session ID: {session_id}")
        print(f"Computed metrics keys: {list(session.computed_metrics.keys())}")
        if "financial_metrics" in session.computed_metrics:
            print(f"Financial metrics present: {session.computed_metrics['financial_metrics']}")
        else:
            print("⚠️ WARNING: financial_metrics NOT FOUND in session.computed_metrics")
        print("=" * 60)
    else:
        # Fallback if no session (backward compatibility)
        context = request.analysis_context
        
    try:
        chat_result = chat_with_assistant(request.message, context, history)
        
        # Track in session if exists
        if session:
            session.add_chatbot_interaction(request.message, chat_result)
        
        # Map to ChatResponse model with safe defaults
        response_text = chat_result.get("response") or chat_result.get("message", "No response generated")
        query_type = chat_result.get("query_type") or (chat_result.get("query_result", {}) or {}).get("type", "")
        
        # Context-aware suggested questions
        suggestions = _get_smart_suggestions(query_type)
        
        # Chart data (if user asked for a visualization)
        chart_spec = chat_result.get("chart_data", None)
        
        return sanitize_for_json(ChatResponse(
            data_coverage="FULL" if session else "PARTIAL",
            observations=[],
            conclusions=[],
            cannot_conclude=[],
            risks_opportunities=[],
            recommended_next_data=[],
            response_type="METRIC" if chat_result.get("success") else "TEXT",
            suggested_questions=suggestions,
            message=response_text,
            chart_spec=chart_spec,
            confidence="HIGH" if chat_result.get("success") else "MEDIUM"
        ))
        
    except Exception as e:
        import traceback
        print(f"CHAT ERROR: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


def _get_smart_suggestions(query_type: str) -> list:
    """Generate context-aware follow-up question suggestions."""
    base = {
        'total_metric': [
            "Which region generated the highest sales?",
            "Show sales breakdown by product category",
            "Which sales rep has the most revenue?"
        ],
        'top_by_group': [
            "What is the total revenue?",
            "What is the average discount per sales channel?",
            "Which product category is the most profitable?"
        ],
        'avg_by_group': [
            "Which region generated the highest sales?",
            "What is the total revenue?",
            "Which sales rep generated the highest total sales?"
        ],
        'group_breakdown': [
            "Which sales rep generated the highest total sales?",
            "What is the average discount per sales channel?",
            "What is the total revenue?"
        ],
    }
    return base.get(query_type, [
        "What is the total revenue?",
        "Which region generated the highest sales?",
        "Which product category is the most profitable?"
    ])


# ═════════════════════════════════════════════════════════════
#  NL CHART EXPLORER ENDPOINT (ADDITIVE — NO EXISTING CODE MODIFIED)
# ═════════════════════════════════════════════════════════════

class NLChartRequest(BaseModel):
    query: str
    session_id: str

@app.post("/nl-chart")
async def nl_chart(request: NLChartRequest):
    """
    Natural Language → Chart Explorer
    Interprets a user query and returns structured chart JSON.
    Uses existing parsed data and computed metrics from the session.
    """
    session = get_session(request.session_id)
    if not session:
        return JSONResponse(
            status_code=404,
            content={"status": "chart_not_possible",
                     "reason": "Session not found. Please upload and analyze data first."}
        )

    parsed_data = session.parsed_data
    computed_metrics = session.computed_metrics

    if not parsed_data:
        return JSONResponse(
            status_code=400,
            content={"status": "chart_not_possible",
                     "reason": "No data available in this session."}
        )

    try:
        from nl_chart_engine import NLChartEngine
        engine = NLChartEngine(parsed_data, computed_metrics)

        # Also return available schema so frontend can show column suggestions
        schema_info = {
            "numeric_columns": [c for c, t in engine.schema.items() if t == "numeric"],
            "categorical_columns": [c for c, t in engine.schema.items() if t == "categorical"],
            "datetime_columns": [c for c, t in engine.schema.items() if t == "datetime"],
        }

        result = engine.interpret_query(request.query)
        result["schema"] = schema_info

        print(f"  📊 NL-Chart: query='{request.query}' → status={result.get('status')}, "
              f"chart_type={result.get('chart_type', 'N/A')}")

        return sanitize_for_json(result)

    except Exception as e:
        import traceback
        print(f"NL-CHART ERROR: {str(e)}")
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"status": "chart_not_possible",
                     "reason": f"Internal error: {str(e)}"}
        )


@app.get("/nl-chart/suggestions/{session_id}")
async def nl_chart_suggestions(session_id: str):
    """Return smart query suggestions — ONLY ones that will actually work."""
    session = get_session(session_id)
    if not session or not session.parsed_data:
        return {"suggestions": []}

    try:
        from nl_chart_engine import NLChartEngine
        engine = NLChartEngine(session.parsed_data, session.computed_metrics)

        numeric_cols = [c for c, t in engine.schema.items() if t == "numeric"]
        cat_cols = [c for c, t in engine.schema.items() if t == "categorical"]
        date_col = engine._find_date_column()

        # Build candidate suggestions using ACTUAL column names
        candidates = []

        for nc in numeric_cols[:3]:
            nc_pretty = engine._prettify_column(nc)

            # Breakdown by category (bar chart)
            for cc in cat_cols[:2]:
                cc_pretty = engine._prettify_column(cc)
                candidates.append(f"Show {nc_pretty.lower()} by {cc_pretty.lower()}")

            # Top-N (bar chart)
            if cat_cols:
                cc_pretty = engine._prettify_column(cat_cols[0])
                candidates.append(f"Show top 5 {cc_pretty.lower()} by {nc_pretty.lower()}")

            # Trend (line chart) — only if date column exists
            if date_col:
                candidates.append(f"Show monthly {nc_pretty.lower()} trend")

            # Distribution / pie
            if cat_cols:
                cc_pretty = engine._prettify_column(cat_cols[0])
                candidates.append(f"Show {nc_pretty.lower()} distribution by {cc_pretty.lower()}")

        # Validate each candidate by trying to parse it
        validated = []
        for q in candidates:
            try:
                result = engine.process_query(q)
                if result.get("status") == "success":
                    validated.append(q)
            except Exception:
                pass

        # Deduplicate and limit
        seen = set()
        final = []
        for s in validated:
            key = s.lower()
            if key not in seen:
                seen.add(key)
                final.append(s)
            if len(final) >= 6:
                break

        return sanitize_for_json({
            "suggestions": final,
            "schema": {
                "numeric": [engine._prettify_column(c) for c in numeric_cols],
                "categorical": [engine._prettify_column(c) for c in cat_cols],
                "has_dates": date_col is not None,
            }
        })

    except Exception:
        return {"suggestions": []}


# ═════════════════════════════════════════════════════════════
#  RAG QUERY ENDPOINT
# ═════════════════════════════════════════════════════════════

class RAGQueryRequest(BaseModel):
    query: str
    session_id: str
    n_results: Optional[int] = 5

@app.post("/rag-query")
async def rag_query(request: RAGQueryRequest):
    """
    Semantic document search over indexed session files.
    Returns relevant passages + an LLM-powered answer.
    """
    session = get_session(request.session_id)
    if not session:
        return JSONResponse(status_code=404, content={
            "status": "error",
            "message": "Session not found. Please upload and analyze data first."
        })

    try:
        rag = get_or_create_rag(request.session_id)

        # If RAG store is empty, try to re-ingest from session
        if not rag.is_ready and session.parsed_data:
            rag.ingest_parsed_data(session.parsed_data)

        if not rag.is_ready:
            return JSONResponse(status_code=400, content={
                "status": "not_ready",
                "message": "No documents indexed yet. Please analyze data first."
            })

        # Step 1: Retrieve relevant passages
        context_text, passages = rag.build_rag_context(
            request.query, n_results=request.n_results
        )

        # Step 2: Use Groq LLM to generate an answer based on retrieved context
        rag_prompt = (
            f"You are a precise financial analyst AI. Answer the user's question "
            f"ONLY using the document excerpts provided below. If the answer is not "
            f"in the excerpts, say 'I could not find this information in the uploaded documents.'\n\n"
            f"{context_text}\n\n"
            f"User question: {request.query}\n\n"
            f"Answer in 2-4 sentences, citing document names where relevant:"
        )

        llm_answer = ""
        try:
            import os, requests as req
            groq_key = os.environ.get("GROQ_API_KEY", "")
            if groq_key:
                resp = req.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {groq_key}",
                             "Content-Type": "application/json"},
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": [{"role": "user", "content": rag_prompt}],
                        "max_tokens": 400,
                        "temperature": 0.3,
                    },
                    timeout=15,
                )
                if resp.status_code == 200:
                    llm_answer = resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as llm_err:
            print(f"  ⚠️ RAG LLM call failed: {llm_err}")

        if not llm_answer:
            # Fallback: return the top passage directly
            llm_answer = passages[0]["text"][:500] if passages else "No relevant information found."

        return sanitize_for_json({
            "status": "success",
            "answer": llm_answer,
            "sources": [
                {
                    "source": p["source"],
                    "relevance": p["relevance"],
                    "excerpt": p["text"][:300],
                    "type": p.get("type", "text"),
                }
                for p in passages
            ],
            "chunks_indexed": rag.chunk_count,
            "query": request.query,
        })

    except Exception as e:
        import traceback
        print(f"RAG QUERY ERROR: {str(e)}")
        traceback.print_exc()
        return JSONResponse(status_code=500, content={
            "status": "error",
            "message": f"RAG query failed: {str(e)}"
        })


@app.get("/rag-status/{session_id}")
async def rag_status(session_id: str):
    """Check RAG index status for a session."""
    session = get_session(session_id)
    if not session:
        return {"ready": False, "chunks": 0, "message": "Session not found"}
    rag = get_or_create_rag(session_id)
    return sanitize_for_json({
        "ready": rag.is_ready,
        "chunks": rag.chunk_count,
        "files": [f["filename"] for f in session.files],
        "message": f"{rag.chunk_count} document chunks indexed and searchable" if rag.is_ready else "Not indexed yet"
    })


# ═════════════════════════════════════════════════════════════
#  PDF EXPORT ENDPOINT
# ═════════════════════════════════════════════════════════════

@app.get("/export-pdf/{session_id}")
async def export_pdf(session_id: str):
    """
    Generate and stream a PDF executive report for the given session.
    """
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found. Please analyze data first.")

    try:
        from pdf_exporter import generate_pdf_report, is_available
        if not is_available():
            raise HTTPException(
                status_code=503,
                detail="PDF export requires 'reportlab'. Run: pip install reportlab"
            )

        # Build a minimal dashboard structure from session data
        computed = session.computed_metrics
        dashboard = {
            "executive_overview": "",
            "key_findings": [],
            "risks_opportunities": [],
            "recommendations": [],
            "observations": [],
            "auto_kpis": session.top_kpis or [],
            "chart_specs": [],
        }

        # Try to get the last full dashboard result from somewhere
        # Re-generate a lightweight version if needed
        try:
            from llm_pipeline import generate_comprehensive_dashboard
            dash_result = generate_comprehensive_dashboard(session.to_dict())
            dashboard.update(dash_result)
            # Merge auto_kpis from top_kpis if not set
            if not dashboard.get("auto_kpis"):
                dashboard["auto_kpis"] = session.top_kpis or []
        except Exception as e:
            print(f"  ⚠️ PDF: Dashboard re-gen failed ({e}), using cached data")

        pdf_bytes = generate_pdf_report(
            dashboard=dashboard,
            top_kpis=session.top_kpis or [],
            session_files=session.files,
            session_id=session_id,
        )

        filename = f"financial_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"

        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(len(pdf_bytes)),
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"PDF EXPORT ERROR: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")


if __name__ == "__main__":
    from datetime import datetime
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

