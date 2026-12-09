import datetime
import json
import logging
import re
from dataclasses import asdict
from typing import Any, List, Optional, Tuple

from bs4 import BeautifulSoup
from google.protobuf import json_format
from models.proto.schedules_pb2 import Date, LocationSchedule, Schedule, Schedules
from schedule_scraper import ScheduleScraper

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(filename)s (%(lineno)d) - %(levelname)s - %(message)s",
)
LOGGER = logging.getLogger("json_schedule_generator")


class JsonScheduleGenerator:
    SEASONS = ["spring", "summer", "fall", "winter"]

    @staticmethod
    def create_schedules(
        *, schedules_soup: BeautifulSoup, today: Optional[datetime.date] = None
    ) -> Schedules:
        schedules_list = JsonScheduleGenerator._create_current_schedules(
            schedules_soup=schedules_soup, today=today or datetime.date.today()
        )
        for season in JsonScheduleGenerator.SEASONS:
            LOGGER.info(f"Creating schedule for {season}")
            table_id = f"accordion-{season}-schedule"
            schedule_soup = schedules_soup.find(id=table_id)
            if schedule_soup is None or not JsonScheduleGenerator._is_valid_schedule(
                schedule_soup=schedule_soup
            ):
                continue
            schedule = JsonScheduleGenerator._create_schedule(
                schedule_soup=schedule_soup
            )
            if any(existing.start == schedule.start for existing in schedules_list):
                continue
            schedules_list.append(schedule)
        JsonScheduleGenerator._validate_schedules(schedules=schedules_list)
        LOGGER.info("Created all schedules")
        JsonScheduleGenerator._populate_end_dates(schedules=schedules_list)
        schedules = Schedules()
        schedules.schedules.extend(schedules_list)
        return schedules

    @staticmethod
    def _is_valid_schedule(*, schedule_soup) -> bool:
        caption = JsonScheduleGenerator._get_caption(schedule_soup=schedule_soup)
        if caption is None:
            return False
        start = JsonScheduleGenerator._get_start_date(schedule_caption=caption)
        return start is not None

    @staticmethod
    def _get_caption(*, schedule_soup) -> Optional[str]:
        table_soup = schedule_soup.find("table", class_="cot-table")
        if table_soup is None:
            return None
        if table_soup.find("caption") is None:
            LOGGER.warning(
                f"Skipping {schedule_soup.get('id')}: its table has no caption"
            )
            return None
        return table_soup.find("caption").get_text()

    @staticmethod
    def _create_schedule(*, schedule_soup: BeautifulSoup) -> Schedule:
        locations = {}
        for location_schedule_soup in schedule_soup.find_all(
            "table", class_="cot-table"
        ):
            location, location_schedule = (
                JsonScheduleGenerator._create_location_schedule(
                    location_schedule_soup=location_schedule_soup
                )
            )
            locations[location] = location_schedule
        schedule = Schedule()
        schedule.name = schedule_soup.get("id").split("-")[1].capitalize()
        schedule.start.CopyFrom(
            datetime_date_to_date(
                JsonScheduleGenerator._get_start_date(
                    schedule_caption=JsonScheduleGenerator._get_caption(
                        schedule_soup=schedule_soup
                    )
                )
            )
        )
        for location, location_schedule in locations.items():
            schedule.locations[location].CopyFrom(location_schedule)
        return schedule

    MONTH_DAY_PATTERN = re.compile(
        r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})\b",
        re.IGNORECASE,
    )
    MAX_DAYS_AHEAD = 65

    @staticmethod
    def _create_current_schedules(
        *, schedules_soup: BeautifulSoup, today: datetime.date
    ) -> List[Schedule]:
        return [
            JsonScheduleGenerator._create_current_schedule(heading=heading, today=today)
            for heading in schedules_soup.find_all("h2")
            if "Schedule:" in heading.get_text()
        ]

    @staticmethod
    def _create_current_schedule(*, heading, today: datetime.date) -> Schedule:
        heading_text = " ".join(heading.get_text().split())
        LOGGER.info(f"Creating current schedule from {heading_text}")
        match = JsonScheduleGenerator.MONTH_DAY_PATTERN.search(
            heading_text.split("Schedule:", 1)[1]
        )
        if match is None:
            raise ValueError(f"No start date found in heading: {heading_text!r}")
        start = JsonScheduleGenerator._infer_start_date(
            month=match.group(1), day=int(match.group(2)), today=today
        )
        schedule = Schedule()
        schedule.name = heading_text.split()[0]
        schedule.start.CopyFrom(datetime_date_to_date(start))
        for sibling in heading.find_next_siblings():
            if sibling.name == "h2" or JsonScheduleGenerator._is_accordion(sibling):
                break
            tables = [sibling] if sibling.name == "table" else sibling.find_all("table")
            for table in tables:
                if "cot-table" not in table.get("class", []):
                    continue
                location, location_schedule = (
                    JsonScheduleGenerator._create_location_schedule(
                        location_schedule_soup=table
                    )
                )
                schedule.locations[location].CopyFrom(location_schedule)
        return schedule

    @staticmethod
    def _is_accordion(element) -> bool:
        return element.get("id", "").startswith("accordion-") or (
            element.find(id=re.compile(r"^accordion-")) is not None
        )

    @staticmethod
    def _infer_start_date(
        *, month: str, day: int, today: datetime.date
    ) -> datetime.date:
        latest = today + datetime.timedelta(days=JsonScheduleGenerator.MAX_DAYS_AHEAD)
        for year in (today.year + 1, today.year, today.year - 1):
            start = datetime.datetime.strptime(
                f"{month[:3]} {day} {year}", "%b %d %Y"
            ).date()
            if start <= latest:
                return start
        raise ValueError(f"Could not infer a year for {month} {day}")

    @staticmethod
    def _validate_schedules(*, schedules: List[Schedule]) -> None:
        if not schedules:
            raise ValueError("No schedules found on the page")
        for schedule in schedules:
            if not schedule.locations:
                raise ValueError(f"No locations found for the {schedule.name} schedule")
            for location, location_schedule in schedule.locations.items():
                if (
                    not location_schedule.departsCity
                    or not location_schedule.departsIsland
                ):
                    raise ValueError(
                        f"No departure times found for {location} in the {schedule.name} schedule"
                    )

    @staticmethod
    def _get_start_date(*, schedule_caption: str) -> Optional[datetime.date]:
        LOGGER.info("Finding start date")
        month, day, year = JsonScheduleGenerator.parse_date(schedule_caption)
        if any(info is None for info in [month, day, year]):
            return None
        return datetime.datetime.strptime(f"{month} {day} {year}", "%B %d %Y").date()

    @staticmethod
    def parse_date(sentence) -> Tuple[Optional[str], Optional[int], Optional[int]]:
        # Define the regex patterns for month, day, and year
        month_pattern = r"(January|February|March|April|May|June|July|August|September|October|November|December)"
        day_pattern = r"\b([1-9]|[12][0-9]|3[01])\b"
        year_pattern = r"\b(\d{4})\b"

        # Search for the patterns in the sentence
        month_match = re.search(month_pattern, sentence, re.IGNORECASE)
        day_match = re.search(day_pattern, sentence)
        year_match = re.search(year_pattern, sentence)

        # Extract the matched values
        month = month_match.group(0) if month_match else None
        day = int(day_match.group(0)) if day_match else None
        year = int(year_match.group(0)) if year_match else None

        return month, day, year

    @staticmethod
    def _create_location_schedule(
        *,
        location_schedule_soup: List[BeautifulSoup],
    ) -> Tuple[str, LocationSchedule]:
        location = location_schedule_soup.find("thead").find_all("th")[1].text
        LOGGER.info(f"Creating location schedule for {location}")
        location = " ".join(location.split()[1:])
        rows = [
            row.find_all("td")
            for row in location_schedule_soup.find("tbody").find_all("tr")
        ]
        departs_city = [
            JsonScheduleGenerator._format_time(time=row[0].text) for row in rows
        ]
        departs_island = [
            JsonScheduleGenerator._format_time(time=row[1].text) for row in rows
        ]
        location_schedule = LocationSchedule()
        location_schedule.departsCity.extend(departs_city)
        location_schedule.departsIsland.extend(departs_island)
        return location, location_schedule

    @staticmethod
    def _populate_end_dates(*, schedules: List) -> None:
        LOGGER.info("Populating end dates for schedules")
        schedules.sort(key=lambda schedule: date_to_datetime_date(schedule.start))
        for i in range(len(schedules) - 1):
            schedules[i].end.CopyFrom(
                datetime_date_to_date(
                    date_to_datetime_date(schedules[i + 1].start)
                    - datetime.timedelta(days=1)
                )
            )
        schedules[-1].end.CopyFrom(Date())

    TIME_PATTERN = re.compile(
        r"(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\b\.?", re.IGNORECASE
    )

    @staticmethod
    def _format_time(*, time: str) -> str:
        text = " ".join(time.split())
        if re.match(r"noon\b", text, re.IGNORECASE):
            return "12:00"
        if re.match(r"midnight\b", text, re.IGNORECASE):
            return "00:00"
        match = JsonScheduleGenerator.TIME_PATTERN.search(text)
        if match is None:
            raise ValueError(f"Could not parse time: {time!r}")
        hour, minute, meridiem = match.groups()
        time_obj = datetime.datetime.strptime(
            f"{hour}:{minute or '00'} {meridiem.upper()}M", "%I:%M %p"
        )
        return time_obj.strftime("%H:%M")


def datetime_date_to_date(date: datetime.date) -> Date:
    if date is None:
        return Date()
    result = Date()
    result.year = date.year
    result.month = date.month
    result.day = date.day
    return result


def date_to_datetime_date(date: Date) -> datetime.date:
    return datetime.date(year=date.year, month=date.month, day=date.day)


def custom_serializer(obj: Any) -> Any:
    if isinstance(obj, Date):
        return date_to_datetime_date(obj).isoformat()


def run():
    soup = ScheduleScraper.scrape_schedules()
    schedules = JsonScheduleGenerator.create_schedules(schedules_soup=soup)
    schedules_dict = json_format.MessageToDict(schedules)
    schedules_string = json.dumps(
        schedules_dict, ensure_ascii=False, default=custom_serializer, indent=4
    )
    schedules_string = schedules_string.replace("Departs_City", "Departs City").replace(
        "Departs_Island", "Departs Island"
    )
    LOGGER.info(f"Created schedules string: {schedules_string}")
    with open("../../output/schedule.json", "w") as f:
        f.write(schedules_string)
    LOGGER.info("Wrote schedules string to output/schedule.json")


if __name__ == "__main__":
    run()
