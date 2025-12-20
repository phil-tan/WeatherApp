import streamlit as st
import datetime
from components.date_selector import date_selector
from plotly import express as px
import pandas as pd
from functions.scrape_isd import scrape_data_to_dataframe
from functions.scrape_isd import NOAA_URL
from functions.find_weather_stations import find_closest_stations
from functions.ncei_api_call import ncei_csv_read, process_stations_timeseries
from functions.functions import resample_times, convert_units
from functions.plot import plot_data

st.set_page_config(layout="wide", page_title="Weather Collector")

# Custom font styling - Arial Narrow for all elements
st.markdown("""
    <style>
    * {
        font-family: 'Arial Narrow', Arial, sans-serif !important;
    }
    
    html, body, [class*="css"] {
        font-family: 'Arial Narrow', Arial, sans-serif !important;
        font-weight: 500;
    }
    
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Arial Narrow', Arial, sans-serif !important;
        font-weight: 700 !important;
        letter-spacing: 0.05em;
    }
    
    button, input, select, textarea, [role="button"] {
        font-family: 'Arial Narrow', Arial, sans-serif !important;
        font-weight: 500;
    }
    
    .stAlert, .stWarning, .stSuccess, .stInfo, .stError {
        font-family: 'Arial Narrow', Arial, sans-serif !important;
    }
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #cfecfa !important;
    }
    
    </style>
""", unsafe_allow_html=True)

# Title at the very top
st.header("Weather Collector")
st.markdown("*Visualize and Download Historical Weather Data from the [US NOAA/NCEI](https://www.ncei.noaa.gov/)*")

station_show_columns = ['NOAA_ID', 'STATION_NAME', 'CTRY', 'ST', 'LAT', 'LON', 'ELEV_M', 'BEGIN', 'END', 'distance_km']

def _get_station_name(df, station_id):
    """Extract station name from dataframe or fall back to station_id."""
    for col in ('NAME', 'STATION_NAME'):
        if col in df.columns:
            s = df[col].dropna().astype(str)
            if not s.empty:
                return s.value_counts().idxmax()
    return str(station_id)

tab1, tab2 = st.tabs(["Search and Request", "Station List"])

## Side Bar ##
with st.sidebar:
    # Auto-run ISD update on reload (first run of a session) BEFORE Search Weather Station
    if 'df_isdhist' not in st.session_state:
        with st.spinner(f"Fetching Weather Station List (ISD History) from {NOAA_URL}..."):
            df_isdhist = scrape_data_to_dataframe()
            if df_isdhist is not None and not df_isdhist.empty:
                df_isdhist.to_feather('isd_history.feather')
                st.session_state.df_isdhist = df_isdhist
                st.success(f"Weather Station List updated ({len(df_isdhist)} records)")
            else:
                st.error("Failed to scrape Weathe Station ISD History Data or no data returned.")

    st.subheader("Search Weather Station")
    search_location = st.text_input("Enter Location", placeholder='Search address, city, zip, etc')
    start_date, end_date = date_selector()

    # Initialize session state for stations if it doesn't exist
    if 'df_stations' not in st.session_state:
        st.session_state.df_stations = pd.DataFrame(columns=station_show_columns)
    
    if st.button("Search"):
        if search_location:
            with st.spinner("Finding closest weather stations..."):
                stations_result = find_closest_stations(search_location=search_location,
                                                      startyear=start_date.year,
                                                      endyear=end_date.year)
                if stations_result is not None and not stations_result.empty:
                    st.session_state.df_stations = stations_result
                    st.success(f"Search Completed!")
                else:
                    st.error("No weather stations found for this location")
        else:
            st.warning("Please enter a location to search")

    st.subheader("Settings")
    unit_options = [
        ('metric', 'Metric (°C, Pa)'),  
        ('imperial', 'Imperial (°F, inwC)'),
    ]
    temp_unit = st.selectbox(
        label='Select Units',
        options=[o[0] for o in unit_options],
        format_func=lambda x: dict(unit_options)[x],
        index=0,
        key='temp-dropdown'
    )
    

with tab1:
    # Select Weather Station and Request Data
    with st.container(border=True):
        st.subheader("Weather Stations Available")
        if not st.session_state.df_stations.empty:
            with st.expander("📍 List of Closest Stations", expanded=True):
                st.dataframe(st.session_state.df_stations[station_show_columns], hide_index=True)
        else:
            st.info("No weather stations to display. Please search for a location first.")
    
    with st.container(border=True):
        st.subheader("Choose Stations")

        station_options = {}
        for i in range(len(st.session_state.df_stations)):
            noaa_id = st.session_state.df_stations['NOAA_ID'].iloc[i]
            station_name = st.session_state.df_stations['STATION_NAME'].iloc[i]
            display_name = f"{station_name} ({noaa_id})"
            station_options[noaa_id] = display_name
        
        selected_noaa_ids = st.multiselect(
            "*Select desired station(s) (limit 3) to request data.", 
            options=list(station_options.keys()),
            format_func=lambda x: station_options[x],
            max_selections=3
        )
        
        # Use dates from sidebar instead of separate date selector
        callstart_date, callend_date = start_date, end_date
        
        # Initialize session state for weather data
        if 'df_dict' not in st.session_state:
            st.session_state.df_dict = {}
        if 'df_dict_display' not in st.session_state:
            st.session_state.df_dict_display = {}
        
        if st.button("Request Data"):
            # Clear any previously requested/stored station data
            st.session_state.df_dict = {}
            st.session_state.df_dict_display = {}

            if selected_noaa_ids:
                with st.spinner(f"Fetching weather data for {len(selected_noaa_ids)} station(s)..."):
                    try:
                        # df_data = ncei_api_call(selected_stations=selected_noaa_ids,
                        #                          startDate=callstart_date,
                        #                          endDate=callend_date)
                        df_data = ncei_csv_read(station_ids=selected_noaa_ids,
                                                years=range(callstart_date.year, callend_date.year + 1))
                        if df_data is not None and not df_data.empty:
                            st.success(f"✅ Data retrieved successfully! Found {len(df_data)} records.")
                            df_dict = process_stations_timeseries(df_data)

                            # Only include stations that were selected
                            filtered_df_dict = {}
                            for df_id, df in df_dict.items():
                                # Match to selected station by key or by NOAA_ID column
                                if df_id in selected_noaa_ids:
                                    filtered_df_dict[df_id] = df
                                elif 'NOAA_ID' in df.columns:
                                    s = df['NOAA_ID'].dropna().astype(str)
                                    if not s.empty:
                                        station_id = s.iloc[0]
                                        if station_id in selected_noaa_ids:
                                            filtered_df_dict[station_id] = df

                            st.session_state.df_dict = filtered_df_dict
                            # Populate display dataframe from base
                            st.session_state.df_dict_display = {k: v.copy() for k, v in filtered_df_dict.items()}
                            
                            # Extract and store station names once (before resampling removes them)
                            st.session_state.station_names = {}
                            for station_id, df in st.session_state.df_dict.items():
                                st.session_state.station_names[station_id] = _get_station_name(df, station_id)
                        else:
                            st.warning("⚠️ No data returned from the API. The selected stations may not have data for the specified date range.")
                    except Exception as e:
                        st.error(f"❌ Error fetching data: {str(e)}")
            else:
                st.warning("Please select at least one weather station.")
        
        # for station_id, df_station in st.session_state.df_dict.items():
        #     # Determine a display name for the station
        #     station_label = str(station_id)
        #     for col in ('NAME', 'STATION_NAME'):
        #         if col in df_station.columns:
        #             s = df_station[col].dropna().astype(str)
        #             if not s.empty:
        #                 station_label = s.value_counts().idxmax()
        #                 break
        #     with st.expander(f"Data for {station_label}"):
        #         st.dataframe(df_station)

    # Display Requested Data
    with st.container(border=True):
        st.subheader("Visualise and Download")

        left, col_interval = st.columns([3, 1])
        with col_interval:
                # Interval options
            interval_options = [
                ('raw', 'Original'),
                ('hourly', 'Hourly'),
                ('daily', 'Daily'),
                ('weekly', 'Weekly'),
                ('monthly', 'Monthly'),
                ('annually', 'Annually'),
            ]
            interval_selected = st.selectbox(
                label='Select Data Interval',
                options=[o[0] for o in interval_options],
                format_func=lambda x: dict(interval_options)[x],
                index=1,   # 'hourly' as default
                key='interval-dropdown'
            )
        col_primary, col_secondary = st.columns(2)
        y_axis_options = [
            ('TMP', 'Dry Bulb Temp (°C)'),
            ('DEW', 'Dew Point Temp (°C)'),
            ('RH', 'Relative Humidity (%)'),
            ('WETBULB', 'Wet Bulb (°C)'),
            ('SLP', 'Sea Level Press (bar)'),
        ]

        with col_primary:
            y1_selected = st.multiselect(
                label='Plot on Primary Y Axis',
                options=[o[0] for o in y_axis_options],
                default=['TMP'],
                format_func=lambda x: dict(y_axis_options)[x],
                help='Primary axis data selection',
                key='datapoints-Y1-dropdown'
            )
        with col_secondary:
            y2_selected = st.multiselect(
                label='Plot on Secondary Y Axis',
                options=[o[0] for o in y_axis_options],
                default=[],
                format_func=lambda x: dict(y_axis_options)[x],
                help='Secondary axis data selection',
                key='datapoints-Y2-dropdown'
            )

        # Regenerate display dataframe from base when interval or units change
        if st.session_state.df_dict and interval_selected:
            st.session_state.df_dict_display = {}
            for station_id, df_base in st.session_state.df_dict.items():
                df_display = df_base.copy()
                # Convert to imperial if selected (df_dict is always metric)
                if temp_unit == 'imperial':
                    df_display = convert_units(df_display, from_unit='metric', to_unit='imperial')
                df_display = resample_times(df_display, interval_selected)
                st.session_state.df_dict_display[station_id] = df_display

        st.info(f"📊 Showing data for {len(st.session_state.df_dict_display)} station(s)")

        if st.session_state.df_dict_display:
            fig = plot_data(primary_choices=y1_selected, secondary_choices=y2_selected, df_dict=st.session_state.df_dict_display, station_names=st.session_state.get('station_names', {}), desired_interval=interval_selected)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No Data Available - Please Request Data First.")

        # Display existing data if available
        if st.session_state.df_dict_display:
            for df_id, df in st.session_state.df_dict_display.items():
                station_label = st.session_state.get('station_names', {}).get(df_id, str(df_id))
                
                with st.expander(f"📊 Table for {station_label}"):
                    st.write(f"Data downloadable from table tool options (top-right corner).") 
                    st.dataframe(df)
                
                # Extract unique years from the base dataframe and show raw file links
                if df_id in st.session_state.df_dict:
                    df_base = st.session_state.df_dict[df_id]
                    if 'DATA_YEAR' in df_base.columns:
                        years = sorted(df_base['DATA_YEAR'].unique())
                        with st.expander(f"📥 Raw CSV Files for {station_label}"):
                            st.markdown(f"Download raw CSV files from NOAA")
                            base_url = "https://www.ncei.noaa.gov/data/global-hourly/access"
                            for year in years:
                                url = f"{base_url}/{year}/{df_id}.csv"
                                st.markdown(f"- [{year}]({url})")

# with tab2:
#     # Part D: Data Download
#     st.subheader("Download Data")
#     st.multiselect("Select Weather Stations", key="download_stations",
#                    options=["Station 1", "Station 2", "Station 3"])
#     df2 = pd.DataFrame({
#         'Station': ['Station 1', 'Station 2', 'Station 3'],
#         'Available From': [start_date, start_date, start_date],
#         'Available To': [end_date, end_date, end_date]
#     })
#     st.dataframe(df2, hide_index=True)

with tab2:
    st.subheader("Weather Stations List")
    st.markdown(f"Source: [NOAA ISD History]({NOAA_URL})")
    if 'df_isdhist' in st.session_state and not st.session_state.df_isdhist.empty:
        with st.expander("View Weather Stations List (ISD History Data)"):
            st.dataframe(st.session_state.df_isdhist)
    else:
        st.info("ISD History Data not available yet.")
    # Manual re-run to refresh ISD data (tab3)
    if st.button("Update Weather Stations List", key="update-isd-tab"):
        with st.spinner(f"Fetching ISD History Data from {NOAA_URL}..."):
            df_isdhist = scrape_data_to_dataframe()
            if df_isdhist is not None and not df_isdhist.empty:
                st.success(f"ISD History Data Scraped Successfully! Total Records: {len(df_isdhist)}")
                df_isdhist.to_feather('isd_history.feather')
                st.session_state.df_isdhist = df_isdhist
                with st.expander("View ISD History Data"):
                    st.dataframe(df_isdhist)
            else:
                st.error("Failed to scrape ISD History Data or no data returned.")