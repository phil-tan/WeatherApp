import pandas as pd
# from flask import Flask, jsonify
from datetime import datetime, timedelta

# --- Configuration ---
# The URL for the Integrated Surface Database Station History file
NOAA_URL = "https://www.ncei.noaa.gov/pub/data/noaa/isd-history.txt"

# Column names based on the file's documentation
COLUMNS = [
    "USAF", "WBAN", "STATION_NAME", "CTRY", "ST",
    "CALL", "LAT", "LON", "ELEV_M", "BEGIN", "END"
]

# Fixed-width column specifications (start index, end index - exclusive)
# These specs define how pandas should slice the raw text lines.
COL_SPECS = [
    (0, 6),    # USAF
    (7, 13),   # WBAN
    (14, 43),  # STATION_NAME (Approx 29 chars wide)
    (44, 48),  # CTRY
    (49, 52),  # ST
    (53, 58),  # CALL
    (59, 67),  # LAT
    (68, 77),  # LON
    (78, 87),  # ELEV(M)
    (88, 97),  # BEGIN (YYYYMMDD)
    (98, 106)  # END (YYYYMMDD)
]

# The data table starts at line 23 of the raw text file (line 0 is the very first line).
# We skip the introductory text, column name headers, and a blank line.
SKIP_ROWS = 22

# # Initialize the Flask application
# app = Flask(__name__)

def scrape_data_to_dataframe():
    """
    Fetches the data from the NOAA URL and parses the fixed-width file format
    into a Pandas DataFrame using the predefined column specifications.
    """
    print(f"Attempting to scrape data from: {NOAA_URL}")
    try:
        # Use fixed-width parsing with corrected column specifications
        # Based on NOAA ISD history file format documentation
        df = pd.read_fwf(
            NOAA_URL,
            colspecs=[(0, 6), (7, 12), (13, 42), (43, 47), (48, 50), (51, 56), (57, 64), (65, 73), (74, 81), (82, 90), (91, 99)],
            names=COLUMNS,
            skiprows=SKIP_ROWS,
            dtype={"USAF": str, "WBAN": str, "ELEV_M": str, "BEGIN": str, "END": str},
            encoding='latin-1'
        )

        # Clean up whitespace from all string columns
        for col in ['USAF', 'WBAN', 'STATION_NAME', 'CTRY', 'ST', 'CALL', 'ELEV_M', 'BEGIN', 'END']:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip()

        # Rename STATION NAME to STATION_NAME for consistency (if it exists with space)
        if 'STATION NAME' in df.columns:
            df = df.rename(columns={'STATION NAME': 'STATION_NAME'})

        # Filter out NaN/bogus rows if the required ID columns are entirely empty
        df.dropna(subset=['USAF', 'WBAN'], how='all', inplace=True)
        df = format_isd_df(df)

        print(f"Scraping successful. Retrieved {len(df)} records.")
   
        return df

    except Exception as e:
        print(f"An error occurred during scraping: {e}")
        # Return an empty DataFrame on failure
        return pd.DataFrame()
    

def format_isd_df(df_isdhist):

    #Filter weird city names
    df_isdhist = df_isdhist[df_isdhist['WBAN'] != '27516']
    #https://www.ncdc.noaa.gov/data-access/land-based-station-data/station-metadata
    #https://data.nodc.noaa.gov/cgi-bin/iso?id=gov.noaa.ncdc:C00532#
    print(df_isdhist.shape)

    #filter out useless data
    df_isdhist = df_isdhist[df_isdhist['STATION_NAME'].notnull()]
    df_isdhist = df_isdhist[df_isdhist['USAF'].notnull()]
    df_isdhist = df_isdhist[df_isdhist['CTRY'].notnull()]
    df_isdhist = df_isdhist[df_isdhist['LAT'].notnull()]
    df_isdhist = df_isdhist[df_isdhist['LON'].notnull()]

    # Convert elevation to float
    df_isdhist['ELEV_M'] = pd.to_numeric(df_isdhist['ELEV_M'], errors='coerce')

    #convert dates as datetime objects
    # df_isdhist.to_csv('begin_column.csv')
    df_isdhist['BEGIN'] = df_isdhist['BEGIN'].apply(lambda x: datetime.strptime(x,'%Y%m%d'))
    df_isdhist['END'] = df_isdhist['END'].apply(lambda x: datetime.strptime(x,'%Y%m%d'))
    df_isdhist = df_isdhist[df_isdhist['END']-df_isdhist['BEGIN'] > timedelta(days=365)]

    #write to database
    print("about to print to database")
    df_isdhist.to_csv(index=False)
    #valueerror = df_isdhist.to_sql('isd_history', con=db.engine, if_exists='replace')
    print(df_isdhist.shape)
    return df_isdhist



# @app.route('/scrape_stations', methods=['GET'])
# def scrape_stations():
#     """
#     API endpoint to scrape the NOAA station data and return it as JSON.
#     The output is formatted for easy consumption by other applications.
#     """
#     df = scrape_data_to_dataframe()

#     if df.empty:
#         return jsonify({
#             "status": "error",
#             "message": "Failed to scrape or parse station data from the NOAA source."
#         }), 500

#     # Convert DataFrame to a list of records (JSON format)
#     # The 'index' is suppressed, and records are returned as key/value objects.
#     data_records = df.to_dict(orient='records')

#     return jsonify({
#         "status": "success",
#         "record_count": len(data_records),
#         "data": data_records
#     })

# @app.route('/', methods=['GET'])
# def index():
#     """
#     A simple root endpoint providing instructions for the API.
#     """
#     return (
#         "<h1>NOAA Station Data Scraper API</h1>"
#         "<p>Access the station history data by calling the <code>/scrape_stations</code> endpoint.</p>"
#         "<p>Example: <a href='/scrape_stations'>/scrape_stations</a></p>"
#     )

# if __name__ == '__main__':
#     # Flask runs in a standard thread/process, allowing it to serve the API
#     # directly once started.
#     app.run(debug=True)
