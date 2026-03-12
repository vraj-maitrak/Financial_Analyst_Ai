import pandas as pd
import os
from unified_data_layer import FinancialDataUnifier

DATASET_DIR = "../Dataset"

def check_df():
    files = {
        'expenses_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'expenses_data.csv'))},
        'pnl_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'pnl_data.csv'))},
        'sales_data.csv': {'type': 'tabular', 'data': pd.read_csv(os.path.join(DATASET_DIR, 'sales_data.csv'))}
    }
    unifier = FinancialDataUnifier(files)
    df = unifier.build_master_dataframe()
    print("\n" + "!"*40)
    print("MASTER DF SHAPE:", df.shape)
    print("MASTER DF COLUMNS:", df.columns.tolist())
    print("MASTER DF HEAD:\n", df.head())
    print("!"*40 + "\n")

if __name__ == "__main__":
    check_df()
