# Enhancement Requirements for UnifiedQueryEngine

## Current Issues & Required Fixes

### 1️⃣ Ratio Engine Issues
**Problem:** Generic ratio calculation doesn't map specific ratios correctly
**Fix Needed:**
- Add specific handlers for:
  - "profit margin" → profit / revenue * 100
  - "cost percentage" → cost / revenue * 100  
  - "gross margin" → gross_profit / revenue * 100
  - "operating margin" → profit / revenue * 100

**Current Code Location:** `_handle_ratio_query()` method
**Status:** ⚠️ Needs specific ratio mappings

---

### 2️⃣ Loss-Making Query Support
**Problem:** "loss making" queries not properly handled
**Fix Needed:**
- Detect keywords: "loss making", "negative profit", "any losses"
- Filter: `df_grouped[df_grouped["profit"] < 0]`
- Return list of months with negative profit

**Current Code Location:** `_handle_conditional_query()` method
**Status:** ⚠️ Needs loss-making branch

---

### 3️⃣ Boolean Comparison
**Problem:** No support for equality checks
**Fix Needed:**
- Detect: "equal to", "is profit equal to revenue minus cost"
- Calculate both sides
- Return True/False with values

**Current Code Location:** New method needed: `_handle_boolean_comparison()`
**Status:** ❌ Not implemented

---

### 4️⃣ Safe Growth Logic
**Problem:** `pct_change()` returns inf when previous value is 0
**Fix Needed:**
- Check if previous value == 0
- Return None instead of inf
- Display: "Undefined (previous period was zero)"

**Current Code Location:** `_handle_growth_query()` method
**Status:** ⚠️ Uses `.fillna(0)` which hides the issue

---

### 5️⃣ Ratio Formatting
**Problem:** May display formula strings like "profit_margin / profit * 100"
**Fix Needed:**
- Round to 1 decimal place
- Display as: "Profit Margin: 19.2%"
- NO formula strings in output

**Current Code Location:** `format_unified_result()` function
**Status:** ⚠️ Needs verification

---

### 6️⃣ Semantic Guard
**Problem:** Unclear queries may fallback to min/max incorrectly
**Fix Needed:**
- If query intent unclear, don't guess
- Return: "Could not interpret comparison request."
- Don't auto-fallback to min/max

**Current Code Location:** `_handle_conditional_query()` method
**Status:** ⚠️ Needs guard clause

---

## Implementation Plan

### Phase 1: Ratio Engine Fix (HIGH PRIORITY)
```python
# Add to class constants
RATIO_MAPPINGS = {
    'profit margin': ('profit', 'revenue'),
    'cost percentage': ('cost', 'revenue'),
    'gross margin': ('gross_profit', 'revenue'),
    'operating margin': ('profit', 'revenue')
}

# Update _handle_ratio_query()
def _handle_ratio_query(self, msg_lower: str):
    # Check specific mappings first
    for ratio_name, (num, den) in self.RATIO_MAPPINGS.items():
        if ratio_name in msg_lower:
            return self._calculate_ratio(num, den, ratio_name.title(), msg_lower)
    # ... rest of logic
```

### Phase 2: Loss-Making Support (HIGH PRIORITY)
```python
# Update _handle_conditional_query()
def _handle_conditional_query(self, msg_lower: str, conditional: str):
    # Add at the beginning
    if conditional in ['loss making', 'negative'] or 'loss' in msg_lower:
        return self._handle_loss_making_query(msg_lower)
    # ... rest of logic

def _handle_loss_making_query(self, msg_lower: str):
    df = self.master_df.copy()
    df['period'] = df[self.date_column].dt.to_period('M')
    grouped = df.groupby('period')['profit'].sum()
    loss_periods = grouped[grouped < 0]
    # ... return formatted result
```

### Phase 3: Safe Growth Logic (MEDIUM PRIORITY)
```python
# Update _handle_growth_query()
def _handle_growth_query(self, msg_lower: str):
    # ... existing code ...
    
    # Replace fillna(0) with proper handling
    growth_values = []
    for i in range(len(grouped)):
        if i == 0:
            growth_values.append(0)
        elif grouped.iloc[i-1] == 0:
            growth_values.append(None)  # Will display as "Undefined"
        else:
            pct = ((grouped.iloc[i] - grouped.iloc[i-1]) / grouped.iloc[i-1]) * 100
            growth_values.append(round(pct, 1))
```

### Phase 4: Boolean Comparison (LOW PRIORITY)
```python
# Add to execute_query() routing
if any(kw in msg_lower for kw in ['equal to', 'is', 'equals']):
    return self._handle_boolean_comparison(msg_lower)

def _handle_boolean_comparison(self, msg_lower: str):
    # Parse and compare expressions
    # Return boolean result with values
```

### Phase 5: Semantic Guard (MEDIUM PRIORITY)
```python
# Update _handle_conditional_query()
def _handle_conditional_query(self, msg_lower: str, conditional: str):
    metric = self._extract_metric(msg_lower)
    
    # GUARD: If no clear metric, don't guess
    if not metric:
        return self._error_response(
            "Could not interpret comparison request. Please specify a metric."
        )
    # ... rest of logic
```

### Phase 6: Formatting Fix (LOW PRIORITY)
```python
# Update format_unified_result()
# Ensure all ratio outputs use clean names
# Round all percentages to 1 decimal
```

---

## Testing Plan

### Test 1: Ratio Engine
```python
queries = [
    "What is the profit margin?",  # Should show "Profit Margin: 19.2%"
    "Show cost percentage",  # Should show "Cost Percentage: XX.X%"
    "What is the gross margin?",  # Should calculate from gross_profit
]
```

### Test 2: Loss-Making
```python
queries = [
    "Show loss making months",
    "Which months had negative profit?",
    "Show any losses",
]
```

### Test 3: Safe Growth
```python
# Create test data with zero values
# Verify growth shows "Undefined" not "inf" or "0%"
```

### Test 4: Boolean
```python
query = "Is profit equal to revenue minus cost?"
# Should return: True/False with actual values
```

### Test 5: Semantic Guard
```python
query = "Show me the thing"  # Unclear
# Should return: "Could not interpret..." not random min/max
```

---

## Priority Order
1. ✅ Ratio Engine Fix (CRITICAL)
2. ✅ Loss-Making Support (HIGH)
3. ✅ Semantic Guard (MEDIUM)
4. ✅ Safe Growth Logic (MEDIUM)
5. ⏸️ Boolean Comparison (LOW)
6. ⏸️ Formatting Verification (LOW)

---

## Next Steps
1. Implement Ratio Engine fix
2. Add loss-making query support
3. Add semantic guard
4. Test all enhancements
5. Document changes
