#!/usr/bin/env python3
"""Enumerate and rank conflict-free university course schedules."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

DAY_NAMES = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"]


@dataclass(frozen=True)
class Meeting:
    day: int
    start: int
    end: int
    week_start: int = 1
    week_end: int = 17

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Meeting":
        weeks = data.get("weeks", [1, 17])
        return cls(
            day=int(data["day"]),
            start=int(data["start"]),
            end=int(data["end"]),
            week_start=int(weeks[0]),
            week_end=int(weeks[1]),
        )

    def overlaps(self, other: "Meeting") -> bool:
        return (
            self.day == other.day
            and max(self.start, other.start) <= min(self.end, other.end)
            and max(self.week_start, other.week_start) <= min(self.week_end, other.week_end)
        )

    def label(self) -> str:
        weeks = "" if (self.week_start, self.week_end) == (1, 17) else f"({self.week_start}-{self.week_end}周)"
        return f"{DAY_NAMES[self.day]}第{self.start}-{self.end}节{weeks}"


@dataclass(frozen=True)
class Section:
    course_name: str
    section_id: str
    teacher: str
    meetings: tuple[Meeting, ...]
    tags: tuple[str, ...] = ()
    capacity: str = ""
    fixed: bool = False

    @classmethod
    def from_json(cls, course_name: str, data: dict[str, Any], fixed: bool = False) -> "Section":
        return cls(
            course_name=course_name,
            section_id=str(data.get("id", course_name)),
            teacher=str(data.get("teacher", "")),
            meetings=tuple(Meeting.from_json(m) for m in data.get("meetings", [])),
            tags=tuple(str(t) for t in data.get("tags", [])),
            capacity=str(data.get("capacity", "")),
            fixed=fixed,
        )

    def is_overflow(self, overflow_courses: set[str]) -> bool:
        return self.course_name in overflow_courses or any(tag in overflow_courses for tag in self.tags)


def has_conflict(sections: list[Section]) -> tuple[Section, Section] | None:
    items: list[tuple[Section, Meeting]] = []
    for section in sections:
        items.extend((section, meeting) for meeting in section.meetings)
    for left_index, (left_section, left_meeting) in enumerate(items):
        for right_section, right_meeting in items[left_index + 1 :]:
            if left_meeting.overlaps(right_meeting):
                return left_section, right_section
    return None


def active_days(sections: list[Section]) -> list[int]:
    return sorted({meeting.day for section in sections for meeting in section.meetings})


def day_gap_count(days: list[int]) -> int:
    if not days:
        return 0
    return days[-1] - days[0] + 1 - len(days)


def day_span(days: list[int]) -> int:
    if not days:
        return 0
    return days[-1] - days[0] + 1


def daily_empty_periods(sections: list[Section]) -> int:
    total = 0
    for day in active_days(sections):
        meetings = sorted(
            (meeting for section in sections for meeting in section.meetings if meeting.day == day),
            key=lambda meeting: (meeting.start, meeting.end),
        )
        if not meetings:
            continue
        start = min(meeting.start for meeting in meetings)
        end = max(meeting.end for meeting in meetings)
        occupied = sum(meeting.end - meeting.start + 1 for meeting in meetings)
        total += (end - start + 1) - occupied
    return total


def preferred_set_penalty(days: list[int], preferred_sets: list[list[int]]) -> int:
    if not preferred_sets:
        return 0
    day_set = set(days)
    return min(len(day_set.symmetric_difference(set(candidate))) for candidate in preferred_sets)


def teacher_penalty(
    sections: list[Section],
    avoid_teachers: set[str],
    allow_if_reduces_days: set[str],
    best_clean_core_day_count: int,
    core_day_count: int,
) -> int:
    penalty = 0
    for section in sections:
        teachers = {part.strip() for part in section.teacher.replace("、", "/").split("/") if part.strip()}
        avoided = teachers & avoid_teachers
        if not avoided:
            continue
        if avoided & allow_if_reduces_days and core_day_count < best_clean_core_day_count:
            continue
        penalty += 1
    return penalty


def overflow_week_penalty(section: Section, preferred_weeks: list[list[int]]) -> int:
    if not preferred_weeks:
        return 0
    actual = {(meeting.week_start, meeting.week_end) for meeting in section.meetings}
    wanted = {(int(item[0]), int(item[1])) for item in preferred_weeks}
    return 0 if actual & wanted else 1


def small_meeting_penalty(sections: list[Section], rules: list[dict[str, Any]]) -> int:
    penalty = 0
    for rule in rules:
        day = int(rule["day"])
        max_end = int(rule.get("max_end", 99))
        for section in sections:
            for meeting in section.meetings:
                if meeting.day == day and meeting.end > max_end:
                    penalty += 1
    return penalty


def format_days(days: list[int]) -> str:
    return "、".join(DAY_NAMES[day] for day in days)


def week_pattern(sections: list[Section]) -> str:
    meetings = [meeting for section in sections for meeting in section.meetings]
    if not meetings:
        return ""
    breakpoints = {meeting.week_start for meeting in meetings}
    breakpoints.update(meeting.week_end + 1 for meeting in meetings)
    ordered = sorted(breakpoints)
    ranges = [
        (ordered[index], ordered[index + 1] - 1)
        for index in range(len(ordered) - 1)
        if ordered[index] <= ordered[index + 1] - 1
    ]
    parts = []
    for week_start, week_end in ranges:
        active = [
            section
            for section in sections
            if any(meeting.week_start <= week_end and week_start <= meeting.week_end for meeting in section.meetings)
        ]
        parts.append(f"{week_start}-{week_end}周: {format_days(active_days(active))}")
    return "；".join(parts)


def load_input(path: Path) -> tuple[list[dict[str, Any]], list[Section], dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    courses = data["courses"]
    existing = [
        Section.from_json(item.get("name", "已有课"), {"id": item.get("id", item.get("name", "已有课")), **item}, fixed=True)
        for item in data.get("existing", [])
    ]
    return courses, existing, data.get("preferences", {})


def enumerate_plans(courses: list[dict[str, Any]], existing: list[Section], preferences: dict[str, Any]) -> list[dict[str, Any]]:
    hard_avoid = set(preferences.get("hard_avoid_teachers", []))
    course_sections: list[list[Section]] = []
    for course in courses:
        sections = [
            Section.from_json(course["name"], section)
            for section in course.get("sections", [])
            if not ({part.strip() for part in str(section.get("teacher", "")).replace("、", "/").split("/")} & hard_avoid)
        ]
        if not sections:
            raise ValueError(f"No selectable sections remain for {course['name']}")
        course_sections.append(sections)

    overflow_courses = set(preferences.get("overflow_courses", []))
    preferred_sets = preferences.get("core_days_preferred_sets", [])
    preferred_overflow_days = set(int(day) for day in preferences.get("prefer_overflow_days", []))
    preferred_overflow_weeks = preferences.get("prefer_overflow_weeks", [])
    avoid_teachers = set(preferences.get("avoid_teachers", []))
    allow_if_reduces_days = set(preferences.get("allow_if_reduces_days", []))
    small_rules = preferences.get("prefer_only_small_meetings_on_days", [])

    valid_raw: list[tuple[list[Section], list[Section], list[Section]]] = []
    best_clean_core_day_count = 99
    for choice in itertools.product(*course_sections):
        selected = list(choice)
        fixed_plan = selected + existing
        if has_conflict(fixed_plan):
            continue
        core = [section for section in selected if not section.is_overflow(overflow_courses)]
        overflow = [section for section in selected if section.is_overflow(overflow_courses)]
        core_with_existing = core + existing
        core_day_count = len(active_days(core_with_existing))
        if teacher_penalty(selected, avoid_teachers, set(), 0, core_day_count) == 0:
            best_clean_core_day_count = min(best_clean_core_day_count, core_day_count)
        valid_raw.append((selected, core, overflow))

    if best_clean_core_day_count == 99:
        best_clean_core_day_count = min(
            len(active_days(core + existing))
            for _, core, _ in valid_raw
        )

    plans: list[dict[str, Any]] = []
    for selected, core, overflow in valid_raw:
        full = selected + existing
        core_with_existing = core + existing
        core_days = active_days(core_with_existing)
        full_days = active_days(full)
        core_day_count = len(core_days)
        overflow_day_penalty = sum(
            0 if any(meeting.day in preferred_overflow_days for meeting in section.meetings) else 1
            for section in overflow
            if preferred_overflow_days
        )
        overflow_weeks = sum(overflow_week_penalty(section, preferred_overflow_weeks) for section in overflow)
        score = (
            core_day_count,
            teacher_penalty(selected, avoid_teachers, allow_if_reduces_days, best_clean_core_day_count, core_day_count),
            day_gap_count(core_days),
            day_span(core_days),
            daily_empty_periods(core_with_existing),
            preferred_set_penalty(core_days, preferred_sets),
            overflow_weeks,
            overflow_day_penalty,
            len(full_days),
            day_gap_count(full_days),
            day_span(full_days),
            daily_empty_periods(full),
            small_meeting_penalty(full, small_rules),
        )
        plans.append(
            {
                "score": score,
                "sections": selected,
                "core_days": core_days,
                "full_days": full_days,
                "week_pattern": week_pattern(full),
            }
        )
    return sorted(plans, key=lambda item: item["score"])


def render_text(plans: list[dict[str, Any]], top: int) -> str:
    lines: list[str] = []
    for index, plan in enumerate(plans[:top], start=1):
        lines.append(f"方案 {index}: {format_days(plan['full_days'])}")
        lines.append(f"核心天: {format_days(plan['core_days'])}")
        lines.append(f"周次: {plan['week_pattern']}")
        for section in plan["sections"]:
            time_text = "；".join(meeting.label() for meeting in section.meetings)
            teacher = f" | {section.teacher}" if section.teacher else ""
            lines.append(f"- {section.course_name} {section.section_id}{teacher}: {time_text}")
        lines.append("")
    return "\n".join(lines).strip()


def render_json(plans: list[dict[str, Any]], top: int) -> str:
    payload = []
    for plan in plans[:top]:
        payload.append(
            {
                "score": list(plan["score"]),
                "core_days": plan["core_days"],
                "full_days": plan["full_days"],
                "week_pattern": plan["week_pattern"],
                "sections": [
                    {
                        "course": section.course_name,
                        "id": section.section_id,
                        "teacher": section.teacher,
                        "meetings": [
                            {
                                "day": meeting.day,
                                "start": meeting.start,
                                "end": meeting.end,
                                "weeks": [meeting.week_start, meeting.week_end],
                                "label": meeting.label(),
                            }
                            for meeting in section.meetings
                        ],
                    }
                    for section in plan["sections"]
                ],
            }
        )
    return json.dumps(payload, ensure_ascii=False, indent=2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input JSON file")
    parser.add_argument("--top", type=int, default=None, help="Number of plans to print")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args()

    courses, existing, preferences = load_input(args.input)
    plans = enumerate_plans(courses, existing, preferences)
    top = args.top or int(preferences.get("top_n", 10))

    if args.format == "json":
        print(render_json(plans, top))
    else:
        print(render_text(plans, top))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
