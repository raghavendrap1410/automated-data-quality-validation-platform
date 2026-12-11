
import streamlit as st
import pandas as pd
import pymysql
from streamlit_option_menu import option_menu
from io import BytesIO
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from datetime import datetime
import plotly.express as px
from reportlab.platypus import Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from html import escape

# Dataset Metadata Table Setup

def create_metadata_table():

    connection = None
    cursor = None

    try:
        connection = pymysql.connect(
            host=st.secrets["mysql"]["host"],
            user=st.secrets["mysql"]["user"],
            password=st.secrets["mysql"]["password"],
            database=st.secrets["mysql"]["database"],
            port=st.secrets["mysql"]["port"]
        )

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dataset_metadata (
                dataset_id INT AUTO_INCREMENT PRIMARY KEY,
                dataset_name VARCHAR(255) NOT NULL,
                table_name VARCHAR(255) NOT NULL UNIQUE,
                total_records INT DEFAULT 0,
                total_columns INT DEFAULT 0,
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

    except Exception as e:
        st.error(f"Metadata Database Error: {e}")

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# Page Configuration
st.set_page_config(
    page_title="Data Quality Platform",
    page_icon="📊",
    layout="wide"
)

# ==========================================
# PROFESSIONAL CENTER POPUP
# ==========================================

@st.dialog("Notification", width="small")
def show_message_popup(message, message_type="success"):

    popup_config = {
        "success": {
            "title": "Success!",
            "icon": "✅"
        },
        "error": {
            "title": "Something Went Wrong!",
            "icon": "❌"
        },
        "warning": {
            "title": "Warning!",
            "icon": "⚠️"
        },
        "info": {
            "title": "Information",
            "icon": "ℹ️"
        }
    }

    config = popup_config.get(
        message_type,
        popup_config["info"]
    )

    st.markdown(
        f"## {config['icon']} {config['title']}"
    )

    if message_type == "success":
        st.success(message)

    elif message_type == "error":
        st.error(message)

    elif message_type == "warning":
        st.warning(message)

    else:
        st.info(message)

    st.divider()

    if st.button(
        "OK",
        type="primary",
        use_container_width=True,
        key="message_popup_ok"
    ):
        st.rerun()


import re
import uuid


def save_dataset_to_mysql(uploaded_df, filename):

    connection = None
    cursor = None

    try:
        if uploaded_df.empty:
            return False, "Dataset is empty."

        if len(uploaded_df.columns) == 0:
            return False, "Dataset has no columns."

        connection = pymysql.connect(
            host=st.secrets["mysql"]["host"],
            user=st.secrets["mysql"]["user"],
            password=st.secrets["mysql"]["password"],
            database=st.secrets["mysql"]["database"],
            port=st.secrets["mysql"]["port"]
        )

        cursor = connection.cursor()

        # Generate a safe and unique table name
        safe_name = re.sub(
            r"[^a-zA-Z0-9]+",
            "_",
            filename.rsplit(".", 1)[0]
        ).strip("_").lower()

        if not safe_name:
            safe_name = "dataset"

        safe_name = safe_name[:40]

        table_name = (
            f"dataset_{safe_name}_{uuid.uuid4().hex[:8]}"
        )

        # Prepare safe and unique column names
        column_names = []
        used_names = set()

        for index, column in enumerate(uploaded_df.columns):

            safe_column = re.sub(
                r"[^a-zA-Z0-9_]+",
                "_",
                str(column)
            ).strip("_")

            if not safe_column:
                safe_column = f"column_{index + 1}"

            if safe_column[0].isdigit():
                safe_column = f"col_{safe_column}"

            safe_column = safe_column[:50]

            original_name = safe_column
            counter = 1

            while safe_column.lower() in used_names:
                suffix = f"_{counter}"
                safe_column = (
                    original_name[:50 - len(suffix)] + suffix
                )
                counter += 1

            used_names.add(safe_column.lower())
            column_names.append(safe_column)

        # Generate a unique internal ID column
        id_column = "platform_row_id"

        while id_column.lower() in used_names:
            id_column += "_"

        # Create MySQL table
        sql_columns = []

        for column in column_names:
            sql_columns.append(f"`{column}` LONGTEXT")

        create_query = f"""
            CREATE TABLE `{table_name}` (
                `{id_column}` INT AUTO_INCREMENT PRIMARY KEY,
                {", ".join(sql_columns)}
            )
        """

        cursor.execute(create_query)

        # Prepare dataset records
        column_list = ", ".join(
            f"`{column}`" for column in column_names
        )

        placeholders = ", ".join(
            ["%s"] * len(column_names)
        )

        insert_query = f"""
            INSERT INTO `{table_name}` ({column_list})
            VALUES ({placeholders})
        """

        mysql_df = uploaded_df.copy()
        mysql_df.columns = column_names

        mysql_df = mysql_df.astype(object).where(
            pd.notna(mysql_df),
            None
        )

        rows = []

        for row in mysql_df.itertuples(index=False, name=None):

            clean_row = []

            for value in row:

                if hasattr(value, "item"):
                    value = value.item()

                if pd.isna(value):
                    value = None

                clean_row.append(value)

            rows.append(tuple(clean_row))

        if rows:
            cursor.executemany(insert_query, rows)

        # Save dataset metadata
        cursor.execute(
            """
            INSERT INTO dataset_metadata
            (dataset_name, table_name, total_records, total_columns)
            VALUES (%s, %s, %s, %s)
            """,
            (
                filename,
                table_name,
                len(uploaded_df),
                len(uploaded_df.columns)
            )
        )

        connection.commit()

        return True, table_name

    except Exception as e:

        if connection:
            connection.rollback()

        return False, str(e)

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# Load Active Dataset from MySQL

def load_active_dataset():

    connection = None

    try:
        table_name = st.session_state.get("active_dataset_table")

        if not table_name:
            return None

        # Validate table name before using it in SQL
        if not re.fullmatch(r"[a-zA-Z0-9_]+", table_name):
            raise ValueError("Invalid dataset table name.")

        connection = pymysql.connect(
            host=st.secrets["mysql"]["host"],
            user=st.secrets["mysql"]["user"],
            password=st.secrets["mysql"]["password"],
            database=st.secrets["mysql"]["database"],
            port=st.secrets["mysql"]["port"]
        )

        query = f"SELECT * FROM `{table_name}`"

        dataset_df = pd.read_sql(query, connection)

        # Remove the first automatically generated internal ID column
        if not dataset_df.empty and len(dataset_df.columns) > 0:
            dataset_df = dataset_df.iloc[:, 1:]

        return dataset_df

    except Exception as e:
        show_message_popup(
            "Unable to connect to database.",
            "error"
        )
        return None

    finally:
        if connection:
            connection.close()


# ==========================================
# THEME CONFIGURATION
# ==========================================

if "theme" not in st.session_state:
    st.session_state.theme = "Dark"

if "theme_selector" not in st.session_state:
    st.session_state.theme_selector = (
        "🌙 Dark" if st.session_state.theme == "Dark"
        else "☀️ Light"
    )

theme = st.session_state.theme

def change_theme():
    st.session_state.theme = (
        "Dark"
        if st.session_state.theme_selector == "🌙 Dark"
        else "Light"
    )


# ==========================================
# GLOBAL THEME CSS
# ==========================================
# Initialize Theme
if "theme" not in st.session_state:
    st.session_state.theme = "Dark"


# Theme Change Function
def change_theme():
    selected_theme = st.session_state.theme_radio_selector

    if selected_theme == "☀️ Light":
        st.session_state.theme = "Light"
    else:
        st.session_state.theme = "Dark"


theme = st.session_state.theme

if theme == "Dark":

    st.markdown("""
    <style>

    /* Full Website Black Background */
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"],
    section.main {
        background: #000000 !important;
        color: #FFFFFF !important;
    }

    /* Sidebar Black */
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div,
    [data-testid="stSidebarContent"] {
        background: #000000 !important;
    }

    [data-testid="stSidebar"] {
        border-right: 1px solid #273449 !important;
    }

    [data-testid="stSidebar"] * {
        color: #FFFFFF;
    }

    </style>
    """, unsafe_allow_html=True)




else:

    st.markdown("""
    <style>

    /* ================================= */
    /* PROFESSIONAL LIGHT THEME          */
    /* ================================= */

    /* Main Website Background */
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background: #F8FAFC !important;
        color: #0F172A !important;
    }

    [data-testid="stMainBlockContainer"] {
        background: transparent !important;
    }

    /* Sidebar */
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div,
    [data-testid="stSidebarContent"] {
        background: #FFFFFF !important;
    }

    [data-testid="stSidebar"] {
        border-right: 1px solid #E2E8F0 !important;
    }

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label {
        color: #1E293B !important;
    }

    /* Headings */
    h1, h2, h3 {
        color: #0F172A !important;
        font-weight: 700 !important;
    }

    /* Normal Text */
    p, label, [data-testid="stMarkdownContainer"] {
        color: #334155;
    }

    /* Metric Cards */
    [data-testid="stMetric"] {
        background: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        padding: 22px !important;
        border-radius: 14px !important;
        box-shadow: 0 3px 12px rgba(15,23,42,0.04);
    }

    [data-testid="stMetricLabel"] {
        color: #64748B !important;
    }

    [data-testid="stMetricValue"] {
        color: #2563EB !important;
        font-weight: 700 !important;
    }

    /* Buttons */
    .stButton > button,
    .stDownloadButton > button {
        background: #2563EB !important;
        color: #FFFFFF !important;
        border: 1px solid #2563EB !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
        transition: 0.2s ease;
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        background: #1D4ED8 !important;
        border-color: #1D4ED8 !important;
        color: #FFFFFF !important;
    }

    /* Input Fields */
    .stTextInput input,
    .stNumberInput input,
    .stDateInput input,
    .stTextArea textarea {
        background: #FFFFFF !important;
        color: #0F172A !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 8px !important;
    }

    .stTextInput label,
    .stNumberInput label,
    .stSelectbox label,
    .stDateInput label,
    .stTextArea label {
        color: #334155 !important;
        font-weight: 600 !important;
    }

    /* Select Box */
    [data-testid="stSelectbox"] div[data-baseweb="select"] {
        background: #FFFFFF !important;
    }

    /* File Uploader */
    [data-testid="stFileUploaderDropzone"] {
        background: #FFFFFF !important;
        border: 1px dashed #94A3B8 !important;
        border-radius: 12px !important;
    }

    [data-testid="stFileUploaderDropzoneInstructions"],
    [data-testid="stFileUploaderDropzoneInstructions"] *,
    [data-testid="stFileUploader"] label,
    [data-testid="stFileUploader"] label p {
        color: #334155 !important;
        -webkit-text-fill-color: #334155 !important;
    }

    .stFileUploader button {
        background: #2563EB !important;
        color: #FFFFFF !important;
    }

    [data-testid="stFileUploaderFile"],
    [data-testid="stFileUploaderFile"] * {
        color: #334155 !important;
        -webkit-text-fill-color: #334155 !important;
    }

    /* DataFrame */
    [data-testid="stDataFrame"] {
        background: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }

    /* Plotly Charts */
    [data-testid="stPlotlyChart"] {
        background: #FFFFFF !important;
        border: 1px solid #E2E8F0 !important;
        border-radius: 14px !important;
        overflow: hidden !important;
    }

    /* Light Theme Selector Fix */
    div[data-testid="stSegmentedControl"] {
        background-color: #E2E8F0 !important;
        padding: 5px !important;
        border-radius: 30px !important;
    }

    div[data-testid="stSegmentedControl"] button {
        border-radius: 25px !important;
        border: 1px solid #CBD5E1 !important;
        font-weight: 600 !important;
    }

    /* Unselected option */
    div[data-testid="stSegmentedControl"] button:not([aria-pressed="true"]),
    div[data-testid="stSegmentedControl"] button:not([aria-pressed="true"]) * {
        background-color: #FFFFFF !important;
        color: #1F2937 !important;
        -webkit-text-fill-color: #1F2937 !important;
        opacity: 1 !important;
    }

    /* Selected option */
    div[data-testid="stSegmentedControl"] button[aria-pressed="true"],
    div[data-testid="stSegmentedControl"] button[aria-pressed="true"] * {
        background-color: #2563EB !important;
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        opacity: 1 !important;
    }

    
    /* ================================= */
    /* LIGHT THEME TEXT VISIBILITY FIX   */
    /* ================================= */

    /* General Text */
    [data-testid="stMarkdownContainer"],
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] span {
        color: #1E293B !important;
    }

    /* Success Messages and Alerts */
    [data-testid="stAlert"],
    [data-testid="stAlert"] p,
    [data-testid="stAlert"] span {
        color: #166534 !important;
    }

    /* All Blue Buttons - White Text */
    .stButton > button,
    .stButton > button *,
    .stDownloadButton > button,
    .stDownloadButton > button *,
    .stFileUploader button,
    .stFileUploader button * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }

    /* Button Text Visibility */
    .stButton > button p,
    .stDownloadButton > button p {
        font-weight: 600 !important;
    }

    /* Chart Axis Labels */
    [data-testid="stPlotlyChart"] {
        color: #1E293B !important;
    }

    /* Success Message Visibility */

    [data-testid="stAlert"][kind="success"] {
        background-color: #DCFCE7 !important;
        border: 1px solid #86EFAC !important;
    }

    [data-testid="stAlert"][kind="success"] * {
        color: #166534 !important;
        -webkit-text-fill-color: #166534 !important;
    }

    /* Success and Alert Message Text */
    [data-testid="stAlert"],
    [data-testid="stAlert"] *,
    [role="alert"],
    [role="alert"] * {
        color: #166534 !important;
        -webkit-text-fill-color: #166534 !important;
    }

    /* Success message background */
    [data-testid="stAlert"] {
        background-color: #DCFCE7 !important;
    }

    /* Dashboard HTML header text */
    .stMarkdown h1,
    .stMarkdown h2,
    .stMarkdown h3,
    .stMarkdown p {
        opacity: 1 !important;
    }

    </style>
    """, unsafe_allow_html=True)



# ==========================================
# SIDEBAR NAVIGATION
# ==========================================

menu_key = (
    "main_menu_platform"
    if st.session_state.get("platform_open", False)
    else "main_menu_upload"
)


with st.sidebar:

    selected = option_menu(
        menu_title="Data Quality Platform",

        options=[
            "Upload Dataset",
            "Dashboard",
            "Data Analysis",
            "Data Cleaning",
            "Database"
        ],

        icons=[
            "cloud-upload",
            "house",
            "bar-chart",
            "tools",
            "database"
        ],

        menu_icon="clipboard-data",

        default_index=(
            1 if st.session_state.get("platform_open", False) else 0
        ),

        key=f"{menu_key}_{theme.lower()}",

        styles={
            "container": {
                "padding": "5px",
                "margin": "0px",
                "border-radius": "0px",
                "background-color": (
                    "#000000" if theme == "Dark" else "#FFFFFF"
                ),
                "border": "none"
            },

            "icon": {
                "color": (
                    "#FFFFFF" if theme == "Dark" else "#1F2937"
                ),
                "font-size": "18px"
            },

            "menu-title": {
                "color": (
                    "#FFFFFF" if theme == "Dark" else "#000000"
                ),
                "font-size": "30px",
                "font-weight": "700"
            },

            "nav-link": {
                "color": (
                    "#FFFFFF" if theme == "Dark" else "#000000"
                ),
                "background-color": (
                    "#000000" if theme == "Dark" else "#FFFFFF"
                ),
                "font-size": "16px",
                "font-weight": "700",
                "margin": "5px 0",
                "border-radius": "10px"
            },

            "nav-link-selected": {
                "color": "#FFFFFF",
                "background-color": "#2563EB",
                "font-weight": "600"
            }
        }
    )

    st.divider()

    # Theme Selector
    st.radio(
        "Theme",
        options=["☀️ Light", "🌙 Dark"],
        index=0 if theme == "Light" else 1,
        horizontal=True,
        key="theme_radio_selector",
        label_visibility="collapsed",
        on_change=change_theme
    )


# ==========================================
# CREATE METADATA TABLE
# ==========================================

# Create Metadata Table
create_metadata_table()

# Upload Dataset Page
if selected == "Upload Dataset":

    st.title("📂 Upload Your Dataset")

    st.write(
        "Upload your CSV or Excel dataset to start "
        "the Automated Data Quality Platform."
    )

    uploaded_file = st.file_uploader(
        "Choose your dataset",
        type=["csv", "xlsx"],
        key="main_dataset_upload"
    )

    if uploaded_file is not None:

        try:
            uploaded_file.seek(0)

            if uploaded_file.name.lower().endswith(".csv"):
                try:
                    uploaded_df = pd.read_csv(
                        uploaded_file,
                        encoding="utf-8"
                    )
                except UnicodeDecodeError:
                    uploaded_file.seek(0)
                    uploaded_df = pd.read_csv(
                        uploaded_file,
                        encoding="latin1"
                    )
            else:
                uploaded_df = pd.read_excel(uploaded_file)

            if uploaded_df.empty:
                show_message_popup(
                    "Please upload a dataset first.",
                    "warning"
                )

            else:
                st.markdown("""
                <div style="
                    background-color:#DCFCE7;
                    color:#166534;
                    padding:14px 18px;
                    border-radius:10px;
                    border:1px solid #86EFAC;
                    font-size:16px;
                    font-weight:700;
                ">
                    Dataset loaded successfully! Preview your dataset below.
                </div>
                """, unsafe_allow_html=True)

                st.subheader("Dataset Preview")

                st.dataframe(
                    uploaded_df.head(10),
                    use_container_width=True
                )

                col1, col2, col3 = st.columns(3)

                col1.metric("Total Records", len(uploaded_df))
                col2.metric("Total Columns", len(uploaded_df.columns))
                missing_values = (
                    uploaded_df.isnull()
                    | uploaded_df.astype("string").apply(
                        lambda column: column.str.strip().eq("")
                    )
                ).sum().sum()

                col3.metric(
                    "Missing Values",
                    int(missing_values)
                )

                st.session_state["uploaded_df"] = uploaded_df
                st.session_state["uploaded_filename"] = uploaded_file.name

                st.markdown(
                f"""
                <div style="
                    background-color: #DBEAFE;
                    color: #1E3A8A;
                    padding: 12px 16px;
                    border-radius: 8px;
                    border: 1px solid #93C5FD;
                    font-weight: 600;
                ">
                    📄 Uploaded File: {uploaded_file.name}
                </div>
                """,
                unsafe_allow_html=True
            )


                st.divider()

                st.subheader("Save Dataset to MySQL")

                if st.button(
                    "Save Dataset & Open Platform",
                    type="primary",
                    key="save_dataset_open_platform"
                ):

                    with st.spinner("Saving dataset to MySQL..."):

                        success, result = save_dataset_to_mysql(
                            uploaded_df,
                            uploaded_file.name
                        )

                    if success:

                        st.session_state["active_dataset_table"] = result
                        st.session_state["active_dataset_name"] = uploaded_file.name
                        st.session_state["platform_open"] = True

                        # Navigate to Dashboard

                        show_message_popup(
                            "Dataset saved successfully!",
                            "success"
                        )

                    else:
                        st.error(f"MySQL Save Error: {result}")


        except Exception as e:
            st.error(f"Dataset Upload Error: {e}")

# Get Current Theme
theme = st.session_state.get("theme", "Dark")


# Load Active Dataset

df = load_active_dataset()

if df is None:
    df = pd.DataFrame()

if (
    df.empty
    and selected != "Upload Dataset"
    and not st.session_state.get("platform_open", False)
):
    st.warning("Please upload and save a dataset first.")


# Calculate Dataset Metrics

total_records = len(df)
total_columns = len(df.columns)

missing_values = int(df.isnull().sum().sum())

duplicate_records = int(df.duplicated().sum())


if selected == "Dashboard" and st.session_state.get("platform_open", False):

    if df.empty:
        st.warning("Please upload and save a dataset first.")

    else:
        st.markdown("""
        <div style="padding:25px;border-radius:16px;background:linear-gradient(120deg,#0F766E,#164E63);margin-bottom:25px;">
            <h1 style="color:#FFFFFF;margin:0;">Welcome to Data Quality Dashboard</h1>
            <p style="color:#0F172A;font-weight:600;">Automated Data Quality & Validation Platform</p>
            <p style="color:#0F172A;font-size:14px;font-weight:600;">Monitor • Analyze • Clean • Validate</p>
        </div>
        """, unsafe_allow_html=True)

        # Missing Values Calculation
        dashboard_missing_mask = (
            df.isnull()
            | df.astype("string").apply(
                    lambda column: column.str.strip().eq("")
                )
            )
        
        dashboard_missing_values = int(
             dashboard_missing_mask.sum().sum()
        )

        # Dashboard KPI Cards
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric(
                label="📁 Total Records",
                value=total_records,
                help="Total number of records in dataset"
            )

        with col2:
            st.metric(
                label="📊 Total Columns",
                value=total_columns,
                help="Total number of dataset columns"
            )

        with col3:
            st.metric(
                label="⚠️ Missing Values",
                value=dashboard_missing_values,
                help="Number of missing data cells"
            )

        with col4:
            st.metric(
                label="🔁 Duplicate Records",
                value=duplicate_records,
                help="Number of duplicate rows"
            )

        st.divider()

        st.subheader("🎯 Overall Data Quality Score")

        total_cells = df.size
        missing_count = dashboard_missing_values

        completeness_score = (
            ((total_cells - missing_count) / total_cells) * 100
            if total_cells > 0 else 0
        )

        uniqueness_score = (
            ((len(df) - duplicate_records) / len(df)) * 100
            if len(df) > 0 else 0
        )

        quality_score = round(
            min(100, max(0, (completeness_score + uniqueness_score) / 2)),
            2
        )

        st.progress(quality_score / 100)

        st.metric(
            "Data Quality Score",
            f"{quality_score}%"
        )

        if quality_score >= 90:
            st.markdown("""
            <div style="
                background-color:#DCFCE7;
                color:#166534;
                padding:14px 18px;
                border-radius:10px;
                border:1px solid #86EFAC;
                font-size:16px;
                font-weight:700;
            ">
                Excellent Data Quality
            </div>
            """, unsafe_allow_html=True)
        elif quality_score >= 75:
            st.info("Good Data Quality")
        elif quality_score >= 50:
            st.warning("Average Data Quality")
        else:
            st.error("Poor Data Quality")

        st.divider()
        st.subheader("📈 Quality Score Breakdown")

        score_col1, score_col2 = st.columns(2)

        with score_col1:
            st.write("Completeness")
            st.progress(completeness_score / 100)
            st.metric("Completeness Score", f"{completeness_score:.2f}%")

        with score_col2:
            st.write("Uniqueness")
            st.progress(uniqueness_score / 100)
            st.metric("Uniqueness Score", f"{uniqueness_score:.2f}%")

        st.divider()
        st.subheader("📊 Records Overview")

        records_data = pd.DataFrame({
            "Category": ["Total Records", "Cleaned Records", "Duplicates"],
            "Count": [
                len(df),
                len(df.drop_duplicates()),
                duplicate_records
            ]
        })

        fig = px.bar(
            records_data,
            x="Category",
            y="Count",
            color="Category",
            template="plotly_dark" if theme == "Dark" else "plotly_white"
        )

        fig.update_layout(
            title=None,
            showlegend=False,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=20, r=20, t=20, b=20),
            height=350,

            font=dict(
                color="#F8FAFC" if theme == "Dark" else "#1F2937",
                size=13
            ),

            xaxis=dict(
                tickfont=dict(
                    color="#F8FAFC" if theme == "Dark" else "#1F2937"
                ),
                title_font=dict(
                    color="#F8FAFC" if theme == "Dark" else "#1F2937"
                ),
                gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
            ),

            yaxis=dict(
                tickfont=dict(
                    color="#F8FAFC" if theme == "Dark" else "#1F2937"
                ),
                title_font=dict(
                    color="#F8FAFC" if theme == "Dark" else "#1F2937"
                ),
                gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
            )
        )

        fig.update_traces(
            marker_line_width=0,
            width=0.55
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.divider()
        st.subheader("⚠️ Missing Values Analysis")

        missing_data = dashboard_missing_mask.sum()
        missing_data = missing_data[missing_data > 0]

        if not missing_data.empty:
            missing_chart = missing_data.reset_index()
            missing_chart.columns = ["Column", "Missing Count"]

            fig = px.bar(
                missing_chart,
                x="Column",
                y="Missing Count",
                color="Column",
                template="plotly_dark" if theme == "Dark" else "plotly_white"
            )

            fig.update_layout(
                title=None,
                showlegend=False,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=20, r=20, t=20, b=20),
                height=350,

                font=dict(
                    color="#F8FAFC" if theme == "Dark" else "#1F2937",
                    size=13
                ),

                xaxis=dict(
                    tickfont=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937"
                    ),
                    title_font=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937"
                    ),
                    gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
                ),

                yaxis=dict(
                    tickfont=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937"
                    ),
                    title_font=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937"
                    ),
                    gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
                )
            )

            fig.update_traces(
                marker_line_width=0,
                width=0.55
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )
            st.dataframe(
                missing_chart,
                use_container_width=True
            )
        else:
            st.success("No missing values found!")


        st.divider()
        st.subheader("📋 Dataset Information")

        info_col1, info_col2 = st.columns(2)

        with info_col1:
            st.write("**Dataset Details**")
            st.write("Rows:", df.shape[0])
            st.write("Columns:", df.shape[1])
            st.write(
                "Memory Usage:",
                f"{df.memory_usage(deep=True).sum() / 1024:.2f} KB"
            )

        with info_col2:
            st.write("**Column Information**")

            column_info = pd.DataFrame({
                "Column Name": df.columns,
                "Data Type": df.dtypes.astype(str).values,
                "Unique Values": df.nunique().values
            })

            st.dataframe(
                column_info,
                use_container_width=True
            )

        st.divider()

        # Dataset Preview
        st.subheader("Dataset Preview")
        st.dataframe(df, use_container_width=True)

        # Data Types
        st.subheader("Column Data Types")
        st.write(df.dtypes)


elif selected == "Data Analysis" and st.session_state.get("platform_open", False):

    if df.empty:
        st.warning("Please upload and save a dataset first.")

    else:

        st.title("📈 Data Analysis")

        st.write(
            "Explore and analyze your uploaded dataset."
        )

        analysis_df = df.copy()

        
        # Convert numeric-looking columns automatically
        for column in analysis_df.columns:

            original_column = analysis_df[column]

            non_empty_mask = (
                original_column.notna()
                & original_column.astype("string").str.strip().ne("")
            )

            converted_column = pd.to_numeric(
                original_column,
                errors="coerce"
            )

            if (
                non_empty_mask.any()
                and converted_column[non_empty_mask].notna().all()
            ):
                analysis_df[column] = converted_column


        st.divider()
        st.subheader("📊 Dataset Summary")

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(
                "Total Records",
                len(analysis_df)
            )

        with col2:
            st.metric(
                "Total Columns",
                len(analysis_df.columns)
            )

        with col3:
            st.metric(
                "Numeric Columns",
                len(
                    analysis_df.select_dtypes(
                        include="number"
                    ).columns
                )
            )

        st.divider()
        st.subheader("Data Visualization")

        # Categorical Column Distribution

        categorical_columns = analysis_df.select_dtypes(
            include=["object", "category"]
        ).columns

        if len(categorical_columns) > 0:

            selected_column = st.selectbox(
                "Select Column for Distribution",
                categorical_columns,
                key="analysis_category_column"
            )

            category_counts = (
                analysis_df[selected_column]
                .astype(str)
                .value_counts()
                .head(10)
            )

            st.subheader(
                f"Distribution by {selected_column}"
            )

            category_summary = category_counts.reset_index()
            category_summary.columns = [
                selected_column,
                "Record Count"
            ]

            
            fig = px.bar(
                category_summary,
                x=selected_column,
                y="Record Count",
                template="plotly_dark" if theme == "Dark" else "plotly_white"
            )

            fig.update_layout(
                title=None,
                showlegend=False,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=20, r=20, t=20, b=20),
                height=350,
                font=dict(
                    color="#F8FAFC" if theme == "Dark" else "#1F2937",
                    size=13
                ),
                xaxis=dict(
                    title=dict(
                        text=selected_column,
                        font=dict(
                            color="#F8FAFC" if theme == "Dark" else "#1F2937",
                            size=14
                        )
                    ),
                    tickfont=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937"
                        ),
                    gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
                ),
                yaxis=dict(
                    title=dict(
                        text="Record Count",
                        font=dict(
                            color="#F8FAFC" if theme == "Dark" else "#1F2937",
                            size=14
                        )
                    ),
                    tickfont=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937"
                        ),
                    gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
                )
            )

            fig.update_traces(marker_line_width=0)

            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(
                category_summary,
                use_container_width=True
            )

        else:
            st.info("No categorical columns available in this dataset.")

        st.divider()

        # Numeric Distribution Analysis

        st.subheader("📊 Numeric Distribution Analysis")

        numeric_columns = analysis_df.select_dtypes(
            include="number"
        ).columns

        if len(numeric_columns) > 0:

            selected_numeric_column = st.selectbox(
                "Select Numeric Column",
                numeric_columns,
                key="numeric_distribution_column"
            )

            numeric_data = pd.to_numeric(
                analysis_df[selected_numeric_column],
                errors="coerce"
            ).dropna()

            if not numeric_data.empty:

                st.subheader(
                    f"Distribution of {selected_numeric_column}"
                )

                
                numeric_chart_data = (
                    numeric_data.value_counts()
                    .sort_index()
                    .head(20)
                    .reset_index()
                )

                numeric_chart_data.columns = [
                    selected_numeric_column,
                    "Record Count"
                ]

                fig = px.bar(
                    numeric_chart_data,
                    x=selected_numeric_column,
                    y="Record Count",
                    template="plotly_dark" if theme == "Dark" else "plotly_white"
                )

                fig.update_layout(
                    title=None,
                    showlegend=False,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    margin=dict(l=20, r=20, t=20, b=20),
                    height=350,
                    font=dict(
                        color="#F8FAFC" if theme == "Dark" else "#1F2937",
                        size=13
                    ),
                                        xaxis=dict(
                        title=dict(
                            text=selected_numeric_column,
                            font=dict(
                                color="#F8FAFC" if theme == "Dark" else "#1F2937",
                                size=14
                            )
                        ),
                        tickfont=dict(
                            color="#F8FAFC" if theme == "Dark" else "#1F2937"
                        ),
                        gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
                    ),
                    yaxis=dict(
                        title=dict(
                            text="Record Count",
                            font=dict(
                                color="#F8FAFC" if theme == "Dark" else "#1F2937",
                                size=14
                            )
                        ),
                        tickfont=dict(
                            color="#F8FAFC" if theme == "Dark" else "#1F2937"
                        ),
                        gridcolor="#334155" if theme == "Dark" else "#E2E8F0"
                    )
                )

                fig.update_traces(marker_line_width=0)

                st.plotly_chart(fig, use_container_width=True)


                st.write("Numeric Summary")

                st.dataframe(
                    numeric_data.describe().to_frame(
                        name="Statistics"
                    ).round(2),
                    use_container_width=True
                )

            else:
                st.info("No valid numeric values available.")

        else:
            st.info("No numeric columns available in this dataset.")

        st.divider()

                # Statistical Summary
        st.subheader("📊 Statistical Summary")

        numeric_columns = analysis_df.select_dtypes(
            include="number"
        )

        if not numeric_columns.empty:

            statistical_summary = numeric_columns.describe().round(2)

            st.dataframe(
                statistical_summary,
                use_container_width=True
            )

        else:
            st.info("No numerical columns available.")

        st.divider()

        # Download Analysis Report
        st.subheader("📥 Download Analysis Report")

        if not numeric_columns.empty:

            report_df = numeric_columns.describe().round(2)

            report_csv = report_df.to_csv().encode("utf-8")

            st.download_button(
                label="Download Statistical Report",
                data=report_csv,
                file_name="statistical_analysis_report.csv",
                mime="text/csv"
            )

        else:
            st.info("No statistical report available.")

        st.divider()

        # Correlation Analysis
        st.subheader("🔥 Correlation Analysis")

        if numeric_columns.shape[1] >= 2:

            correlation_matrix = numeric_columns.corr()

            import matplotlib.pyplot as plt
            import seaborn as sns

            fig, ax = plt.subplots(figsize=(8, 5))

            sns.heatmap(
                correlation_matrix,
                annot=True,
                cmap="coolwarm",
                fmt=".2f",
                ax=ax
            )

            st.pyplot(fig)

            plt.close(fig)

        else:
            st.info(
                "At least two numerical columns are required "
                "for correlation analysis."
            )

elif selected == "Data Cleaning" and st.session_state.get("platform_open", False):

    if df.empty:
        st.warning("Please upload and save a dataset first.")

    else:

        st.title("🧹 Data Cleaning")
        st.divider()

        st.subheader("📊 Data Cleaning Summary")

        cleaning_df = df.copy()

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric(
                "Original Records",
                len(cleaning_df)
            )

        with col2:
            st.metric(
                "Duplicate Records",
                cleaning_df.duplicated().sum()
            )

        with col3:
            st.metric(
                "Clean Records",
                len(cleaning_df.drop_duplicates())
            )

        st.write("Remove duplicate records and download cleaned data.")

        st.divider()

        # Missing Values Analysis
        st.subheader("⚠️ Missing Values Analysis")

        missing_mask = (
            cleaning_df.isnull()
            | cleaning_df.astype("string").apply(
                lambda column: column.str.strip().eq("")
            )
        )

        missing_summary = pd.DataFrame({
            "Column Name": cleaning_df.columns,
            "Missing Values": missing_mask.sum().values
        })

        missing_summary = missing_summary[
            missing_summary["Missing Values"] > 0
        ]

        if not missing_summary.empty:

            st.dataframe(
                missing_summary,
                use_container_width=True
            )

            st.metric(
                "Total Missing Values",
                int(missing_mask.sum().sum())
            )

        else:
            st.success("No missing values found!")

        st.divider()

        # General Data Validation
        st.subheader("🚨 Data Validation Summary")

        blank_values_count = 0
        infinite_values_count = 0

        # Count Blank Text Values
        for column in cleaning_df.columns:

            if (
                pd.api.types.is_object_dtype(cleaning_df[column])
                or pd.api.types.is_string_dtype(cleaning_df[column])
            ):
                blank_values_count += int(
                    cleaning_df[column]
                    .astype("string")
                    .str.strip()
                    .eq("")
                    .sum()
                )

        # Identify Numeric Columns
        numeric_data = {}

        for column in cleaning_df.columns:

            original_column = cleaning_df[column]

            non_empty_mask = (
                original_column.notna()
                & original_column.astype("string").str.strip().ne("")
            )

            converted_column = pd.to_numeric(
                original_column,
                errors="coerce"
            )

            if (
                non_empty_mask.any()
                and converted_column[non_empty_mask].notna().all()
            ):
                numeric_data[column] = converted_column

        numeric_df = pd.DataFrame(numeric_data)

        if not numeric_df.empty:
            infinite_values_count = int(
                numeric_df.isin([float("inf"), float("-inf")])
                .sum()
                .sum()
            )

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Blank Text Values",
                blank_values_count
            )

        with col2:
            st.metric(
                "Infinite Numeric Values",
                infinite_values_count
            )

        st.divider()

            # Cleaned Dataset Preview
        st.subheader("🧹 Cleaned Dataset Preview")

        cleaned_preview = cleaning_df.drop_duplicates().copy()

        removed_duplicates = (
            len(cleaning_df) - len(cleaned_preview)
        )

        st.metric(
            "Duplicate Records Removed",
            removed_duplicates
        )

        st.write(
                f"Original Records: {len(cleaning_df)}"
            )

        st.write(
                f"Cleaned Records: {len(cleaned_preview)}"
            )

        st.dataframe(
                cleaned_preview,
                use_container_width=True
            )

        st.divider()

            # Export Cleaned Dataset
        st.subheader("📥 Export Cleaned Dataset")

        cleaned_csv = cleaned_preview.to_csv(
                index=False
            ).encode("utf-8")

        original_filename = st.session_state.get(
                "active_dataset_name",
                "dataset"
            )

        cleaned_filename = (
                f"cleaned_{original_filename.rsplit('.', 1)[0]}.csv"
            )

        st.download_button(
                label="Download Cleaned Dataset",
                data=cleaned_csv,
                file_name=cleaned_filename,
                mime="text/csv"
            )

        st.divider()

        # Before vs After Cleaning
        st.subheader("📊 Before vs After Cleaning")

        comparison_data = pd.DataFrame({
            "Metric": [
                "Total Records",
                "Duplicate Records",
                "Records After Removing Duplicates"
            ],
            "Before Cleaning": [
                len(cleaning_df),
                int(cleaning_df.duplicated().sum()),
                len(cleaning_df)
            ],
            "After Cleaning": [
                len(cleaned_preview),
                int(cleaned_preview.duplicated().sum()),
                len(cleaned_preview)
            ]
        })

        st.dataframe(
            comparison_data,
            use_container_width=True
        )

        st.divider()

            # Cleaning Efficiency
        st.subheader("🎯 Cleaning Efficiency")

        original_count = len(cleaning_df)
        cleaned_count = len(cleaned_preview)

        removed_records = original_count - cleaned_count

        cleaning_efficiency = (
                (removed_records / original_count) * 100
                if original_count > 0 else 0
            )

        col1, col2 = st.columns(2)

        with col1:
                st.metric(
                    "Removed Duplicate Records",
                    removed_records
                )

        with col2:
                st.metric(
                    "Cleaning Efficiency",
                    f"{cleaning_efficiency:.2f}%"
                )

        st.progress(cleaning_efficiency / 100)



elif selected == "Database" and st.session_state.get("platform_open", False):

    if df.empty:
        st.warning("Please upload and save a dataset first.")

    else:

        st.title("🗄️ Database")
        st.divider()

        st.subheader("📊 Active Dataset Information")

        database_df = df.copy()

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Records", len(database_df))
        col2.metric("Total Columns", len(database_df.columns))
        database_missing_mask = (
            database_df.isnull()
            | database_df.astype("string").apply(
                lambda column: column.str.strip().eq("")
            )
        )

        col3.metric(
            "Missing Values",
            int(database_missing_mask.sum().sum())
        )
        col4.metric(
            "Duplicate Records",
            int(database_df.duplicated().sum())
        )

        st.divider()

        st.subheader("📋 Dataset Records")

        st.dataframe(
            database_df,
            use_container_width=True
        )

        st.divider()

        # Search Records

        st.subheader("🔍 Search Dataset Records")

        search_text = st.text_input(
            "Search across all columns",
            key="database_global_search"
        )

        filtered_df = database_df.copy()

        if search_text.strip():

            search_mask = filtered_df.astype(str).apply(
                lambda column: column.str.contains(
                    search_text,
                    case=False,
                    na=False,
                    regex=False
                )
            ).any(axis=1)

            filtered_df = filtered_df[search_mask]

        st.write(
            f"Matching Records: {len(filtered_df)}"
        )

        st.divider()

        # Dynamic Column Filter

        st.subheader("🎯 Filter Records by Column")

        selected_column = st.selectbox(
            "Select Column",
            ["None"] + list(database_df.columns),
            key="database_filter_column"
        )

        if selected_column != "None":

            filter_value = st.text_input(
                f"Enter value to filter {selected_column}",
                key="database_filter_value"
            )

            if filter_value.strip():

                filtered_df = filtered_df[
                    filtered_df[selected_column]
                    .astype(str)
                    .str.contains(
                        filter_value,
                        case=False,
                        na=False,
                        regex=False
                    )
                ]

        # Remove duplicate records
        filtered_df = filtered_df.drop_duplicates().copy()

        st.dataframe(
            filtered_df,
            use_container_width=True
        )

        st.divider()

        # Remove Duplicate Records Before Export

        export_df = filtered_df.drop_duplicates().copy()

        # Export CSV

        st.subheader("📥 Export Dataset")

        csv_data = export_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download CSV",
            data=csv_data,
            file_name="database_records.csv",
            mime="text/csv",
            use_container_width=True
        )

        # Export Excel

        excel_buffer = BytesIO()

        with pd.ExcelWriter(
            excel_buffer,
            engine="openpyxl"
        ) as writer:

            export_df.to_excel(
                writer,
                index=False,
                sheet_name="Dataset Records"
            )

            summary_df = pd.DataFrame({
                "Metric": [
                    "Total Records",
                    "Total Columns",
                    "Missing Values",
                    "Duplicate Records"
                ],
                "Value": [
                    len(export_df),
                    len(export_df.columns),
                    int(export_df.isnull().sum().sum()),
                    int(export_df.duplicated().sum())
                ]
            })

            summary_df.to_excel(
                writer,
                index=False,
                sheet_name="Summary"
            )

        st.download_button(
            "Download Excel Report",
            data=excel_buffer.getvalue(),
            file_name="database_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )

        st.divider()

        # Export PDF

        st.subheader("📄 Export PDF Report")

        if st.button(
            "Generate PDF Report",
            key="database_pdf_report",
            use_container_width=True
        ):
            if export_df.empty:
                st.warning("No records available to generate PDF.")
                st.stop()

            pdf_buffer = BytesIO()

            pdf_document = SimpleDocTemplate(
                pdf_buffer,
                pagesize=landscape(A4)
            )

            pdf_elements = []

            styles = getSampleStyleSheet()

            pdf_elements.append(
                Paragraph(
                    "Database Records Report",
                    styles["Title"]
                )
            )

            pdf_elements.append(
                Paragraph(
                    f"Dataset Name: {st.session_state.get('active_dataset_name', 'Unknown')}",
                    styles["Normal"]
                )
            )

            pdf_elements.append(
                Spacer(1, 15)
            )

            pdf_elements.append(
                Paragraph(
                    f"Total Records: {len(export_df)}",
                    styles["Normal"]
                )
            )

            pdf_elements.append(
                Paragraph(
                    f"Total Columns: {len(export_df.columns)}",
                    styles["Normal"]
                )
            )

            pdf_elements.append(
                Paragraph(
                    f"Records Included in PDF: {min(len(export_df), 100)}",
                    styles["Normal"]
                )
            )

            pdf_elements.append(
                Spacer(1, 15)
            )

            pdf_data = [
                [str(column) for column in export_df.columns]
            ]

            for _, record in export_df.head(100).iterrows():

                pdf_data.append([
                    str(value)[:40] if pd.notna(value) else ""
                    for value in record
                ])

            if len(export_df.columns) > 0:

                pdf_table = Table(
                    pdf_data,
                    repeatRows=1
                )

                pdf_table.setStyle(
                    TableStyle([
                        ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("FONTSIZE", (0, 0), (-1, -1), 7),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                        [colors.white, colors.lightgrey])
                    ])
                )

                pdf_elements.append(pdf_table)

            

            pdf_document.build(pdf_elements)

            st.download_button(
                "Download PDF Report",
                data=pdf_buffer.getvalue(),
                file_name="database_report.pdf",
                mime="application/pdf",
                use_container_width=True
            )

            st.markdown("""
            <div style="
                background-color:#DCFCE7;
                color:#166534;
                padding:14px 18px;
                border-radius:10px;
                border:1px solid #86EFAC;
                font-weight:700;
                font-size:16px;
            ">
                PDF report generated successfully!
            </div>
            """, unsafe_allow_html=True)



