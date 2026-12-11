
import pandas as pd
import pymysql

try:
    # Connect to MySQL
    connection = pymysql.connect(
        host="localhost",
        user="root",
        password="Raghu@2004",
        database="data_quality_db",
        port=3306
    )

    print("MySQL Connection Successful!")

    # Load CSV dataset
    df = pd.read_csv("data/customers.csv")

    # Replace missing values with None
    df = df.astype(object).where(pd.notna(df), None)

    cursor = connection.cursor()

    # Insert query
    query = """
    INSERT INTO customers
    (Customer_ID, Customer_Name, Email, Phone, Age, City, Salary)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    """

    # Insert records
    for row in df.itertuples(index=False, name=None):
        cursor.execute(query, row)

    # Save changes
    connection.commit()

    print("Data Inserted Successfully!")
    print("Total Records Inserted:", len(df))

    cursor.close()
    connection.close()

except Exception as e:
    print("Error:", e)
