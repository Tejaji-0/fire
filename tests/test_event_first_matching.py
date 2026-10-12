import sqlite3
import unittest

import pandas as pd

from data.pipeline.match_onsets_to_emit import match_event, quiet


class EventFirstTests(unittest.TestCase):
    def test_pre_forecast_not_just_pre_fire(self) -> None:
        event={"prediction_date":"2023-03-10","longitude":78.0,"latitude":22.0}
        polygon=[["21 77 21 79 23 79 23 77 21 77"]]
        scenes=[{"scene_id":"safe","granule_id":"fixture","time_start":"2023-03-01T00:00:00Z","time_end":"2023-03-01T00:01:00Z","polygons":polygon},{"scene_id":"leaks","granule_id":"fixture","time_start":"2023-03-11T00:00:00Z","time_end":"2023-03-11T00:01:00Z","polygons":polygon}]
        result=match_event(event,scenes,30)
        self.assertEqual(result["scene_id"],"safe")
        self.assertIsNone(match_event(event,scenes,7))

    def test_point_outside_scene_has_no_match(self) -> None:
        scene={"scene_id":"fixture","granule_id":"fixture","time_start":"2023-03-01T00:00:00Z","time_end":"2023-03-01T00:01:00Z","polygons":[["21 77 21 79 23 79 23 77 21 77"]]}
        self.assertIsNone(match_event({"prediction_date":"2023-03-10","longitude":80,"latitude":22},[scene],30))

    def test_exact_neighbor_lookback(self) -> None:
        with sqlite3.connect(":memory:") as connection:
            connection.execute("CREATE TABLE events(grid_x INTEGER,grid_y INTEGER,event_date TEXT)")
            connection.execute("INSERT INTO events VALUES(11,9,'2023-01-02')")
            self.assertFalse(quiet(connection,10,10,pd.Timestamp("2023-02-01")))
            self.assertTrue(quiet(connection,10,10,pd.Timestamp("2023-02-02")))


if __name__=="__main__":
    unittest.main()