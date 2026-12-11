
import pandas as pd

# Load customer dataset
file_path = "data/customers.csv"

df = pd.read_csv(file_path)

# Display first 5 records
print("CUSTOMER DATASET")
print(df.head())

# Display dataset information
print("\nDATASET INFORMATION")
print(df.info())

# Display total rows and columns
print("\nDATASET SHAPE")
print(df.shape)
