import streamlit as st
from datetime import datetime, timedelta


def date_selector(end_date_offset=0):
    # Define year constraints
    current_year = datetime.now().year
    max_end_year = current_year - (end_date_offset // 365 if end_date_offset > 365 else 0)
    min_start_year = 1800

    start_year_options = list(range(max_end_year, min_start_year - 1, -1))
    start_year = st.selectbox(
        "Active From (Year)",
        options=start_year_options,
        index=1,  # Default to second year in list
        key=f"start_year"
    )
    end_year_options = list(range(max_end_year, start_year - 1, -1))
    end_year = st.selectbox(
        "Active To (Year)",
        options=end_year_options,
        index=0,  # Default to first year in list
        key=f"end_year"
    )
    
    # Convert years back to dates for compatibility
    start_date = datetime(start_year, 1, 1).date()
    end_date = datetime(end_year, 12, 31).date()
    
    return start_date, end_date