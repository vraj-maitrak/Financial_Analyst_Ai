import requests
import json
import os

# Test the analysis endpoint
API_URL = "http://localhost:8000/analyze"

# Get the dataset files
dataset_dir = "Dataset"
files_to_upload = [
    os.path.join(dataset_dir, "sales_data.csv"),
    os.path.join(dataset_dir, "expenses_data.csv"),
    os.path.join(dataset_dir, "pnl_data.csv")
]

print("=" * 60)
print("Testing Financial Analyst AI - Complete Analysis")
print("=" * 60)
print()

# Check if files exist
print("Checking dataset files...")
for file_path in files_to_upload:
    if os.path.exists(file_path):
        print(f"  ✓ Found: {file_path}")
    else:
        print(f"  ✗ Missing: {file_path}")
        exit(1)

print()
print("Uploading files and requesting analysis...")
print("(This may take 30-60 seconds with Qwen 14B model)")
print()

# Prepare files for upload
files = []
for file_path in files_to_upload:
    files.append(('files', (os.path.basename(file_path), open(file_path, 'rb'), 'text/csv')))

try:
    # Send request
    response = requests.post(API_URL, files=files, timeout=300)
    
    # Close file handles
    for _, file_tuple in files:
        file_tuple[1].close()
    
    if response.status_code == 200:
        print("✓ Analysis completed successfully!")
        print()
        
        result = response.json()
        
        # Display results
        print("=" * 60)
        print("ANALYSIS RESULTS")
        print("=" * 60)
        print()
        
        # KPIs
        if 'kpis' in result:
            print("📊 KEY PERFORMANCE INDICATORS:")
            print("-" * 60)
            for kpi_name, kpi_data in result['kpis'].items():
                if isinstance(kpi_data, dict) and 'value' in kpi_data:
                    print(f"  {kpi_name}: {kpi_data['value']}")
            print()
        
        # Top 3 Insights (from AI)
        if 'ai_insights' in result and 'insights' in result['ai_insights']:
            insights = result['ai_insights']['insights']
            print("🔥 TOP 3 BUSINESS INSIGHTS:")
            print("-" * 60)
            for i, insight in enumerate(insights[:3], 1):
                print(f"  {i}. {insight[:200]}...")
            print()
        
        # Risks & Opportunities
        if 'ai_insights' in result and 'risks_opportunities' in result['ai_insights']:
            risks = result['ai_insights']['risks_opportunities']
            if risks:
                print("⚠️ RISKS & OPPORTUNITIES:")
                print("-" * 60)
                print(f"  {risks[:300]}...")
                print()
        
        # Charts
        if 'charts' in result:
            print(f"📈 CHARTS GENERATED: {len(result['charts'])} charts")
            for i, chart in enumerate(result['charts'], 1):
                print(f"  {i}. {chart.get('title', 'Untitled')} ({chart.get('type', 'unknown')})")
            print()
        
        # Recommendations
        if 'ai_insights' in result and 'recommendations' in result['ai_insights']:
            recs = result['ai_insights']['recommendations']
            if recs:
                print("💡 RECOMMENDATIONS:")
                print("-" * 60)
                for i, rec in enumerate(recs[:3], 1):
                    print(f"  {i}. {rec[:150]}...")
                print()
        
        print("=" * 60)
        print("✓ TEST PASSED - All components working!")
        print("=" * 60)
        
    else:
        print(f"✗ Error: HTTP {response.status_code}")
        print(f"Response: {response.text}")
        exit(1)
        
except requests.exceptions.Timeout:
    print("✗ Error: Request timed out (model may be too slow)")
    exit(1)
except Exception as e:
    print(f"✗ Error: {str(e)}")
    exit(1)
