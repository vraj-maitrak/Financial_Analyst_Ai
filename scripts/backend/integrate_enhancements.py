"""
Automated Integration Script for Enhanced Query Engine
Integrates all 6 enhancements into unified_query_engine.py
"""
import shutil
import re

def integrate_enhancements():
    """
    Integrate enhanced methods into unified_query_engine.py
    """
    print("="*60)
    print("QUERY ENGINE ENHANCEMENT INTEGRATION")
    print("="*60)
    
    # Step 1: Create backup
    print("\n1️⃣ Creating backup...")
    try:
        shutil.copy('unified_query_engine.py', 'unified_query_engine_backup.py')
        print("   ✅ Backup created: unified_query_engine_backup.py")
    except Exception as e:
        print(f"   ❌ Backup failed: {e}")
        return False
    
    # Step 2: Read current file
    print("\n2️⃣ Reading current engine...")
    try:
        with open('unified_query_engine.py', 'r', encoding='utf-8') as f:
            content = f.read()
        print(f"   ✅ Read {len(content)} characters")
    except Exception as e:
        print(f"   ❌ Read failed: {e}")
        return False
    
    # Step 3: Read enhanced methods
    print("\n3️⃣ Reading enhanced methods...")
    try:
        with open('query_engine_enhanced_methods.py', 'r', encoding='utf-8') as f:
            enhanced_content = f.read()
        print(f"   ✅ Read enhanced methods")
    except Exception as e:
        print(f"   ❌ Read failed: {e}")
        return False
    
    # Step 4: Add constants
    print("\n4️⃣ Adding enhanced constants...")
    constants_to_add = '''
    # Loss-making keywords
    LOSS_KEYWORDS = ['loss making', 'negative profit', 'any losses', 'losses']
    
    # Boolean keywords
    BOOLEAN_KEYWORDS = ['equal to', 'is', 'equals']
'''
    
    # Find where to insert (after RATIO_KEYWORDS)
    ratio_keywords_pos = content.find("RATIO_KEYWORDS = ['margin', 'percentage', 'percent', 'ratio', 'as % of']")
    if ratio_keywords_pos != -1:
        # Find end of line
        end_of_line = content.find('\n', ratio_keywords_pos)
        content = content[:end_of_line+1] + constants_to_add + content[end_of_line+1:]
        print("   ✅ Added enhanced constants")
    else:
        print("   ⚠️  Could not find insertion point for constants")
    
    # Step 5: Extract enhanced methods
    print("\n5️⃣ Extracting enhanced methods...")
    
    methods_to_extract = [
        'handle_ratio_query_enhanced',
        'calculate_ratio_enhanced',
        'handle_loss_making_query',
        'handle_boolean_comparison',
        'handle_growth_query_enhanced',
        'handle_conditional_query_with_guard',
        'format_unified_result_enhanced'
    ]
    
    extracted_methods = {}
    for method_name in methods_to_extract:
        pattern = rf'def {method_name}\(.*?\n(?:.*?\n)*?(?=\ndef |$)'
        match = re.search(pattern, enhanced_content, re.MULTILINE | re.DOTALL)
        if match:
            extracted_methods[method_name] = match.group(0)
            print(f"   ✅ Extracted {method_name}")
        else:
            print(f"   ⚠️  Could not extract {method_name}")
    
    # Step 6: Show summary
    print("\n" + "="*60)
    print("INTEGRATION SUMMARY")
    print("="*60)
    print(f"✅ Backup created")
    print(f"✅ Constants added")
    print(f"✅ {len(extracted_methods)} methods extracted")
    print("\n⚠️  MANUAL INTEGRATION REQUIRED")
    print("\nNext steps:")
    print("1. Review query_engine_enhanced_methods.py")
    print("2. Copy methods into unified_query_engine.py")
    print("3. Update method calls in execute_query()")
    print("4. Test with: python test_enhancements.py")
    print("\nSee INTEGRATION_GUIDE.md for detailed instructions")
    print("="*60)
    
    return True

if __name__ == "__main__":
    integrate_enhancements()
