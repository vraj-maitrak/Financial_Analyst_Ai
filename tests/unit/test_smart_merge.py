import pandas as pd
import os
from unified_data_layer import FinancialDataUnifier

DATASET_DIR = "../Dataset"

def test_smart_merge():
    files = {
        'expenses_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'expenses_data.csv'))},
        'pnl_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'pnl_data.csv'))},
        'sales_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'sales_data.csv'))}
    }
    
    unifier = FinancialDataUnifier(files)
    df = unifier.build_master_dataframe()
    
    print("\n" + "="*60)
    print("FINAL VERIFICATION")
    print("="*60)
    print(f"Total Revenue: ${df['revenue'].sum():,.0f}")
    print(f"Total Cost: ${df['cost'].sum():,.0f}")
    print(f"Total Profit: ${df['profit'].sum():,.0f}")
    print(f"Profit Margin: {(df['profit'].sum() / df['revenue'].sum() * 100):.1f}%")
    print("="*60)

if __name__ == "__main__":
    test_smart_merge()
