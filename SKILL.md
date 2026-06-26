---
name: course-scheduler
description: Arrange university course sections from raw course-table screenshots, OCR text, pasted schedule text, CSV, or JSON. Use when the user wants conflict-free course selection, compact/continuous weekly schedules, avoidance of teachers or time slots, treatment of half-semester classes as optional overflow, or ranked alternatives with explanations.
---

# Course Scheduler

## Workflow

1. Extract every selectable section from the user's raw input.
   - For screenshots, inspect/OCR the image and manually verify course name, section id, teacher, weeks, weekday, and period.
   - Ignore capacity/full-status unless the user explicitly says capacity matters.
   - Preserve multi-meeting sections as one section with multiple time blocks.
2. Convert sections and requirements into the JSON schema below.
3. Run `scripts/schedule_courses.py` for deterministic conflict checking and ranking when there are more than a few combinations.
4. Return the best plan first, then concise alternatives and caveats.
5. Call out any assumption that affects validity, especially ambiguous existing classes, week ranges, or OCR uncertainty.

## JSON Input

Use this shape when invoking the script:

```json
{
  "courses": [
    {
      "name": "深度学习",
      "sections": [
        {
          "id": "B061045s-02",
          "teacher": "杨玲波",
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
      "name": "已有课",
      "meetings": [
        {"day": 3, "start": 6, "end": 9, "weeks": [1, 17]}
      ]
    }
  ],
  "preferences": {
    "ignore_capacity": true,
    "avoid_teachers": ["赵伟杰"],
    "hard_avoid_teachers": [],
    "allow_if_reduces_days": ["赵伟杰"],
    "overflow_courses": ["机器学习课程实践"],
    "prefer_overflow_weeks": [[1, 9]],
    "prefer_overflow_days": [4],
    "core_days_preferred_sets": [[1, 2, 3], [2, 3, 4], [3, 4, 5]],
    "prefer_only_small_meetings_on_days": [{"day": 4, "max_end": 4}],
    "top_n": 10
  }
}
```

Day numbers are `1=周一` through `7=周日`. Periods are inclusive. `weeks` defaults to `[1,17]` if omitted.

## Requirement Parsing

Translate natural-language requirements into preferences:

- "尽量紧凑/连续" -> minimize core day count, day-span gaps, and daily empty periods.
- "周一到周三上课，周四周五不上" -> add `[1,2,3]` to `core_days_preferred_sets`.
- "半学期课可以破坏完整天数规则" -> add that course name to `overflow_courses`.
- "只要1-9周上完" -> add `[[1,9]]` to `prefer_overflow_weeks`.
- "避雷某老师" -> add to `avoid_teachers`; use `hard_avoid_teachers` only when the user says absolutely cannot choose.
- "如果能少上一天也可以选" -> add that teacher to `allow_if_reduces_days`.
- "周三下午有课" -> add an `existing` block. If the exact period is unknown, ask or state the assumed block.

## Script Usage

Write the JSON to a temporary file, then run:

```bash
python scripts/schedule_courses.py input.json --top 10
```

Use `--format json` when another tool needs machine-readable output.

## Ranking Rules

Treat each section as atomic. A plan is valid only when no meeting overlaps another meeting on the same day and overlapping week range.

The script ranks by:

1. Validity and hard constraints.
2. Core courses only: fewer active days, fewer gaps between active weekdays, shorter weekday span, fewer daily empty periods.
3. Existing classes count as occupied time when judging whether a day is already active.
4. Overflow courses: prefer requested week ranges and preferred overflow days before optimizing total days.
5. Avoided teachers: penalize, but allow when they improve the day-count objective and are listed in `allow_if_reduces_days`.
6. Soft shape preferences, such as keeping Thursday to short morning classes.

## Response Format

Return:

- One recommended table with course, section id, teacher, and time.
- A week-pattern summary, for example "1-9周: 周一到周四；10-17周: 周一到周三".
- Why this plan wins under the user's stated priorities.
- 2-3 equivalent substitutions when useful.
- A short warning for assumptions or OCR uncertainty.

Keep the answer direct. Do not include internal scoring arrays unless the user asks for them.
