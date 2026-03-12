# Financial Analyst AI - Quick Reference Guide

## 🚀 Quick Start

### 1. Start the System
```bash
# Terminal 1 - Backend
cd backend
python main.py

# Terminal 2 - Frontend
cd frontend
npm run dev
```

### 2. Upload Data
- Navigate to http://localhost:3000
- Upload any financial files (CSV, Excel, PDF, Word)
- **RAG Support**: Upload unstructured documents (Executive Summaries, Audit Reports) for semantic search.

### 3. Ask Questions
Use the chatbot to ask financial questions!

## 💬 Sample Questions You Can Ask

### Basic Metrics
- "What is the total revenue?"
- "What is the total profit?"
- "What is the total cost?"
- "What is the profit margin?"

### Trends
- "Show monthly revenue trend"
- "Show monthly profit trend"
- "Show monthly cost trend"

### Analysis
- "Are there any financial risks?"
- "Show expense breakdown"
- "Compare sales vs PnL revenue"

### Forecasting & AI Search
- "Forecast next 3 months revenue"
- "Search documents for [topic]"
- "What are the key risks mentioned in the PDF?"
- "What is the summary of the executive report?"

### Scenarios
- "What happens if revenue drops 10%?"
- "What happens if revenue increases 20%?"

## 📊 Expected Response Format

Every response includes:
- **Value** - The metric value (formatted as K/M)
- **Source** - Where the data comes from
- **Interpretation** - What it means
- **Additional Context** - Trends, risks, or insights

### Example Response

**Query:** "What is the total revenue?"

**Response:**
```
Total Revenue: $2.11M
Source: PnL data (official financial reporting)

Revenue is consistent with dashboard totals.
No discrepancy detected.
```

## 🎯 Key Features

### ✅ Accurate Calculations
- All numbers are calculated from your actual data
- No fabricated or hallucinated metrics
- Cross-validated between datasets

### ✅ Discrepancy Detection
If there's a mismatch between sales and PnL:
```
⚠️ Discrepancy detected: Sales data shows $2.21M, 
difference of 4.5%

Possible causes:
• Returns or refunds not reflected
• Timing difference in revenue recognition
• Data aggregation method mismatch
```

### ✅ Ambiguity Handling
If your question is unclear:
```
I detected ambiguity in your query.

Did you mean:
• Revenue stability?
• Profit stability?
• Expense stability?

Please clarify.
```

## 📈 Dashboard Features

### KPI Cards
Shows top 3 metrics:
1. Total Revenue
2. Net Profit
3. Profit Margin

### BI Analytics
- Executive Summary (Profitable/Loss-Making status)
- Key Financial Metrics
- Profit Trend Analysis
- Risks & Opportunities
- Recommended Actions

### Executive Overview
- Business status summary
- Key findings
- Risks and opportunities
- Strategic recommendations

## 🔍 Understanding Metrics

### Revenue
- **Source**: PnL data (official)
- **Validation**: Cross-checked with sales data
- **Formula**: Sum of monthly revenue

### Cost
- **Definition**: COGS + Operating Expenses
- **Components**:
  - COGS: Cost of Goods Sold
  - OpEx: Salaries, Marketing, Infrastructure, etc.

### Profit
- **Formula**: Revenue - COGS - Operating Expenses
- **Status**: 
  - PROFITABLE if > 0
  - LOSS_MAKING if < 0

### Margin
- **Formula**: (Net Profit / Revenue) × 100
- **Health Levels**:
  - EXCELLENT: ≥ 20%
  - GOOD: 10-20%
  - MODERATE: 5-10%
  - LOW: 0-5%
  - NEGATIVE: < 0%

## ⚠️ Common Issues

### "No financial data available"
**Solution**: Upload your PnL data file (required)

### "Discrepancy detected"
**Explanation**: This is normal! Sales and PnL data often differ due to:
- Returns/refunds
- Timing differences
- Accounting methods (accrual vs cash)

### "Insufficient data for forecasting"
**Solution**: Need at least 3 months of data for forecasting

### Ambiguous query
**Solution**: Be more specific:
- Instead of "amount", say "revenue amount" or "profit amount"
- Instead of "stability", say "revenue stability" or "profit stability"

## 💡 Pro Tips

### 1. Be Specific
✅ Good: "What is the total revenue?"  
❌ Vague: "Show me the amount"

### 2. Use Natural Language
✅ "What happens if revenue drops 10%?"  
✅ "Show monthly profit trend"  
✅ "Are there any financial risks?"

### 3. Trust the Validation
If the system detects a discrepancy, it's real!
Review your data sources to understand why.

### 4. Check Dashboard First
The dashboard shows key metrics at a glance.
Use the chatbot for deeper analysis.

### 5. Use Document Search (RAG)
When working with text documents (PDF/Word), ask qualitative questions like "What are the strategic goals?" or "List the identified risks."

## 📊 Data Format Requirements

### PnL Data (Required)
```csv
month,revenue,cogs,gross_profit,operating_expenses,net_profit
2023-01,200000,80000,120000,70000,50000
```

### Sales Data (Optional)
```csv
date,order_id,product,category,region,revenue,quantity
2023-01-05,ORD001,Product A,Software,India,120000,10
```

### Expenses Data (Optional)
```csv
date,expense_category,amount
2023-01-01,Salaries,150000
```

## 🎯 Best Practices

1. **Upload all three datasets** for complete analysis
2. **Use PnL as source of truth** for official reporting
3. **Review discrepancies** when detected
4. **Ask for clarification** when needed
5. **Trust the system** - it's designed to be accurate

## 📚 Additional Resources

- **Full Documentation**: `docs/PRODUCTION_SYSTEM.md`
- **Redesign Summary**: `docs/REDESIGN_SUMMARY.md`
- **Test Suite**: `backend/test_production_analyst.py`

---

**Need Help?** The system is designed to guide you. If a query is unclear, it will ask for clarification!
