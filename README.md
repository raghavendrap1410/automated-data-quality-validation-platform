
# Automated Data Quality & Validation Platform

## Project Overview
A Python-based platform that automatically analyzes, validates, cleans, and monitors datasets using an interactive Streamlit dashboard and MySQL database.

## Features
- CSV and Excel file upload
- Automated data profiling
- Missing value detection
- Invalid email validation
- Age and salary validation
- Duplicate record detection and removal
- Data quality score calculation
- Interactive data visualization
- Customer search and filtering
- CSV and Excel report downloads
- MySQL database integration
- Duplicate-safe database insertion

## Technologies Used
- Python
- Pandas
- NumPy
- Streamlit
- MySQL
- PyMySQL
- SQLAlchemy
- Matplotlib
- Seaborn
- Excel

## Project Structure
- data/ - Sample datasets
- src/ - Python modules
- reports/ - Generated reports
- screenshots/ - Dashboard screenshots
- tests/ - Testing files
- app.py - Streamlit application

## How to Run

1. Clone the repository.
2. Install dependencies:

pip install -r requirements.txt

3. Configure MySQL credentials in .streamlit/secrets.toml.
4. Run the application:

streamlit run app.py

## Project Outcome
Built an interactive data quality platform that identifies data issues, removes duplicate records, calculates quality scores, and stores validated customer records in MySQL.

