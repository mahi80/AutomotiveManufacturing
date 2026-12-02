import datetime as dt

import pytest

from intake.dates import find_dates, leftovers, shift_text


@pytest.mark.parametrize("text, expected", [
    ("7 Jan 2026, shift B", "2026-01-07"), ("2026-01-22", "2026-01-22"), ("08.01.2026", "2026-01-08"), ("8/1/26", "2026-01-08"),
    ("13/04/2026", "2026-04-13"), ("04/13/2026", "2026-04-13"), ("January 8, 2026", "2026-01-08"), ("8th January 2026", "2026-01-08"),
    ("08-Jan-26", "2026-01-08"), ("At Customer A's assembly line, 7 Jan 2026 15:00", "2026-01-07"), ("9 MAR 2026", "2026-03-09"),
])
def test_dates_are_found_in_the_spellings_plants_use(text, expected):
    assert [f.date.isoformat() for f in find_dates(text)] == [expected]


def test_two_part_numeric_dates_are_read_day_first_unless_told_otherwise():
    assert find_dates("03/04/2026")[0].date == dt.date(2026, 4, 3)
    assert find_dates("03/04/2026", day_first=False)[0].date == dt.date(2026, 3, 4)


@pytest.mark.parametrize("text", ["plated from 05.01.2026. Lots waited", "repaired at 05:40 on 06.01.2026.", "(08.01.2026)", "on 08.01.2026, by the inspector", "2026-01-22."])
def test_a_date_that_ends_a_sentence_is_still_a_date(text):
    """A date followed by a full stop was once missed, and so left unmoved in a coded copy."""
    moved, count = shift_text(text, -245)
    assert count == 1 and "2026" not in moved


@pytest.mark.parametrize("text", ["between 8.95 and 9.05 mm", "clause 1.5.3", "IP 10.0.0.1", "4.4 to 8.5 hours", "PO/25/1187 and GRN/26/0031", "lot B26/0412", "heat 56102"])
def test_numbers_that_are_not_dates_are_left_alone(text):
    assert find_dates(text) == [] and shift_text(text, -245) == (text, 0) and leftovers(text) == []


def test_a_moved_date_keeps_the_way_it_was_written():
    assert shift_text("7 Jan 2026 and 08.01.2026 and 2026-01-09 and January 8, 2026 and 08-Jan-26", -7)[0] == "31 Dec 2025 and 01.01.2026 and 2026-01-02 and January 1, 2026 and 01-Jan-26"


@pytest.mark.parametrize("text, kinds", [
    ("failed at 22:10 on 5 Jan and was repaired on 6 Jan", ["day and month without a year"] * 2),
    ("Build week 3 of 2026", ["year", "week number"]),
    ("31.02.2026", ["text that looks like a date"]),
    ("8D-2026-003", ["year"]),
    ("FY 2025-26", ["year"]),
    ("Jan 5 night shift", ["month and day without a year"]),
])
def test_what_could_still_give_a_date_away_is_reported(text, kinds):
    assert sorted(kind for kind, _ in leftovers(text)) == sorted(kinds)


def test_a_whole_date_is_not_reported_as_a_leftover():
    assert leftovers("10 Sep 2025 15:00, 11-Sep-25, 2025-09-11, Sept 5, 2025") == []
