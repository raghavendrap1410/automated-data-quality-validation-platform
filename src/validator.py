
import pandas as pd

df = pd.read_csv("data/customers.csv")

print("===== DATA VALIDATION REPORT =====")

# 1. Invalid Emails
invalid_email = df[
    df["Email"].notna() &
    ~df["Email"].str.match(
        r"^[\w.-]+@[\w.-]+\.\w+$",
        na=False
    )
]

print("\nInvalid Emails:")
print(invalid_email[["Customer_ID", "Email"]])

# 2. Missing Emails
missing_email = df[df["Email"].isna()]

print("\nMissing Emails:")
print(missing_email[["Customer_ID", "Email"]])

# 3. Invalid Age
invalid_age = df[(df["Age"] < 1) | (df["Age"] > 100)]

print("\nInvalid Age:")
print(invalid_age[["Customer_ID", "Age"]])

# 4. Negative Salary
negative_salary = df[df["Salary"] < 0]

print("\nNegative Salary:")
print(negative_salary[["Customer_ID", "Salary"]])

# 5. Invalid Phone
invalid_phone = df[
    ~df["Phone"].astype(str).str.match(r"^\d{10}$")
]

print("\nInvalid Phone Numbers:")
print(invalid_phone[["Customer_ID", "Phone"]])

print("\n===== VALIDATION COMPLETED =====")