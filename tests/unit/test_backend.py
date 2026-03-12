"""
Test script to verify backend functionality
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

print("Testing backend modules...\n")

# Test imports
try:
    from file_loader import load_files
    print("✅ file_loader imported")
except Exception as e:
    print(f"❌ file_loader failed: {e}")

try:
    from data_summary import generate_data_summary, format_summary_for_llm
    print("✅ data_summary imported")
except Exception as e:
    print(f"❌ data_summary failed: {e}")

try:
    from metrics import compute_metrics, format_metrics_for_llm
    print("✅ metrics imported")
except Exception as e:
    print(f"❌ metrics failed: {e}")

try:
    from charts import generate_charts
    print("✅ charts imported")
except Exception as e:
    print(f"❌ charts failed: {e}")

try:
    from ollama_client import analyze_with_ollama
    print("✅ ollama_client imported")
except Exception as e:
    print(f"❌ ollama_client failed: {e}")

try:
    from models import AnalysisResponse
    print("✅ models imported")
except Exception as e:
    print(f"❌ models failed: {e}")

print("\n" + "="*50)
print("Testing with sample data...")
print("="*50 + "\n")

# Test with sample CSV
sample_file = "sample_data.csv"
if os.path.exists(sample_file):
    try:
        parsed = load_files([sample_file])
        print(f"✅ Parsed {len(parsed)} file(s)")
        
        summary = generate_data_summary(parsed)
        print(f"✅ Generated summary for {summary['files_analyzed']} file(s)")
        
        metrics = compute_metrics(parsed)
        print(f"✅ Computed metrics")
        
        charts = generate_charts(parsed, metrics)
        print(f"✅ Generated {len(charts)} chart(s)")
        
        print("\n" + "="*50)
        print("✅ ALL TESTS PASSED!")
        print("="*50)
        print("\nBackend is ready to use!")
        print("Run: python backend/main.py")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
else:
    print(f"⚠️  Sample file not found: {sample_file}")
    print("Backend modules loaded successfully, but couldn't test with data")
