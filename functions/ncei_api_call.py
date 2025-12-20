import plotly.graph_objs as go
import pandas as pd
import numpy as np
import requests
from datetime import datetime, timedelta
from dateutil.parser import parse
import io
import streamlit as st



def download_csv(url):
    """
    Downloads CSV data from NOAA global-hourly access URL and returns as DataFrame.
    
    Args:
        url (str): NOAA CSV URL in format: 
                  https://www.ncei.noaa.gov/data/global-hourly/access/{year}/{station_id}.csv
    
    Returns:
        pd.DataFrame: Weather data from the CSV file, or empty DataFrame if error
    """
    try:
        print(f"Downloading data from: {url}")
        
        # Make request to download CSV
        response = requests.get(url, timeout=30)
        response.raise_for_status()  # Raise exception for bad status codes
        
        # Read CSV content into DataFrame
        csv_content = response.text
        df = pd.read_csv(io.StringIO(csv_content))
        
        print(f"Successfully downloaded {len(df)} records from CSV")
        return df
        
    except requests.exceptions.RequestException as e:
        print(f"Error downloading CSV from {url}: {e}")
        return pd.DataFrame()
    except pd.errors.EmptyDataError:
        print(f"CSV file is empty: {url}")
        return pd.DataFrame()
    except Exception as e:
        print(f"Unexpected error processing CSV from {url}: {e}")
        return pd.DataFrame()


def ncei_csv_read(station_ids, years):
    """
    Downloads multiple NOAA CSV files for given stations and years.
    
    Args:
        station_ids (list): List of station IDs (e.g., ['33663099999', '12345678901'])
        years (list): List of years (e.g., [2023, 2024, 2025])
    
    Returns:
        pd.DataFrame: Combined data from all CSV files
    """
    all_data = []
    base_url = "https://www.ncei.noaa.gov/data/global-hourly/access"
    
    for station_id in station_ids:
        for year in years:
            url = f"{base_url}/{year}/{station_id}.csv"
            df = download_csv(url)
            if not df.empty:
                # removed RelHumidity -> RH1 normalization; RH1 will be ignored
                df['NOAA_ID'] = station_id
                df['DATA_YEAR'] = year
                all_data.append(df)
    
    if all_data:
        combined_df = pd.concat(all_data, ignore_index=True)
        print(f"Combined data: {len(combined_df)} total records from {len(all_data)} CSV files")
        # Ensure types on merged CSV data
        combined_df = convert_data_types(combined_df)
        return combined_df
    else:
        print("No data was successfully downloaded")
        return pd.DataFrame()


def process_stations_timeseries(df):
    """
    Processes a DataFrame by separating it by station and converting each to 
    time-series with hourly resampling.
    
    Args:
        df (pd.DataFrame): DataFrame with weather data containing STATION or NAME column
                          and DATE column
    
    Returns:
        dict: Dictionary where keys are station IDs and values are time-series DataFrames
              with hourly index
    """
    if df.empty:
        print("Input DataFrame is empty")
        return {}
    
    # Identify station and date columns robustly
    station_col = next((c for c in ['STATION','STATION_ID','NOAA_ID','NAME'] if c in df.columns), None)
    date_col = next((c for c in ['DATE','date','datetime'] if c in df.columns), None)
    if station_col is None or date_col is None:
        print("Missing required station or date column")
        return {}
    station_dataframes = {}
    unique_stations = df[station_col].unique()
    
    print(f"Processing {len(unique_stations)} stations for time-series conversion")
    
    for station in unique_stations:
        try:
            # Filter data for this station
            station_df = df[df[station_col] == station].copy()
            
            # Convert date column to datetime
            station_df[date_col] = pd.to_datetime(station_df[date_col], errors='coerce')
            
            # Remove rows with invalid dates
            station_df = station_df.dropna(subset=[date_col])
            
            if station_df.empty:
                print(f"No valid dates for station {station}")
                continue
            
            # Set datetime as index
            station_df = station_df.set_index(date_col)
            
            # Sort by datetime index descending (newest first)
            station_df = station_df.sort_index(ascending=False)

            station_dataframes[str(station)] = station_df
            
        except Exception as e:
            print(f"Error processing station {station}: {e}")
            continue
    
    print(f"Successfully processed {len(station_dataframes)} stations")
    return station_dataframes


# def resample_df(df, station_id, desired_interval):

#         # Resample to hourly frequency
#     # For numeric columns, use mean; for text columns, use first

#     numeric_cols = df.select_dtypes(include=[np.number]).columns
#     text_cols = df.select_dtypes(exclude=[np.number]).columns
    
#     resampled_parts = []
    
#     if len(numeric_cols) > 0:
#         numeric_resampled = df[numeric_cols].resample(desired_interval).mean()
#         resampled_parts.append(numeric_resampled)
    
#     if len(text_cols) > 0:
#         text_resampled = df[text_cols].resample(desired_interval).first()
#         resampled_parts.append(text_resampled)
    
#     if resampled_parts:
#         if len(resampled_parts) == 1:
#             df_resampled = resampled_parts[0]
#         else:
#             df_resampled = pd.concat(resampled_parts, axis=1)

#     # Add station identifier back as a column
#     df_resampled['STATION_ID'] = station_id

#     # Ensure DATE column exists for downstream plotting
#     if isinstance(df_resampled.index, pd.DatetimeIndex) and 'DATE' not in df_resampled.columns:
#         df_resampled = df_resampled.copy()
#         df_resampled.index.name = 'DATE'
#         df_resampled = df_resampled.reset_index()

    return df_resampled
                

def convert_data_types(df):
    df = df.copy()

    # DATE to datetime if present
    if 'DATE' in df.columns:
        df['DATE'] = pd.to_datetime(df['DATE'], errors='coerce')

    # Filter to official FM reports if column exists
    if 'REPORT_TYPE' in df.columns:
        df = df[df['REPORT_TYPE'].astype(str).str.startswith('FM')]

    # Ensure NAME is string if present
    if 'NAME' in df.columns:
        df['NAME'] = df['NAME'].astype(str)

    # Do not use RH1; drop if present to avoid accidental downstream use
    if 'RH1' in df.columns:
        df = df.drop(columns=['RH1'])

    # Coerce known numeric columns (exclude RH1)
    for col in ['TMP','DEW','SLP','VIS','WND','CIG']:
        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col].astype(str).str.replace(',', '.', regex=False),
                errors='coerce'
            )

    # Scale and sanity bounds
    if 'TMP' in df.columns:
        df['TMP'] = df['TMP'] / 10.0  # to Celsius
        df.loc[(df['TMP'] < -80) | (df['TMP'] > 80), 'TMP'] = np.nan

    if 'DEW' in df.columns:
        df['DEW'] = df['DEW'] / 10.0  # to Celsius
        df.loc[(df['DEW'] < -80) | (df['DEW'] > 80), 'DEW'] = np.nan

    if 'SLP' in df.columns:
        df['SLP'] = df['SLP'] / 10000.0  # to bar
        df.loc[(df['SLP'] > 1.15 * 1.013) | (df['SLP'] < 0.85 * 1.013), 'SLP'] = np.nan

    # Derived relative humidity from TMP/DEW only
    if {'TMP','DEW'}.issubset(df.columns):
        with np.errstate(over='ignore', invalid='ignore'):
            df['RH'] = 100 * (
                np.exp((17.625 * df['DEW']) / (243.04 + df['DEW'])) /
                np.exp((17.625 * df['TMP']) / (243.04 + df['TMP']))
            )
        df.loc[(df['RH'] < 0) | (df['RH'] > 100), 'RH'] = np.nan

    # Wet-bulb temperature (°C) using TMP and already computed RH
    if {'TMP','RH'}.issubset(df.columns):
        with np.errstate(over='ignore', invalid='ignore'):
            T = df['TMP']   # Celsius
            RH = df['RH']  # Percent
            df['WETBULB'] = (
                T * np.arctan(0.151977 * np.sqrt(RH + 8.313659))
                + np.arctan(T + RH)
                - np.arctan(RH - 1.676331)
                + 0.00391838 * (RH ** 1.5) * np.arctan(0.023101 * RH)
                - 4.686035
            )
        # bounds and physical consistency (Tw between dew point and dry-bulb)
        df.loc[(df['WETBULB'] < -80) | (df['WETBULB'] > 70), 'WETBULB'] = np.nan
        if 'DEW' in df.columns:
            lower = np.minimum(df['DEW'], df['TMP'])
            upper = np.maximum(df['DEW'], df['TMP'])
            df['WETBULB'] = df['WETBULB'].where(df['WETBULB'].between(lower, upper), np.nan)

    # Keep only relevant columns
    keep_cols = ['DATE', 'NAME', 'TMP', 'DEW', 'RH', 'WETBULB', 'SLP', 'NOAA_ID', 'DATA_YEAR']
    existing_cols = [col for col in keep_cols if col in df.columns]
    df = df[existing_cols]

    return df