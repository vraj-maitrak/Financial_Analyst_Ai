# Integration Guide: Enhanced Query Engine Methods

## Overview
The file `query_engine_enhanced_methods.py` contains all 6 enhancements ready to be integrated into `unified_query_engine.py`.

## Integration Steps

### Step 1: Add Enhanced Constants
Add to the `UnifiedQueryEngine` class (after line 40):

```python
# Loss-making keywords
LOSS_KEYWORDS = ['loss making', 'negative profit', 'any losses', 'losses']

# Boolean keywords
BOOLEAN_KEYWORDS = ['equal to', 'is', 'equals']

# Ratio mappings
RATIO_MAPPINGS = {
    'profit margin': ('profit', 'revenue', 'Profit Margin'),
    'cost percentage': ('cost', 'revenue', 'Cost Percentage'),
    'cost as percentage of revenue': ('cost', 'revenue', 'Cost Percentage'),
    'gross margin': ('gross_profit', 'revenue', 'Gross Margin'),
    'operating margin': ('profit', 'revenue', 'Operating Margin')
}
```

### Step 2: Update execute_query() Routing
In `execute_query()` method, add after line 86 (after year filter):

```python
# 2.5️⃣ Check for boolean comparison
if any(kw in msg_lower for kw in self.BOOLEAN_KEYWORDS):
    if 'equal' in msg_lower:
        return self._handle_boolean_comparison(msg_lower)

# Update line 90 to use enhanced version:
if conditional:
    return self._handle_conditional_query_enhanced(msg_lower, conditional)

# Update line 94 to use enhanced version:
if any(kw in msg_lower for kw in self.GROWTH_KEYWORDS):
    return self._handle_growth_query_enhanced(msg_lower)

# Update line 102 to use enhanced version:
if any(kw in msg_lower for kw in self.RATIO_KEYWORDS):
    return self._handle_ratio_query_enhanced(msg_lower)
```

### Step 3: Replace Methods
Replace these methods in `unified_query_engine.py` with enhanced versions from `query_engine_enhanced_methods.py`:

1. **`_handle_ratio_query()`** → `handle_ratio_query_enhanced()`
   - Location: ~line 430
   - Adds specific ratio mappings
   - Fixes numerator/denominator
   - Proper formatting

2. **`_handle_growth_query()`** → `handle_growth_query_enhanced()`
   - Location: ~line 381
   - Safe zero handling
   - Returns None for undefined growth

3. **`_handle_conditional_query()`** → `handle_conditional_query_with_guard()`
   - Location: ~line 241
   - Adds loss-making support
   - Semantic guard

4. **Add new method `_handle_boolean_comparison()`**
   - Add after `_handle_conditional_query()`
   - Handles equality checks

5. **Add new method `_calculate_ratio_enhanced()`**
   - Add after `_handle_ratio_query()`
   - Proper ratio calculation with formatting

6. **Add new method `_handle_loss_making_query()`**
   - Add after `_handle_conditional_query()`
   - Filters negative profits

### Step 4: Update format_unified_result()
Replace `format_unified_result()` function (at end of file) with `format_unified_result_enhanced()`:
- Handles undefined growth values
- Formats boolean comparisons
- Ensures 1 decimal place for percentages

## Quick Integration (Copy-Paste)

### Option A: Manual Integration
1. Open `unified_query_engine.py`
2. Open `query_engine_enhanced_methods.py`
3. Copy each enhanced method
4. Replace corresponding method in `unified_query_engine.py`
5. Update method calls in `execute_query()`

### Option B: Automated Script
Run the integration script:
```bash
python integrate_enhancements.py
```

## Testing After Integration

### Test 1: Ratio Engine
```python
queries = [
    "What is the profit margin?",
    "Show cost percentage",
    "What is the gross margin?",
]
# Expected: Clean names like "Profit Margin: 19.2%" (no formulas)
```

### Test 2: Loss-Making
```python
queries = [
    "Show loss making months",
    "Which months had negative profit?",
]
# Expected: List of months with negative profit
```

### Test 3: Safe Growth
```python
query = "Show monthly revenue growth"
# Expected: If any month had $0 revenue, show "Undefined" not "inf"
```

### Test 4: Boolean
```python
query = "Is profit equal to revenue minus cost?"
# Expected: TRUE/FALSE with values
```

### Test 5: Semantic Guard
```python
query = "Show me the best"  # Unclear
# Expected: "Could not interpret comparison request..."
```

## Verification Checklist

After integration, verify:
- [ ] Profit margin shows "Profit Margin: 19.2%" (not formula)
- [ ] Cost percentage calculates correctly
- [ ] Loss-making months are identified
- [ ] Growth with zero previous value shows "Undefined"
- [ ] Boolean comparisons work
- [ ] Unclear queries return helpful error
- [ ] All existing tests still pass

## Rollback Plan

If issues occur:
```bash
# Restore backup
cp unified_query_engine_backup.py unified_query_engine.py

# Restart backend
taskkill /F /IM python.exe
python main.py
```

## Files Involved

- **Source**: `query_engine_enhanced_methods.py` (enhanced methods)
- **Target**: `unified_query_engine.py` (main engine)
- **Backup**: `unified_query_engine_backup.py` (safety copy)
- **Guide**: `INTEGRATION_GUIDE.md` (this file)
- **Requirements**: `ENHANCEMENT_REQUIREMENTS.md` (detailed specs)

## Support

If integration issues occur:
1. Check backup exists: `unified_query_engine_backup.py`
2. Review error messages
3. Test individual methods in isolation
4. Verify all imports are present
5. Restart backend after changes

---

**Status**: Ready for integration
**Priority**: HIGH (fixes critical ratio and growth issues)
**Risk**: LOW (backup created, methods are drop-in replacements)
