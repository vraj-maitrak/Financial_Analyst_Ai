import pandas as pd
import os
import numpy as np
from unified_data_layer import FinancialDataUnifier

DATASET_DIR = "../Dataset"

def diagnose_integrity():
    # Load raw data as it would be in the app
    files = {
        'expenses_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'expenses_data.csv'))},
        'pnl_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'pnl_data.csv'))},
        'sales_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'sales_data.csv'))}
    }
    
    unifier = FinancialDataUnifier(files)
    df = unifier.build_master_dataframe()
    
    print("\n" + "="*60)
    print("DATA INTEGRITY DIAGNOSIS")
    print("="*60)
    
    rev_sum = df["revenue"].sum()
    cost_sum = df["cost"].sum()
    profit_sum = df["profit"].sum()
    calc_profit = rev_sum - cost_sum
    
    print(f"Total Revenue: {rev_sum:,.2f}")
    print(f"Total Cost:    {cost_sum:,.2f}")
    print(f"Total Profit:  {profit_sum:,.2f}")
    print(f"Revenue - Cost: {calc_profit:,.2f}")
    print(f"Difference:    {abs(profit_sum - calc_profit):,.2f}")
    print("-" * 60)
    print("COLUMNS IN MASTER_DF:", df.columns.tolist())
    
    if "profit_margin" in df.columns:
        print(f"Average Profit Margin: {df['profit_margin'].mean():.2f}%")
        print(f"Max Profit Margin:     {df['profit_margin'].max():.2f}%")
    
    print("="*60 + "\n")

if __name__ == "__main__":
    diagnose_integrity()
