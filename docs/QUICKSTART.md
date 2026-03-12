# ⚡ Quick Start Guide

## 🎯 Goal
Get your AI Financial Analyst running in 3 steps!

---

## ✅ Prerequisites Check

Run these commands to verify:

```powershell
# Check Python
python --version
# Should show Python 3.9+

# Check Ollama
ollama list
# Should show llama3.1:8b

# Check Node.js (optional for web UI)
node --version
# If this fails, install from https://nodejs.org/
```

---

## 🚀 Quick Start (Backend Only)

**No Node.js required!**

```powershell
# 1. Navigate to backend
cd backend

# 2. Start the server
python main.py

# 3. Open your browser
# Visit: http://localhost:8000/docs
```

You can now:
- Upload files through the API docs
- Test the `/analyze` endpoint
- See JSON responses with insights

---

## 🌐 Full Web Application

**Requires Node.js**

### First Time Setup
```powershell
# 1. Install frontend dependencies
cd frontend
npm install
cd ..
```

### Running the App
```powershell
# Option A: Use the run script (recommended)
.\run.ps1

# Option B: Manual (2 terminals)
# Terminal 1:
cd backend
python main.py

# Terminal 2:
cd frontend
npm run dev
```

### Access the App
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

---

## 📊 Test with Sample Data

1. Open the web app (http://localhost:3000)
2. Upload `sample_data.csv` (included in project root)
3. Click "🔍 Analyze Data"
4. Wait 10-30 seconds for AI analysis
5. View results:
   - Data Overview
   - Key Insights
   - Recommendations
   - Charts
   - Assumptions

---

## 🔍 What the AI Analyzes

The system automatically:
1. **Parses** your files (CSV, Excel, PDF, Word)
2. **Summarizes** data structure and content
3. **Computes** financial metrics (totals, trends, growth)
4. **Indexes** documents for RAG search (ChromaDB)
5. **Generates** visualizations (Natural Language Charting)
6. **Analyzes** with AI (Groq + Ollama)
7. **Produces** insights, recommendations, and PDF reports

---

## 📁 Supported File Types

- **CSV** (.csv)
- **Excel** (.xlsx, .xls) - all sheets
- **PDF** (.pdf) - text extraction
- **Word** (.docx) - text extraction

---

## ⚡ Pro Tips

### For Faster Analysis
- Use CSV files when possible (fastest to parse)
- Keep files under 10MB
- Ensure data has clear column headers

### For Better Insights
- Include time-based data (dates, months, years)
- Use descriptive column names
- Provide multiple related files for cross-analysis

### Troubleshooting
```powershell
# If backend fails to start
pip install --upgrade fastapi uvicorn pandas

# If Ollama connection fails
ollama list
# Restart Ollama if needed

# If frontend won't start
cd frontend
rm -rf node_modules
npm install
```

---

## 🎓 Example Use Cases

### Revenue Analysis
Upload monthly sales data → Get trend analysis and forecasts

### Expense Tracking
Upload expense reports → Identify cost-saving opportunities

### P&L Review
Upload profit/loss statements → Get business health insights

### Cash Flow
Upload cash flow data → Detect potential liquidity issues

---

## 📞 Need Help?

1. Check `STATUS.md` for project status
2. Read `SETUP.md` for detailed setup
3. See `README.md` for full documentation
4. Run `python test_backend.py` to verify backend

---

## 🎉 You're Ready!

Your AI Financial Analyst is ready to analyze company data and generate insights!

**Start now:**
```powershell
.\run.ps1
```

Then open: **http://localhost:3000**

---

**Built with ❤️ using Ollama, FastAPI, and React**
