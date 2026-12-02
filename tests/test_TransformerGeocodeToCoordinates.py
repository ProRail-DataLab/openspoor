import pandas as pd

from openspoor.transformers import TransformerGeocodeToCoordinates


class Test:
    def test_make_json_for_geocode_to_xy_api(self):
        geocode_transformer = TransformerGeocodeToCoordinates(
            geocode_column="Geocode",
            geocode_km_column="geocode_km",
            coordinate_system="Rijksdriehoek",
        )
        input_data = pd.DataFrame(
            data={
                "Geocode": ["112", "112", "112", "009", "009", "009"],
                "geocode_km": [77, 76, 77, 115.208, 115.183, 115.208],
                "some_data": ["a", "b", "c", "d", "e", "f"],
            },
            index=[66, 11, 55, 44, 33, 22],
        )
        result_json = geocode_transformer._make_json_for_geocode_to_xy_api(
            input_data
        )
        expected_json = {
            "name": "JSONFeature",
            "type": "GeocodePunten",
            "features": [
                {
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {"GEOCODE": "112", "KM_GEOCODE": 77.0},
                },
                {
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {"GEOCODE": "112", "KM_GEOCODE": 76.0},
                },
                {
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {
                        "GEOCODE": "009",
                        "KM_GEOCODE": 115.208,
                    },
                },
                {
                    "geometry": {"type": "Point", "coordinates": [0, 0]},
                    "properties": {
                        "GEOCODE": "009",
                        "KM_GEOCODE": 115.183,
                    },
                },
            ],
        }

        assert result_json == expected_json

    def test_geocode_naar_xy_uses_post_for_request_body(self, monkeypatch):
        geocode_transformer = TransformerGeocodeToCoordinates(
            geocode_column="Geocode",
            geocode_km_column="geocode_km",
            coordinate_system="Rijksdriehoek",
        )
        input_data = pd.DataFrame({"Geocode": ["112"], "geocode_km": [77]})
        request = {}

        def mock_get_json(self, request_type, url, body=None):
            request["method"] = request_type
            request["body"] = body
            return {"features": []}

        monkeypatch.setattr(
            "openspoor.utils.safe_requests.SafeRequest.get_json",
            mock_get_json,
        )

        geocode_transformer._geocode_naar_xy(input_data)

        assert request["method"] == "POST"
        assert request["body"]["type"] == "GeocodePunten"

    def test_transform_skips_unprojectable_geocodes(self, monkeypatch):
        geocode_transformer = TransformerGeocodeToCoordinates(
            geocode_column="Geocode",
            geocode_km_column="geocode_km",
            coordinate_system="Rijksdriehoek",
        )
        api_response = {
            "features": [
                {
                    "properties": {
                        "GEOCODE": "103",
                        "KM_GEOCODE": 17.845,
                        "foutmelding": (
                            "Kan feature met GEOCODE = 103 en KM_GEOCODE = "
                            "17.845 niet projecteren op de Spoorbaanhartlijn."
                        ),
                    },
                    "geometry": None,
                },
                {
                    "properties": {"GEOCODE": "112", "KM_GEOCODE": 77.0},
                    "geometry": {"coordinates": [52.0, 4.0]},
                },
            ]
        }

        monkeypatch.setattr(
            "openspoor.utils.safe_requests.SafeRequest.get_json",
            lambda *args, **kwargs: api_response,
        )
        input_data = pd.DataFrame(
            {"Geocode": ["103", "112"], "geocode_km": [17.845, 77]},
            index=[10, 20],
        )

        output = geocode_transformer.transform(input_data)

        expected = pd.DataFrame(
            {
                "Geocode": ["112"],
                "geocode_km": [77.0],
                "x": [4.0],
                "y": [52.0],
            },
            index=[20],
        )
        pd.testing.assert_frame_equal(output, expected)

    def test_transform_xy_json_to_df_rd_sample(self):
        geocode_transformer = TransformerGeocodeToCoordinates(
            geocode_column="Geocode",
            geocode_km_column="geocode_km",
            coordinate_system="Rijksdriehoek",
        )
        input_json = {
            "features": [
                {
                    "properties": {"GEOCODE": "A", "KM_GEOCODE": 123},
                    "geometry": {"coordinates": ["2.0", "3.1"]},
                },
                {
                    "properties": {"GEOCODE": "A", "KM_GEOCODE": 456},
                    "geometry": {"coordinates": ["13.0", "10.1"]},
                },
                {
                    "properties": {"GEOCODE": "B", "KM_GEOCODE": 333},
                    "geometry": {"coordinates": ["5.0", "333.1"]},
                },
            ]
        }

        output_df = geocode_transformer._transform_xy_json_to_df(input_json)

        expected_df = pd.DataFrame(
            {
                "Geocode": ["A", "A", "B"],
                "geocode_km": [123, 456, 333],
                "x": [3.1, 10.1, 333.1],
                "y": [2.0, 13.0, 5.0],
            }
        )

        pd.testing.assert_frame_equal(output_df, expected_df)

    def test_transform_xy_json_to_df_gps_sample(self):
        geocode_transformer = TransformerGeocodeToCoordinates(
            geocode_column="Geocode",
            geocode_km_column="geocode_km",
            coordinate_system="GPS",
        )
        input_json = {
            "features": [
                {
                    "properties": {"GEOCODE": "A", "KM_GEOCODE": 123},
                    "geometry": {"coordinates": ["2.0", "3.1"]},
                }
            ]
        }

        output_df = geocode_transformer._transform_xy_json_to_df(input_json)

        expected_df = pd.DataFrame(
            {"Geocode": ["A"], "geocode_km": [123], "x": [3.1], "y": [2.0]}
        )

        pd.testing.assert_frame_equal(output_df, expected_df)
