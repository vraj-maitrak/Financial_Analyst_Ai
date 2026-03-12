"""
Quick test to analyze Dataset files
"""
import requests
import os

API_URL = "http://localhost:8000/analyze"

# Get files from Dataset folder
dataset_folder = "Dataset"
files_to_upload = []

for filename in os.listdir(dataset_folder):
    if filename.endswith('.csv'):
        filepath = os.path.join(dataset_folder, filename)
        files_to_upload.append(('files', (filename, open(filepath, 'rb'), 'text/csv')))

print(f"📊 Uploading {len(files_to_upload)} files from Dataset folder...")
print("Files:", [f[1][0] for f in files_to_upload])
print("\n⏳ Analyzing with AI (this may take 15-30 seconds)...\n")

try:
    response = requests.post(API_URL, files=files_to_upload, timeout=120)
    
    # Close file handles
    for f in files_to_upload:
        f[1][1].close()
    
    if response.status_code == 200:
        result = response.json()
        
        print("=" * 60)
        print("✅ ANALYSIS COMPLETE!")
        print("=" * 60)
        
        print("\n📋 DATA OVERVIEW:")
        print(result.get('data_overview', 'N/A'))
        
        print("\n💡 KEY INSIGHTS:")
        insights = result.get('insights', [])
        if insights:
            for i, insight in enumerate(insights, 1):
                print(f"{i}. {insight}")
        else:
            print("No insights generated")
        
        print("\n🎯 RECOMMENDATIONS:")
        recommendations = result.get('recommendations', [])
        if recommendations:
            for i, rec in enumerate(recommendations, 1):
                print(f"{i}. {rec}")
        else:
            print("No recommendations generated")
        
        print("\n📈 CHARTS GENERATED:", len(result.get('charts', [])))
        
        print("\n⚠️ ASSUMPTIONS & LIMITATIONS:")
        print(result.get('assumptions', 'N/A'))
        
        print("\n" + "=" * 60)
        print("✅ Test completed successfully!")
        print("=" * 60)
        
    else:
        print(f"❌ Error: {response.status_code}")
        print(response.text)
        
except Exception as e:
    print(f"❌ Test failed: {e}")
    import traceback
    traceback.print_exc()
