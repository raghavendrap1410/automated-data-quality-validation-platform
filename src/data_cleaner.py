
import pandas as pd

df = pd.read_csv("data/customers.csv")

print("===== DUPLICATE DETECTION =====")

# Detect duplicate records
duplicates = df[df.duplicated(keep=False)]

print("\nDuplicate Records:")
print(duplicates)

# Count duplicate records
duplicate_count = df.duplicated().sum()

print("\nDuplicate Count:", duplicate_count)

# Remove duplicate records
cleaned_df = df.drop_duplicates()

print("\nRecords Before Cleaning:", len(df))
print("Records After Cleaning:", len(cleaned_df))

print("\n===== DUPLICATE DETECTION COMPLETED =====")

# Export cleaned dataset
cleaned_df.to_csv("data/cleaned_customers.csv", index=False)

print("\nCleaned dataset exported successfully!")