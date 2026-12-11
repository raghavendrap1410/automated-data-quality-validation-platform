
import pandas as pd
import pymysql

try:
    connection = pymysql.connect(
        host="localhost",
        user="root",
        password="Raghu@2004",
        database="data_quality_db",
        port=3306
    )

    print("Database Connected Successfully!")

    # Fetch customer records
    query = "SELECT * FROM customers"

    df = pd.read_sql(query, connection)

    print("\n===== MYSQL CUSTOMER DATA =====")

    print(df)

    print("\nTotal Records:", len(df))

    connection.close()

except Exception as e:
    print("Error:", e)
