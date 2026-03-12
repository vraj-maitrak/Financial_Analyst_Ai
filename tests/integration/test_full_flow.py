import requests
import os
import json
import time

BASE_URL = "http://localhost:8000"

print("=" * 60)
print("FINANCIAL ANALYST AI - COMPREHENSIVE TEST")
print("=" * 60)

# Test 1: Health Check
print("\n[1/4] Testing Backend Health...")
try:
    response = requests.get(f"{BASE_URL}/health")
    print(f"✓ Backend is healthy: {response.json()}")
except Exception as e:
    print(f"✗ Backend health check failed: {e}")
    exit(1)

# Test 2: Upload Files
print("\n[2/4] Uploading Dataset Files...")
dataset_files = [
    "Dataset/sales_data.csv",
    "Dataset/expenses_data.csv",
    "Dataset/pnl_data.csv"
]

files_to_upload = []
for filepath in dataset_files:
    if os.path.exists(filepath):
        files_to_upload.append(('files', (os.path.basename(filepath), open(filepath, 'rb'), 'text/csv')))
        print(f"  - Found: {filepath}")
    else:
        print(f"  - Missing: {filepath}")

if not files_to_upload:
    print("✗ No files found to upload!")
    exit(1)

print(f"\n  Uploading {len(files_to_upload)} files...")
try:
    response = requests.post(
        f"{BASE_URL}/analyze",
        files=files_to_upload,
        timeout=180
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✓ Analysis completed successfully!")
        print(f"\n  Session ID: {result.get('session_id', 'N/A')}")
        print(f"  Top KPIs: {len(result.get('top_kpis', []))} found")
        print(f"  Exploration Options: {len(result.get('options', []))} generated")
        print(f"  Data Gaps: {len(result.get('data_gaps', []))} detected")
        
        # Display KPIs
        if result.get('top_kpis'):
            print("\n  📊 TOP KPIs:")
            for kpi in result['top_kpis']:
                print(f"    - {kpi.get('label')}: {kpi.get('value')} ({kpi.get('trend')})")
        
        # Display Options
        if result.get('options'):
            print("\n  🎯 EXPLORATION OPTIONS:")
            for i, opt in enumerate(result['options'], 1):
                print(f"    {i}. [{opt.get('type')}] {opt.get('title')}")
                print(f"       Reason: {opt.get('reason')}")
                print(f"       Confidence: {opt.get('confidence')}")
        else:
            print("\n  ⚠️  NO OPTIONS GENERATED!")
            print("  This might be because:")
            print("    - LLM didn't return valid JSON")
            print("    - Options array is empty")
            print("    - Prompt didn't trigger option generation")
        
        # Display Data Gaps
        if result.get('data_gaps'):
            print(f"\n  🔍 DATA GAPS: {', '.join(result['data_gaps'])}")
        
        # Save full response for debugging
        with open('test_analysis_response.json', 'w') as f:
            json.dump(result, f, indent=2)
        print(f"\n  💾 Full response saved to: test_analysis_response.json")
        
    else:
        print(f"✗ Analysis failed with status {response.status_code}")
        print(f"  Error: {response.text}")
        exit(1)
        
except Exception as e:
    print(f"✗ Upload failed: {e}")
    import traceback
    traceback.print_exc()
    exit(1)
finally:
    # Close file handles
    for _, file_tuple in files_to_upload:
        file_tuple[1].close()

print("\n" + "=" * 60)
print("TEST COMPLETED SUCCESSFULLY!")
print("=" * 60)
print("\nYou can now:")
print("1. Open http://localhost:5173 in your browser")
print("2. Upload the same files")
print("3. See the KPI cards and exploration options")
print("=" * 60)
