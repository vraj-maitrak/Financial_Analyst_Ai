# 🤖 Financial Analyst AI - Production-Ready System

A **production-ready Financial Analyst AI** that provides accurate, validated financial analysis with cross-dataset consistency checks. Built to behave like a real financial analyst, not a keyword-matching bot.

## 🎯 Key Features

### ✅ **Accurate Financial Calculations**
- Deterministic calculations with cross-dataset validation
- Revenue consistency checks between Sales and PnL data
- Expense validation against operating expenses
- No fabricated data or hallucinated metrics
- Proper formatting (K/M notation, 2 decimal places)

### ✅ **Semantic RAG Search**
- Semantic document search over indexed session files via **ChromaDB**.
- Answers user questions using relevant document excerpts with citation.
- Supports PDF, DOCX, CSV summaries, and plain text.

### ✅ **Intelligent Query Processing**
- **Natural Language → Chart Explorer**: Ask "Show revenue by region" to generate charts.
- Ambiguity detection with clarification prompts.
- Metric suggestions for unclear queries.

### ✅ **Comprehensive Validation**
- Cross-dataset consistency checks (Sales vs P&L).
- Discrepancy detection and reporting.
- Internal PnL validation (Gross Profit, Net Profit).

### ✅ **Professional Outputs**
- **PDF Executive Reports**: Export comprehensive reports with charts and KPIs.
- Financial analyst style formatting.
- Source attribution for every metric.

### ✅ **Dashboard-Chatbot Alignment**
- Dashboard values always match chatbot outputs
- Single source of truth for all metrics
- Real-time consistency

## 📊 Supported Datasets

The system requires three CSV files for complete analysis:

1. **pnl_data.csv** - Official P&L (Revenue, COGS, OpEx, Profit)
2. **sales_data.csv** - Transaction-level sales data
3. **expenses_data.csv** - Detailed expense breakdown

## 🏗️ Architecture

```
Frontend (React + Vite) → Backend (FastAPI) → Groq API (llama-3.3-70b)
                                ↓
                     Financial Engine (Production-Ready)
                     ├── Validation Layer
                     ├── Query Router
                     ├── RAG Engine (ChromaDB)
                     └── PDF Exporter (ReportLab)
```

## 📋 Prerequisites

1. **Python 3.9+**
2. **Node.js 18+**
3. **Ollama** (for local embeddings/RAG fallback)
4. **Groq API Key** (for high-speed LLM analysis)
   - Get your free API key at: [console.groq.com](https://console.groq.com)

## 🚀 Installation & Setup

### 1. Install Backend Dependencies

```bash
# Navigate to project root
cd Financial_Analyst_AI_Agent

# Install Python dependencies
pip install -r requirements.txt
```

### 2. Install Frontend Dependencies

```bash
# Navigate to frontend directory
cd frontend

# Install npm packages
npm install
```

### 3. Verify Ollama is Running

```bash
# Check if Ollama is running
ollama list

# If not installed, pull the model
ollama pull llama3.1:8b
```

## ▶️ Running the Application

### Option 1: Run Both Services Separately

**Terminal 1 - Backend:**
```bash
cd backend
python main.py
```
Backend will run on: http://localhost:8000

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```
Frontend will run on: http://localhost:3000

### Option 2: Use PowerShell Script (Windows)

The run script is located in the `scripts/` folder:

```bash
.\scripts\run.ps1
```

Or navigate to scripts folder:
```bash
cd scripts
.\run.ps1
```

## 📖 Usage

1. **Open the application** at http://localhost:3000
2. **Upload files**: Drag and drop or click to browse
   - Supported formats: CSV, Excel (.xlsx, .xls), PDF, Word (.docx)
3. **Click "Analyze Data"**
4. **Interact with Chatbot**:
   - Ask for specific metrics: "What was the revenue in Q3?"
   - Ask for charts: "Show revenue trend by region"
   - Use RAG Search: "What are the risks mentioned in the executive summary?"
5. **Export Report**: Click "Export PDF" to download a professional report.

## 🗂️ Project Structure

```
Financial_Analyst_AI_Agent/
│
├── backend/                # Backend Python code
│   ├── main.py            # FastAPI entry point
│   ├── file_parser.py     # File parsing (CSV, Excel, PDF, DOCX)
│   ├── analyzer.py        # Data analysis
│   ├── metrics.py         # Financial metrics computation
│   ├── charts.py          # Chart generation
│   ├── ollama_client.py   # Ollama API client
│   └── models.py          # Pydantic models
│
├── frontend/              # Frontend React code
│   ├── src/
│   │   ├── App.jsx        # Main React component
│   │   ├── components/    # React components
│   │   │   ├── Dashboard.jsx
│   │   │   ├── KPICards.jsx
│   │   │   ├── DecisionSignals.jsx
│   │   │   ├── ExceptionView.jsx
│   │   │   └── ...
│   │   └── styles.css     # Application styles
│   ├── index.html
│   └── package.json
│
├── Dataset/               # Sample data files
│   ├── sales_data.csv
│   ├── expenses_data.csv
│   └── pnl_data.csv
│
├── docs/                  # 📚 Documentation
│   ├── PROJECT_SUMMARY.md
│   ├── QUICKSTART.md
│   ├── SETUP.md
│   ├── PROJECT_ORGANIZATION.md
│   └── ...
│
├── tests/                 # 🧪 Test files
│   ├── test_backend.py
│   └── test_analysis.py
│
├── scripts/               # 🔧 Utility scripts
│   └── run.ps1           # Run script
│
├── prompts/              # AI prompts
│   └── analyst_prompt.txt
│
├── README.md             # This file
└── requirements.txt      # Python dependencies
```

## 🔧 API Endpoints

### Backend (FastAPI)

- `GET /` - Health check
- `GET /health` - Service status
- `POST /analyze` - Upload and analyze files
  - Accepts: multipart/form-data
  - Returns: JSON with insights, recommendations, and charts

## 🎨 Tech Stack

### Backend
- **FastAPI** - Modern Python web framework
- **Pandas** - Data manipulation and analysis
- **Matplotlib** - Chart generation
- **ChromaDB** - Vector database for RAG
- **ReportLab** - PDF generation
- **Groq SDK** - High-speed LLM inference
- **Ollama** - Local LLM for embeddings

### Frontend
- **React 18** - UI framework
- **Vite** - Build tool and dev server
- **Axios** - HTTP client
- **Vanilla CSS** - Custom styling

## 🧠 How It Works

1. **File Upload**: User uploads financial data files
2. **Parsing**: Backend parses files into structured data
3. **Summarization**: Generate data overview and schema
4. **Metrics**: Compute basic statistics and trends
5. **Charts**: Generate visualizations
6. **AI Analysis**: Send context to Ollama for insights
7. **Display**: Show results in clean UI

## ⚠️ Important Notes

- **Ollama must be running** before starting the application
- **Model size**: llama3.1:8b requires ~4.7GB disk space
- **Analysis time**: Depends on file size and model performance
- **Local only**: No data is sent to external servers

## 🐛 Troubleshooting

### Backend won't start
- Check Python version: `python --version`
- Verify dependencies: `pip list`
- Check port 8000 is available

### Frontend won't start
- Check Node version: `node --version`
- Clear node_modules: `rm -rf node_modules && npm install`
- Check port 3000 is available

### Ollama connection error
- Verify Ollama is running: `ollama list`
- Check Ollama service: http://localhost:11434
- Pull model if missing: `ollama pull llama3.1:8b`

### Analysis takes too long
- Large files may take 30-60 seconds
- Check Ollama performance
- Consider using smaller model for testing

## 📝 License

MIT License - Feel free to use and modify

## 🤝 Contributing

Contributions welcome! Please feel free to submit a Pull Request.

## 📧 Support

For issues and questions, please open an issue on GitHub.

---

**Built with ❤️ using Ollama, FastAPI, and React**
