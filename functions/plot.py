import streamlit as st
import plotly.graph_objects as go
import pandas as pd
import numpy as np
import datetime
from plotly.subplots import make_subplots
from functions.functions import resample_times
import textwrap



def plot_data(desired_interval, primary_choices, secondary_choices, df_dict=None, station_names=None):

    if df_dict is None:
        df_dict = st.session_state.df_dict_display
    if station_names is None:
        station_names = st.session_state.get('station_names', {})

    if desired_interval == 'hourly' or desired_interval=='raw':
        plot_mode = 'lines'
    else:
        plot_mode = 'lines+markers'

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # helper to safely get a string station name
    def _get_station_name(df_station, station_id):
        for col in ('NAME', 'STATION_NAME'):
            if col in df_station.columns:
                s = df_station[col].dropna().astype(str)
                if not s.empty:
                    return s.value_counts().idxmax()
        return str(station_id)

    for station_id, df_station in df_dict.items():
        station_name = station_names.get(station_id, str(station_id))
        df_temp = df_station  # Use display dataframe directly
        legend_str0 = '<br>'.join(textwrap.wrap(station_name, width=20))

        #Primary Axis Points
        if primary_choices is not None:
            if not isinstance(primary_choices,list):
                primary_choices = [primary_choices]
            for point_name in primary_choices:
                data_colname = point_name
                if data_colname not in df_temp.columns:
                    continue
                legend_str = f'[{point_name}] {legend_str0}'
                df_y = df_temp[data_colname]

                fig.add_trace(go.Scattergl(
                                    x=list(df_temp['DATE']),
                                    y=list(df_y),
                                    mode=plot_mode,
                                name = legend_str,
                                ),
                                secondary_y = False,
                            )
        #Secondary Axis Points
        if secondary_choices is not None:
            if not isinstance(secondary_choices,list):
                secondary_choices = [secondary_choices]
            for point_name in secondary_choices:
                data_colname = point_name
                if data_colname not in df_temp.columns:
                    continue
                legend_str = f'[{point_name}] {legend_str0}'
                df_y = df_temp[data_colname]
                fig.add_trace(go.Scattergl(
                                    x=list(df_temp['DATE']),
                                    y=list(df_y),
                                    mode=plot_mode,
                                name = legend_str,
                                ),
                                secondary_y = True,
                            )
        
    fig.update_layout(
        # title='Weather Data',
        template='plotly_white',
        autosize=True,
        showlegend=True,
        clickmode='event+select',
        # paper_bgcolor = '#000000',
        # plot_bgcolor = '#000000',
        # legend=dict(x=-.1, y=1.2),
        legend=dict(
            orientation='h'
        ),
        xaxis=dict(
            title=None,
            type='date',
            # rangeselector=dict(
            #     buttons=list([
            #         dict(count=1,
            #              label='1m',
            #              step='month',
            #              stepmode='backward'),
            #         dict(count=6,
            #              label='6m',
            #              step='month',
            #              stepmode='backward'),
            #         dict(count=1,
            #              label='YTD',
            #              step='year',
            #              stepmode='todate'),
            #         dict(count=1,
            #              label='1y',
            #              step='year',
            #              stepmode='backward'),
            #         dict(step='all')
                # ])
            rangeslider=dict(
                visible=True,
                thickness=0.1
                ),
        ),
        yaxis=dict(
            title='Primary Axis (Temperature in °C / Pressure in bar / Humidity in %)',
            autorange = True,
            fixedrange= False
        ),
        annotations=[
            # go.layout.Annotation(
            #     x=1.02,
            #     y=1,
            #     xref="paper",
            #     yref="paper",
            #     text="Edit Annotation",
            #     showarrow=True,
            #     arrowhead=1,
            #     ax=1.02,
            #     ay=1.02
            #     ),
            ]
    )
    return fig