
import pandas as pd

# Load dataset
df = pd.read_csv("data/customers.csv")

print("===== DATA PROFILING REPORT =====")

# 1. Total Records
print("\nTotal Records:", len(df))

# 2. Total Columns
print("Total Columns:", len(df.columns))

# 3. Missing Values
print("\nMissing Values:")
print(df.isnull().sum())

# 4. Duplicate Records
print("\nDuplicate Records:", df.duplicated().sum())

# 5. Data Types
print("\nData Types:")
print(df.dtypes)

# 6. Unique Values
print("\nUnique Values:")
print(df.nunique())

print("\n===== PROFILING COMPLETED =====")
