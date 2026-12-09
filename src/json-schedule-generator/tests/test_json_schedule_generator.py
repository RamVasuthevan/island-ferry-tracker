import datetime
import pathlib
import unittest

from bs4 import BeautifulSoup

from json_schedule_generator import JsonScheduleGenerator

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "ferry-routes-schedules.html"
HEADING = "Winter Schedule: October 14 to mid-April"


def create(html: str, today: datetime.date):
    return JsonScheduleGenerator.create_schedules(
        schedules_soup=BeautifulSoup(html, "html.parser"), today=today
    )


class CreateSchedulesTest(unittest.TestCase):
    def setUp(self):
        self.html = FIXTURE.read_text(encoding="utf-8")

    def test_saved_page(self):
        schedules = create(self.html, datetime.date(2026, 12, 7)).schedules
        self.assertEqual(len(schedules), 1)
        winter = schedules[0]
        self.assertEqual(winter.name, "Winter")
        self.assertEqual(
            (winter.start.year, winter.start.month, winter.start.day), (2026, 10, 14)
        )
        wards = winter.locations["Ward’s Island"]
        self.assertEqual(len(wards.departsCity), 25)
        self.assertEqual(len(wards.departsIsland), 25)
        self.assertEqual(wards.departsCity[0], "06:30")
        self.assertEqual(wards.departsCity[3], "08:15")
        self.assertEqual(wards.departsCity[8], "12:00")
        self.assertEqual(wards.departsIsland[13], "15:45")

    def test_start_year_before_and_after_new_year(self):
        for today in (
            datetime.date(2026, 10, 1),
            datetime.date(2027, 1, 5),
            datetime.date(2027, 4, 20),
        ):
            with self.subTest(today=today):
                winter = create(self.html, today).schedules[0]
                self.assertEqual(winter.start.year, 2026)

    def test_heading_posted_before_season_starts(self):
        html = self.html.replace(HEADING, "Spring Schedule: April 15 to mid-May")
        spring = create(html, datetime.date(2027, 4, 1)).schedules[0]
        self.assertEqual(
            (spring.start.year, spring.start.month, spring.start.day), (2027, 4, 15)
        )

    def test_wrapper_between_heading_and_table(self):
        html = self.html.replace(
            "<h3>Ward’s Island</h3>", "<div><p>Note</p></div><h3>Ward’s Island</h3>"
        )
        winter = create(html, datetime.date(2026, 12, 7)).schedules[0]
        self.assertEqual(len(winter.locations["Ward’s Island"].departsCity), 25)

    def test_heading_without_start_date_fails(self):
        html = self.html.replace(HEADING, "Spring Schedule: mid-April to mid-May")
        with self.assertRaisesRegex(ValueError, "No start date"):
            create(html, datetime.date(2027, 4, 20))

    def test_missing_heading_fails(self):
        html = self.html.replace(HEADING, "Winter Schedule")
        with self.assertRaisesRegex(ValueError, "No schedules"):
            create(html, datetime.date(2026, 12, 7))

    def test_missing_tables_fails(self):
        html = self.html.replace('class="cot-table"', 'class="other-table"')
        with self.assertRaisesRegex(ValueError, "No locations"):
            create(html, datetime.date(2026, 12, 7))


class FormatTimeTest(unittest.TestCase):
    def test_formats(self):
        cases = {
            "6:30 a.m.": "06:30",
            "8:15 a.m. *": "08:15",
            "3:45 p.m.†": "15:45",
            "Noon": "12:00",
            "12 p.m.": "12:00",
            "12:05 a.m.": "00:05",
            "11:15 PM": "23:15",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(
                    JsonScheduleGenerator._format_time(time=text), expected
                )

    def test_unparseable_time_fails(self):
        with self.assertRaisesRegex(ValueError, "Could not parse time"):
            JsonScheduleGenerator._format_time(time="TBD")


if __name__ == "__main__":
    unittest.main()
