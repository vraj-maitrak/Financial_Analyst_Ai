import pandas as pd
import os
import numpy as np
from unified_data_layer import FinancialDataUnifier

DATASET_DIR = "../Dataset"

def diagnose_integrity():
    files = {
        'expenses_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'expenses_data.csv'))},
        'pnl_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'pnl_data.csv'))},
        'sales_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'sales_data.csv'))}
    }
    
    unifier = FinancialDataUnifier(files)
    df = unifier.build_master_dataframe()
    
    rev_sum = df["revenue"].sum()
    cost_sum = df["cost"].sum()
    profit_sum = df["profit"].sum()
    calc_profit = rev_sum - cost_sum
    
    with open("integrity_results.txt", "w") as f:
        f.write(f"Total Revenue: {rev_sum:,.2f}\n")
        f.write(f"Total Cost:    {cost_sum:,.2f}\n")
        f.write(f"Total Profit:  {profit_sum:,.2f}\n")
        f.write(f"Revenue - Cost: {calc_profit:,.2f}\n")
        f.write(f"Difference:    {abs(profit_sum - calc_profit):,.2f}\n")
        f.write(f"Columns: {df.columns.tolist()}\n")

if __name__ == "__main__":
    diagnose_integrity()
