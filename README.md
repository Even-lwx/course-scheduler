# Course Scheduler Skill

`course-scheduler` is a Codex skill for arranging university course sections from raw course-table screenshots, OCR text, pasted schedule text, CSV, or structured JSON.

It ranks conflict-free schedules by compactness, continuous days, existing busy time, avoided teachers, and special handling for half-semester courses.

## Features

- Parse raw course-table information into a deterministic scheduling model.
- Enumerate all valid combinations across required courses.
- Detect conflicts by weekday, period, and overlapping week ranges.
- Prefer compact and continuous schedules.
- Treat existing classes or blocked time as occupied.
- Penalize avoided teachers, with an option to allow them only if they reduce active days.
- Let half-semester courses overflow outside the main compact schedule.
- Output ranked recommendations as text or JSON.

## Installation

Clone this repository into your Codex skills directory:

```bash
git clone https://github.com/Even-lwx/course-scheduler.git ~/.codex/skills/course-scheduler
```

Then invoke it in Codex:

```text
Use $course-scheduler to arrange these course sections with my preferences.
```

## CLI Usage

The bundled scheduler script accepts a structured JSON input file:

```bash
python scripts/schedule_courses.py input.json --top 10
python scripts/schedule_courses.py input.json --top 10 --format json
```

## Input Schema

Day numbers use `1=Monday` through `7=Sunday`. Periods are inclusive. `weeks` defaults to `[1, 17]` when omitted.

```json
{
  "courses": [
    {
      "name": "Deep Learning",
      "sections": [
        {
          "id": "B061045s-02",
          "teacher": "Teacher A",
          "capacity": "0/52",
          "tags": [],
          "meetings": [
            {"day": 1, "start": 3, "end": 5, "weeks": [1, 17]}
          ]
        }
      ]
    }
  ],
  "existing": [
    {
      "name": "Existing class",
      "meetings": [
        {"day": 3, "start": 6, "end": 9, "weeks": [1, 17]}
      ]
    }
  ],
  "preferences": {
    "ignore_capacity": true,
    "avoid_teachers": ["Teacher X"],
    "hard_avoid_teachers": [],
    "allow_if_reduces_days": ["Teacher X"],
    "overflow_courses": ["Machine Learning Practice"],
    "prefer_overflow_weeks": [[1, 9]],
    "prefer_overflow_days": [4],
    "core_days_preferred_sets": [[1, 2, 3], [2, 3, 4], [3, 4, 5]],
    "prefer_only_small_meetings_on_days": [{"day": 4, "max_end": 4}],
    "top_n": 10
  }
}
```

## Preference Guide

Use these fields to translate natural-language requirements:

- `existing`: fixed classes or blocked time.
- `avoid_teachers`: teachers to avoid when possible.
- `hard_avoid_teachers`: teachers that must never be selected.
- `allow_if_reduces_days`: avoided teachers that may be selected only when they improve the active-day objective.
- `overflow_courses`: courses that may break the main compact-day rule, such as half-semester labs.
- `prefer_overflow_weeks`: preferred week ranges for overflow courses.
- `prefer_overflow_days`: preferred weekdays for overflow courses.
- `core_days_preferred_sets`: preferred weekday groups for full-semester/core courses.
- `prefer_only_small_meetings_on_days`: soft rule for keeping a day light, such as Thursday morning only.

## Ranking

The scheduler treats each section as atomic. A plan is valid only when no selected meeting overlaps another selected meeting on the same weekday and overlapping week range.

Plans are ranked by:

1. Fewer active days for core courses plus existing busy time.
2. Fewer gaps between active weekdays.
3. Shorter weekday span.
4. Fewer empty periods inside each active day.
5. Preferred day sets and overflow-week preferences.
6. Avoided-teacher penalties and light-day preferences.

## Example Output

```text
Plan 1: Monday, Tuesday, Wednesday, Thursday
Core days: Monday, Tuesday, Wednesday
Week pattern: weeks 1-9: Monday, Tuesday, Wednesday, Thursday; weeks 10-17: Monday, Tuesday, Wednesday
- Deep Learning B061045s-02 | Teacher A: Monday periods 3-5
- Microcomputer Principles A0601660-03 | Teacher B: Monday periods 6-7; Wednesday periods 3-4
- Machine Learning Practice S0603910-05 | Teacher C: Thursday periods 6-9 (weeks 1-9)
```

## Development

Validate the skill metadata:

```bash
python path/to/skill-creator/scripts/quick_validate.py .
```

Check the scheduler syntax:

```bash
python -m py_compile scripts/schedule_courses.py
```

## License

Choose a license before publishing. MIT is a good default for a small reusable utility if you want permissive open-source reuse.
