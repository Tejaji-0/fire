import unittest
import sqlite3

import pandas as pd

from train_event_first_onset import grouped_split, grouped_partition, isolated_test_cohort


class EventSplitTests(unittest.TestCase):
    def test_shared_control_cells_join_groups(self) -> None:
        frame=pd.DataFrame([
            {"event_id":"first","scene_id":"one","grid_x":0,"grid_y":0,"observed_onset_date":"2023-01-01","label":1},
            {"event_id":"second","scene_id":"two","grid_x":10,"grid_y":10,"observed_onset_date":"2023-02-01","label":1},
            {"event_id":"first","scene_id":"one","grid_x":5,"grid_y":5,"observed_onset_date":"2023-01-01","label":0},
            {"event_id":"second","scene_id":"two","grid_x":5,"grid_y":5,"observed_onset_date":"2023-02-01","label":0},
        ])
        self.assertEqual(grouped_partition(frame).split_group.nunique(),1)

    def test_nonisolated_future_fire_is_not_relabelled_negative(self) -> None:
        with sqlite3.connect(":memory:") as connection:
            connection.execute("CREATE TABLE events(grid_x INTEGER,grid_y INTEGER,event_date TEXT)")
            connection.executemany("INSERT INTO events VALUES(?,?,?)",[(10,10,"2024-02-07"),(11,10,"2024-02-04")])
            source=pd.DataFrame([{"sample_id":"ambiguous","grid_x":10,"grid_y":10,"prediction_date":"2024-02-01","label":1}])
            kept,excluded=isolated_test_cohort(source,connection)
            self.assertTrue(kept.empty)
            self.assertEqual(excluded[0]["sample_id"],"ambiguous")

    def test_shared_scene_and_nearby_onsets_stay_together(self) -> None:
        anchors=pd.DataFrame([
            {"event_id":"first","scene_id":"scene-a","grid_x":0,"grid_y":0,"observed_onset_date":"2023-01-01","label":1},
            {"event_id":"second","scene_id":"scene-a","grid_x":50,"grid_y":50,"observed_onset_date":"2023-01-20","label":1},
            {"event_id":"third","scene_id":"scene-b","grid_x":1,"grid_y":1,"observed_onset_date":"2023-01-02","label":1},
        ])
        controls=anchors.copy()
        controls["label"]=0
        frame=pd.concat([anchors,controls],ignore_index=True)
        assigned=grouped_split(frame)
        self.assertEqual(assigned.nunique(),1)
        self.assertEqual(frame.assign(split=assigned).groupby("event_id").split.nunique().max(),1)
        self.assertEqual(assigned.tolist(),grouped_split(frame).tolist())


if __name__=="__main__":
    unittest.main()