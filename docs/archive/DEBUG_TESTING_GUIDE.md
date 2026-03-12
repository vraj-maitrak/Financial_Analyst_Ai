# 🔧 DEBUG MODE ENABLED - Testing Instructions

## ✅ Changes Made

### 1. **Added Debug Logging to Data Layer** (`unified_data_layer.py`)
- ✅ Prints `master_df.columns` after creation
- ✅ Prints `master_df.head(3)` to show first 3 rows
- ✅ Prints column types
- ✅ Ensures all columns are **lowercase** (line 117)

### 2. **Added Debug Logging to Query Engine** (`unified_query_engine.py`)
- ✅ Prints available metrics when searching
- ✅ Prints the query being searched
- ✅ Prints matched metric or "No metric matched"

---

## 🧪 How to Test

### Step 1: Upload Your Data Files
Upload your CSV files through the frontend at `http://localhost:3000`

### Step 2: Check Backend Console
You should see detailed output like this:

```
================================================================================
BUILDING UNIFIED MASTER DATAFRAME (CORRECTED)
================================================================================

📄 Processing: sales_data.csv
   Raw rows: 24
   ✓ Aggregated by date: 24 rows → 8 rows
   ✓ Aggregated columns: ['revenue', 'quantity']
   ✓ Standardized columns: {'Revenue': 'revenue', 'Quantity': 'quantity'}

📄 Processing: expenses.csv
   Raw rows: 16
   ✓ Aggregated by date: 16 rows → 8 rows
   ✓ Aggregated columns: ['cost']
   ✓ Standardized columns: {'Cost': 'cost'}

🔗 Merging 2 aggregated dataframes...
   ✓ Merged dataframe 2: 8 rows → 8 rows

   Creating derived metrics:
   ✓ profit = revenue - cost
   ✓ profit_margin = (profit / revenue) * 100
   ✓ cost_pct_revenue = (cost / revenue) * 100

   Validating integrity:
   Total Revenue: $2,110,000.00
   Total Cost: $820,000.00
   Total Profit (stored): $1,290,000.00
   Total Profit (calculated): $1,290,000.00
   ✅ Integrity check PASSED
   ✓ Average profit margin: 61.1%

✅ MASTER DATAFRAME CREATED:
   Rows (dates): 8
   Columns: ['date', 'revenue', 'quantity', 'cost', 'profit', 'profit_margin', 'cost_pct_revenue']

📊 DEBUG - Master DataFrame Structure:
   Column names: ['date', 'revenue', 'quantity', 'cost', 'profit', 'profit_margin', 'cost_pct_revenue']
   Column types: {'date': dtype('datetime64[ns]'), 'revenue': dtype('float64'), ...}

   First 3 rows:
        date  revenue  quantity    cost   profit  profit_margin  cost_pct_revenue
0 2023-01-01   250000      1000  100000   150000           60.0              40.0
1 2023-02-01   280000      1100  110000   170000           60.7              39.3
2 2023-03-01   310000      1200  120000   190000           61.3              38.7

   Total Revenue: $2,110,000.00
   Total Cost: $820,000.00
   Total Profit: $1,290,000.00
================================================================================

📊 Available Metrics: ['revenue', 'quantity', 'cost', 'profit', 'profit_margin', 'cost_pct_revenue']
```

### Step 3: Try a Query
Ask: `"What is the total revenue?"`

You should see in the console:

```
🔍 UNIFIED QUERY ENGINE
Query: 'What is the total revenue?'
   🔍 Searching for metric in: 'what is the total revenue?'
   Available metrics: ['cost_pct_revenue', 'profit_margin', 'revenue', 'quantity', 'profit', 'cost']
   ✅ Matched metric: 'revenue'
Metric: revenue
Scope: total
Operation: sum
Expression: None
```

---

## 🐛 If Queries Still Fail

### Check 1: Column Names
Look at the "Column names" line in the debug output. They should ALL be lowercase:
- ✅ Good: `['date', 'revenue', 'cost', 'profit']`
- ❌ Bad: `['Date', 'Revenue', 'Cost', 'Profit']`

### Check 2: Available Metrics
Look at the "Available Metrics" line. It should include your expected metrics:
- ✅ Should have: `revenue`, `cost`, `profit`, `profit_margin`
- ❌ Should NOT have: `date` (excluded)

### Check 3: Metric Matching
When you query, check if the metric is matched:
- ✅ Good: `✅ Matched metric: 'revenue'`
- ❌ Bad: `❌ No metric matched`

If "No metric matched", the issue is:
1. The query doesn't contain any metric name
2. The metric name in the query doesn't match available columns

### Check 4: Master DataFrame is Not Empty
Look for "Rows (dates):" - should be > 0
- ✅ Good: `Rows (dates): 8`
- ❌ Bad: `Rows (dates): 0`

---

## 📋 Common Issues & Fixes

### Issue: "No metric matched"
**Cause:** Query doesn't contain a recognizable metric name
**Fix:** Try queries like:
- "total revenue" (contains "revenue")
- "show profit" (contains "profit")
- "monthly cost" (contains "cost")

### Issue: "Metric 'X' not found in master dataframe"
**Cause:** Metric was matched but doesn't exist in columns
**Fix:** Check the "Column names" output - use only those metric names

### Issue: "Could not identify metric"
**Cause:** No metric keywords found in query
**Fix:** Include metric names: revenue, cost, profit, quantity, etc.

---

## ✅ Expected Behavior

After the fix, these should work:

1. `"What is the total revenue?"` → Shows total revenue
2. `"Show monthly revenue"` → Shows monthly breakdown
3. `"What is the profit margin?"` → Shows profit margin %
4. `"revenue minus cost per month"` → Shows monthly profit
5. `"monthly revenue growth"` → Shows MoM growth %

---

## 🚀 Backend Status

✅ Backend running on `http://localhost:8000` (PID 20980)
✅ Debug logging enabled
✅ Lowercase column names enforced
✅ Metric extraction debug prints active

**Upload your data and check the console output!**
