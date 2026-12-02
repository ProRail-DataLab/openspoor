import pandas as pd
from loguru import logger

from ..utils.common import read_config
from ..utils.safe_requests import SafeRequest

config = read_config()


class TransformerGeocodeToCoordinates:
    """
    Transforms dataframes with geocode kilometer information to contain
    coordinates, either Rijksdriehoek or GPS.
    """

    def __init__(
        self, geocode_column: str, geocode_km_column: str, coordinate_system
    ):
        """
        Parameters
        ----------
        geocode_column : str
            Name of the geocode column.
        geocode_km_column : str
            Name of the geocode kilometer column.
        coordinate_system : str
            The coordinate system in which to return the coordinates
            (Rijksdriehoek or GPS).
        """

        self.geocode = geocode_column
        self.geocode_km = geocode_km_column
        if coordinate_system == "Rijksdriehoek":
            self.mapservices_url = config["geocode_to_xy_rd_url"]
        elif coordinate_system == "GPS":
            self.mapservices_url = config["geocode_to_xy_wgs_url"]
        else:
            raise ValueError("coordinate_system is unknown")

    def fit(self):
        """
        Fit method is redundant but included for consistency
        with other Transformers.

        Returns
        -------
        self
            The instance itself.
        """
        return self

    def transform(self, df: pd.DataFrame):
        """
        Adds x and y columns to a Pandas DataFrame based on
        `self.coordinate_system`.

        Parameters
        ----------
        df : pandas.DataFrame
            DataFrame containing `self.geocode` and `self.geocode_km` columns.

        Returns
        -------
        pandas.DataFrame
            DataFrame with added x and y coordinate columns. Rows that the
            ProRail API cannot project are omitted.
        """
        # These steps preserve the original types of the dataframe
        original_index = df.index
        original_geocode_values = df[self.geocode]

        df[self.geocode] = df[self.geocode].apply(lambda x: str(x).zfill(3))
        xy_information = self._geocode_naar_xy(df)

        df_with_xy = df.merge(
            xy_information, how="left", on=[self.geocode, self.geocode_km]
        )

        df_with_xy.index = original_index
        df_with_xy[self.geocode] = original_geocode_values
        return df_with_xy.dropna(subset=["x", "y"])

    def _geocode_naar_xy(self, input_df):
        """
        Use the ProRail mapservices to get a dataframe listing all geocode
        kilometer with their matching xy coordinates

        :param input_df: pandas dataframe containing self.geocode and
                         self.geocode_km column
        :return: A dataframe, with columns with geocode location and
                 coordinates.
        """
        input_json = self._make_json_for_geocode_to_xy_api(input_df)

        response_json = SafeRequest().get_json(
            "POST", self.mapservices_url, input_json
        )
        return self._transform_xy_json_to_df(response_json)

    def _make_json_for_geocode_to_xy_api(self, input_df):
        """
        Prepares `input_df` for use as JSON input in the
        `self.mapservices_url` call.

        Parameters
        ----------
        input_df : pandas.DataFrame
            DataFrame containing `self.geocode` and `self.geocode_km` columns.

        Returns
        -------
        dict
            Dictionary formatted for the API request.
        """
        unique_points = input_df[
            [self.geocode, self.geocode_km]
        ].drop_duplicates()
        features = [
            {
                "geometry": {"type": "Point", "coordinates": [0, 0]},
                "properties": {
                    "GEOCODE": str(row[self.geocode]).zfill(3),
                    "KM_GEOCODE": row[self.geocode_km],
                },
            }
            for _, row in unique_points.iterrows()
        ]

        return {
            "name": "JSONFeature",
            "type": "GeocodePunten",
            "features": features,
        }

    def _transform_xy_json_to_df(self, api_response_json):
        """
        Transforms JSON output from `self.mapservices_url`
        into a Pandas DataFrame.

        Parameters
        ----------
        api_response_json : dict
            Dictionary obtained from `self.mapservices_url`.

        Returns
        -------
        pandas.DataFrame
            DataFrame containing geocode and x, y coordinate information.
        """
        rows = []
        for feature in api_response_json.get("features", []):
            properties = feature.get("properties", {})
            if properties.get("foutmelding"):
                logger.warning(
                    "Skipping unprojectable geocode {} at kilometer {}: {}",
                    properties.get("GEOCODE"),
                    properties.get("KM_GEOCODE"),
                    properties["foutmelding"],
                )
                continue

            geometry = feature.get("geometry")
            if not geometry or len(geometry.get("coordinates", [])) != 2:
                raise ValueError(
                    "ProRail geocoding API response has no valid coordinates."
                )

            coordinates = geometry["coordinates"]
            rows.append(
                {
                    self.geocode: properties["GEOCODE"],
                    self.geocode_km: properties["KM_GEOCODE"],
                    "x": float(coordinates[1]),
                    "y": float(coordinates[0]),
                }
            )

        return pd.DataFrame(
            rows, columns=[self.geocode, self.geocode_km, "x", "y"]
        )
