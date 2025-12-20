import pandas as pd
import numpy as np
from geopy.geocoders import ArcGIS
from geopy.distance import geodesic, great_circle
from datetime import datetime, timedelta
import time
from dateutil.parser import parse


def find_closest_stations(search_location, startyear, endyear):
    df_isdhist = pd.read_feather('isd_history.feather')
    endyear = int(endyear)
    startyear = int(startyear)
    if endyear < startyear:
        return

    try:
        print('find closest station function')

        #finds closest stations
        nom = ArcGIS()
        loc_obj = nom.geocode(search_location)
        search_loc = (loc_obj.latitude, loc_obj.longitude)
        # print(search_loc)

        #convert dates as datetime objects (works fine without....) there's also a to_datetime function
        df_isdhist['BEGIN'] = pd.to_datetime(df_isdhist['BEGIN'],infer_datetime_format=True)
        df_isdhist['END'] = pd.to_datetime(df_isdhist['END'],infer_datetime_format=True)

        #filter by date range (0.02 seconds)
        starttime2 = datetime.now()
        df_isdhist = df_isdhist[df_isdhist['BEGIN'] <= datetime(year=endyear,month=12,day=31)]
        df_isdhist = df_isdhist[df_isdhist['END'] >= datetime(year=startyear,month=1,day=1)]
        # print(df_isdhist.shape)
        # print(datetime.now()-starttime2)

        # print('Add Columns, ID, distance')
        starttime = datetime.now()
        #add columns, ID and distance
        df_isdhist['NOAA_ID'] = df_isdhist['USAF'] + df_isdhist['WBAN']
        df_isdhist['distance_km'] = df_isdhist.apply(lambda x: great_circle(search_loc,(x['LAT'],x['LON'])).km, axis=1)
        # print(datetime.now()-starttime)

        # print('Sort by distance')
        starttime = datetime.now()
        df_isdhist = df_isdhist.sort_values(by=['distance_km']) #sorted by distance
        maxnum = 10
        maxnum = maxnum if len(df_isdhist.index) > maxnum else len(df_isdhist.index)

        df_isdhist['BEGIN'] = df_isdhist['BEGIN'].apply(lambda x: x.strftime('%Y-%m-%d'))
        df_isdhist['END'] = df_isdhist['END'].apply(lambda x: x.strftime('%Y-%m-%d'))
        df = df_isdhist.iloc[0:maxnum] #return 6 closest weather station for user to choose
    except:
        print('find closest stations failed')
        return

    print(f"stations found!  {datetime.now()-starttime}")
    return df


