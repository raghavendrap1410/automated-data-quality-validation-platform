
import pandas as pd

df = pd.read_csv("data/customers.csv")

# 1. Completeness Score
total_cells = df.size
missing_cells = df.isnull().sum().sum()

completeness = (
    (total_cells - missing_cells) / total_cells
) * 100

# 2. Uniqueness Score
duplicate_count = df.duplicated().sum()

uniqueness = (
    (len(df) - duplicate_count) / len(df)
) * 100

# 3. Validity Score
valid_email = (
    df["Email"].notna() &
    df["Email"].str.match(
        r"^[\w.-]+@[\w.-]+\.\w+$",
        na=False
    )
)

valid_age = (df["Age"] >= 1) & (df["Age"] <= 100)

valid_salary = df["Salary"] >= 0

valid_phone = df["Phone"].astype(str).str.match(
    r"^\d{10}$"
)

valid_checks = (
    valid_email.sum()
    + valid_age.sum()
    + valid_salary.sum()
    + valid_phone.sum()
)

total_checks = len(df) * 4

validity = (valid_checks / total_checks) * 100

# 4. Overall Quality Score
quality_score = (
    completeness + uniqueness + validity
) / 3

print("\n===== DATA QUALITY REPORT =====")

print(f"Completeness Score: {completeness:.2f}%")
print(f"Uniqueness Score: {uniqueness:.2f}%")
print(f"Validity Score: {validity:.2f}%")

print(f"\nOverall Quality Score: {quality_score:.2f}%")

if quality_score >= 90:
    print("Quality Status: Excellent")
elif quality_score >= 75:
    print("Quality Status: Good")
elif quality_score >= 50:
    print("Quality Status: Needs Improvement")
else:
    print("Quality Status: Poor")

print("\n===== REPORT COMPLETED =====")
