import sqlite3
import unittest

from data.pipeline.build_event_first_controls import no_fire_window


class EventControlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.connection=sqlite3.connect(":memory:")
        self.connection.execute("CREATE TABLE events(grid_x INTEGER,grid_y INTEGER,event_date TEXT)")

    def tearDown(self) -> None:
        self.connection.close()

    def test_quiet_control_is_eligible(self) -> None:
        self.assertTrue(no_fire_window(self.connection,10,10,"2023-02-01"))

    def test_future_fire_rejects_control(self) -> None:
        self.connection.execute("INSERT INTO events VALUES(10,10,'2023-02-07')")
        self.assertFalse(no_fire_window(self.connection,10,10,"2023-02-01"))

    def test_neighbor_history_rejects_control(self) -> None:
        self.connection.execute("INSERT INTO events VALUES(9,11,'2023-01-31')")
        self.assertFalse(no_fire_window(self.connection,10,10,"2023-02-01"))


if __name__=="__main__":
    unittest.main()