# Upgraded Query Engine - Feature Summary

## 🚀 6 Advanced Capabilities Implemented

### 1️⃣ **Expression Engine**
Supports arithmetic expressions between metrics:

**Supported Operators:**
- `minus` / `-` → revenue minus cost
- `plus` / `+` → revenue plus other_income
- `divided by` / `per` / `/` → profit per unit, revenue per unit
- `times` / `*` → quantity times price
- `as percentage of` → cost as percentage of revenue

**Examples:**
```
"What is revenue minus cost?"
"Show monthly revenue minus cost"
"What is cost as percentage of revenue?"
"Show profit per unit"
"What is revenue per unit?"
```

**Implementation:**
- Safe division with zero-check
- Automatic percentage calculation for ratios
- Supports both total and time-series scopes

---

### 2️⃣ **Conditional Queries**
Find extremes and special cases:

**Supported Conditionals:**
- `highest` / `max` / `best` → Find maximum value
- `lowest` / `min` / `worst` → Find minimum value
- `loss making` / `negative` → Find negative values

**Examples:**
```
"What is the highest revenue month?"
"What is the lowest profit month?"
"Show loss making months"
"What is the maximum revenue?"
"Which month had the worst profit?"
```

**Implementation:**
```python
grouped.idxmax()  # For highest
grouped.idxmin()  # For lowest
grouped[grouped < 0]  # For negative/loss making
```

---

### 3️⃣ **Time Segmentation & Year Comparison**
Advanced time-based analysis:

**Year Extraction:**
```python
df["year"] = df["date"].dt.year
```

**Supported Queries:**
- Yearly aggregation: `"Show yearly revenue"`
- Year filtering: `"What was revenue in 2024?"`
- Year comparison: `"Compare 2023 vs 2024 revenue"`
- YoY growth: `"Year over year profit growth"`

**Examples:**
```
"Show yearly revenue"
"Show yearly profit"
"Compare 2023 vs 2024 revenue"
"Compare 2023 vs 2024 profit"
"What was the revenue in 2024?"
```

**Output Format (Comparison):**
```
Revenue Comparison:
2023: $1.2M
2024: $1.5M
Growth: +25.0%
```

---

### 4️⃣ **Growth Engine**
Automatic growth calculations:

**Triggers:**
- `growth`
- `month over month` / `MoM`
- `year over year` / `YoY`
- `change`

**Implementation:**
```python
df.groupby(scope)[metric].pct_change() * 100
```

**Examples:**
```
"Show revenue growth month over month"
"What is the MoM profit growth?"
"Show year over year revenue growth"
"What is the YoY change in costs?"
```

**Features:**
- Automatically fills NaN values with 0
- Returns percentage values
- Supports monthly, yearly, quarterly scopes

---

### 5️⃣ **Ratio Engine**
Intelligent ratio calculations:

**Triggers:**
- `margin`
- `percentage` / `percent`
- `ratio`
- `as % of`

**Special Handling:**
- **Profit Margin**: Weighted calculation using total profit / total revenue
- **Gross Margin**: (Revenue - COGS) / Revenue * 100
- **Custom Ratios**: Metric1 / Metric2 * 100

**Examples:**
```
"What is the profit margin?"
"Show monthly profit margin"
"What is cost as a percentage of revenue?"
"Show the gross margin"
```

**Validation:**
```python
# Always checks denominator != 0
np.where(denominator != 0, numerator / denominator * 100, 0)
```

---

### 6️⃣ **Clean Data Source Logic**
Prevents double-counting and ensures data integrity:

**Rules:**
1. **If P&L exists:**
   - Use P&L revenue (PRIMARY)
   - Use P&L costs: `cogs + operating_expenses` (AUTHORITATIVE)
   - Do NOT add `expenses_data` to total cost
   - Keep `expenses_data` as `expense_breakdown` for category analysis only

2. **If no P&L:**
   - Use Sales revenue
   - Use Expenses as cost

**Implementation:**
```python
if pnl_df is not None:
    master = pnl_df.copy()
    # Add quantity from sales (NOT revenue)
    # Keep expenses separate for category analysis
    expenses_subset.rename(columns={'cost': 'expense_breakdown'})
```

**Validation:**
```python
if total_revenue > 3000000:
    print("⚠️ WARNING: Revenue likely double counted!")
```

---

## 🎯 Query Routing Logic

The engine uses intelligent routing to determine query type:

```
1. Year Comparison? → _handle_year_comparison()
2. Year Filter? → Apply filter, continue
3. Conditional? → _handle_conditional_query()
4. Growth? → _handle_growth_query()
5. Expression? → _handle_expression_query()
6. Ratio? → _handle_ratio_query()
7. Standard Metric → _execute_single_metric()
```

---

## 📊 Supported Query Types

### Scalar Queries
Returns a single value:
```json
{
  "query_type": "scalar",
  "data": {
    "value": 2110000,
    "metric": "Revenue",
    "unit": "currency"
  }
}
```

### Time Series Queries
Returns values over time:
```json
{
  "query_type": "time_series",
  "data": {
    "periods": ["2023-01", "2023-02", ...],
    "values": [100000, 120000, ...],
    "metric": "Monthly Revenue",
    "unit": "currency"
  }
}
```

### Comparison Queries
Returns year-over-year comparison:
```json
{
  "query_type": "comparison",
  "data": {
    "year1": 2023,
    "year2": 2024,
    "value1": 1200000,
    "value2": 1500000,
    "growth": 25.0,
    "metric": "Revenue"
  }
}
```

---

## 🧪 Test Coverage

Run comprehensive tests:
```bash
python test_upgraded_engine.py
```

**Test Categories:**
1. ✅ Expression Engine (4 tests)
2. ✅ Conditional Queries (4 tests)
3. ✅ Time Segmentation (4 tests)
4. ✅ Growth Engine (3 tests)
5. ✅ Ratio Engine (2 tests)
6. ✅ Clean Data Source (3 tests)
7. ✅ Combined Capabilities (3 tests)

**Total: 23 comprehensive tests**

---

## 🔧 Technical Details

### Dependencies
- `pandas` - Data manipulation
- `numpy` - Numerical operations
- `re` - Regular expressions for year extraction

### Key Methods

**Expression Parsing:**
```python
EXPRESSION_OPS = {
    'minus': '-',
    'plus': '+',
    'divided by': '/',
    'per': '/',
    'as percentage of': '/'
}
```

**Conditional Detection:**
```python
CONDITIONAL_KEYWORDS = ['highest', 'lowest', 'max', 'min', 'loss making', 'negative']
```

**Growth Detection:**
```python
GROWTH_KEYWORDS = ['growth', 'mom', 'month over month', 'yoy', 'year over year']
```

**Ratio Detection:**
```python
RATIO_KEYWORDS = ['margin', 'percentage', 'percent', 'ratio']
```

---

## 📈 Performance Optimizations

1. **Longest Match First**: Metrics sorted by length to prevent partial matches
2. **Early Routing**: Query type determined early to avoid unnecessary processing
3. **DataFrame Restoration**: Original df restored after filtering to maintain session state
4. **Zero Division Protection**: All division operations protected with `np.where`

---

## 🎓 Example Queries

### Basic
- "What is the total revenue?"
- "Show monthly profit"

### Advanced
- "What is revenue minus cost?"
- "Show the highest profit month"
- "Compare 2023 vs 2024 revenue"
- "What is the MoM revenue growth?"
- "What is cost as percentage of revenue?"

### Expert
- "What was the highest revenue month in 2024?"
- "Show 2024 revenue growth month over month"
- "Compare 2023 vs 2024 profit margin"
- "Show loss making months in 2023"

---

## ✅ Verification Checklist

- [x] Expression engine supports all operators
- [x] Conditional queries find max/min/negative
- [x] Year comparison calculates growth
- [x] Growth engine handles MoM and YoY
- [x] Ratio engine validates denominators
- [x] Clean data source prevents double-counting
- [x] Revenue shows ~$2.1M (not $4.3M)
- [x] Expenses kept separate when P&L exists
- [x] All tests pass successfully
