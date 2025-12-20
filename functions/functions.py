import plotly.graph_objs as go
import pandas as pd
import numpy as np
import requests
from datetime import datetime, timedelta
import time
from dateutil.parser import parse
import smtplib

### RESAMPLING FUNCTIONS #################

def resample_times(df, desired_interval):

    # Ensure datetime index for resampling if DATE column exists
    if 'DATE' in df.columns and not isinstance(df.index, pd.DatetimeIndex):
        df['DATE'] = pd.to_datetime(df['DATE'], errors='coerce')
        df = df.dropna(subset=['DATE']).set_index('DATE').sort_index()

    if desired_interval == 'hourly':
        df.index = df.index.round('h')
        df = df.resample('h').mean(numeric_only=True).interpolate(limit=8)
    if desired_interval == 'daily':
        df = df.resample('D', label='left', closed='left').mean(numeric_only=True)
    elif desired_interval == 'weekly':
        df = df.resample('W', label='left', closed='left').mean(numeric_only=True)
    elif desired_interval == 'monthly':        
        df = df.resample('MS', label='left', closed='left').mean(numeric_only=True)
    elif desired_interval == 'annually':        
        df = df.resample('AS', label='left', closed='left').mean(numeric_only=True)
    else: #if 'raw' is selected
        pass

    # Restore DATE column expected by plotting
    if isinstance(df.index, pd.DatetimeIndex) and 'DATE' not in df.columns:
        df = df.copy()
        df.index.name = 'DATE'
        df = df.reset_index()

    # Sort by DATE descending (newest first)
    if 'DATE' in df.columns:
        df = df.sort_values('DATE', ascending=False)

    return df

def stations_to_request(df_stored, df_table2, startDate, endDate):

    startDate = parse(str(startDate))
    endDate = parse(str(endDate))
    included_stations =[]
    selected_stations = []
    
    if not df_table2.empty:
        selected_stations = list(df_table2['NOAA_ID'])

    if not df_stored.empty:
        included_stations = list(df_stored['STATION'])

    overlap_set = list(set(included_stations) & set(selected_stations))
    added_stations = list(set(selected_stations) - set(overlap_set))

    if not df_stored.empty:
        df_stored['DATE'] = pd.to_datetime(df_stored['DATE'],infer_datetime_format=True)
        #if the date range was changed from what is stored, repull data.  Revise when programming partial pulls.
        earliestDate = df_stored['DATE'].min()
        latestDate = df_stored['DATE'].max()

        if startDate.date() != earliestDate.date() or endDate.date() != latestDate.date():
            request_stations = selected_stations
            df_stored = pd.DataFrame(columns = df_stored.columns)
            # df_stored = df_stored[df_stored['STATION'].isin(overlap_set)] #remove data entries DOES NOT FIX TIME ENTRIES
        else:
            request_stations = added_stations
            df_stored = df_stored[df_stored['STATION'].isin(overlap_set)] #remove data entries
    else:
        request_stations = selected_stations

    return dict(request_stations=request_stations, df_stored=df_stored)


def send_email(name, email, subject, message):
    try:
        with smtplib.SMTP('smtp.gmail.com:587') as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login('webappsandtapas@gmail.com','Flask>Django2019')
            email_subject = f'WeatherApp: Message from {name}'
            email_body = f'{email}\n\n{subject}\n\n{message}'
            msg = f'Subject: {email_subject}\n\n{email_body}'
            smtp.sendmail('webappsandtapas@gmail.com','s.phil.tan@gmail.com', msg)
            print('Message Sent!')
    except:
        print('Email failed to send')

def convert_units(df, from_unit='metric', to_unit='imperial'):
    """
    Convert weather data units between metric and imperial.
    
    Args:
        df (pd.DataFrame): Weather dataframe with TMP, DEW, WET_BULB (°C), SLP (bar)
        from_unit (str): Source unit system ('metric' or 'imperial')
        to_unit (str): Target unit system ('metric' or 'imperial')
    
    Returns:
        pd.DataFrame: Dataframe with converted units
    """
    if from_unit == to_unit:
        return df.copy()
    
    df = df.copy()
    
    if from_unit == 'metric' and to_unit == 'imperial':
        # Celsius to Fahrenheit: (C * 9/5) + 32
        for col in ['TMP', 'DEW', 'WETBULB']:
            if col in df.columns:
                df[col] = (df[col] * 9/5) + 32
        # bar to inHg: 1 bar = 29.5301 inHg
        if 'SLP' in df.columns:
            df['SLP'] = df['SLP'] * 29.5301
    
    elif from_unit == 'imperial' and to_unit == 'metric':
        # Fahrenheit to Celsius: (F - 32) * 5/9
        for col in ['TMP', 'DEW', 'WETBULB']:
            if col in df.columns:
                df[col] = (df[col] - 32) * 5/9
        # inHg to bar: 1 inHg = 0.0338639 bar
        if 'SLP' in df.columns:
            df['SLP'] = df['SLP'] * 0.0338639
    
    return df
