"""AI orchestration: call Ollama, parse and strictly validate output.

Model output is never trusted — every field is validated before it can be
persisted (AGENTS.md §9). Malformed output gets one correction retry,
then a controlled error. Nothing malformed is ever saved.
"""

import json
import logging
import math

from django.conf import settings

from . import client
from .prompts.roadmap import (
    ROADMAP_JSON_SCHEMA,
    ROADMAP_PROMPT_VERSION,
    ROADMAP_REVISION_PROMPT_VERSION,
    build_roadmap_prompt,
    build_roadmap_revision_prompt,
)

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2
# Roadmap-only generation budget: the validated draft JSON fits well
# inside 2048 tokens, and a smaller context keeps CPU decoding fast.
ROADMAP_NUM_CTX = 8192
ROADMAP_NUM_PREDICT = 4096
# Lower temperature keeps the small local model closer to the prompt's
# structural rules (task counts, depends_on indexes).
ROADMAP_TEMPERATURE = 0.1
MIN_TASK_MINUTES = 5
MAX_TASK_MINUTES = 240
DAYS_PER_SPRINT = 7
DEFAULT_TARGET_DURATION_DAYS = 30
MAX_TARGET_DURATION_DAYS = 365

# Workload guardrails with tolerance so honest plans are not rejected.
SPRINT_CAP_FACTOR = 1.5
DAY_CAP_FACTOR = 1.5


class RoadmapValidationError(Exception):
    """The model output failed schema or sanity validation."""


class RoadmapGenerationError(Exception):
    """Generation failed after retries (unavailable handled separately)."""


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _req_str(value, field: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise RoadmapValidationError(f"{field} must be a string")
    value = value.strip()
    if not value:
        raise RoadmapValidationError(f"{field} must not be empty")
    if len(value) > max_len:
        raise RoadmapValidationError(f"{field} is too long")
    return value


def _opt_str(value, field: str, max_len: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RoadmapValidationError(f"{field} must be a string")
    return value.strip()[:max_len]


def sprint_plan(target_duration_days: int) -> list[dict]:
    """Sprint layout for a goal duration: weekly sprints, shorter last one."""
    days = max(1, min(int(target_duration_days), MAX_TARGET_DURATION_DAYS))
    plan = []
    start = 1
    index = 0
    while start <= days:
        end = min(start + DAYS_PER_SPRINT - 1, days)
        plan.append(
            {
                "index": index,
                "start_day": start,
                "end_day": end,
                "days": end - start + 1,
            }
        )
        start = end + 1
        index += 1
    return plan


def _opt_choice(value, allowed: tuple, default: str) -> str:
    """Optional enum field: valid value wins, anything else -> default."""
    return value if value in allowed else default


def _validate_task(raw, *, sprint_index: int, task_index: int,
                   daily_minutes: int, sprint_days: int,
                   target_duration_days: int,
                   default_task_minutes: int = 30,
                   default_task_difficulty: str = "MEDIUM") -> dict:
    if not isinstance(raw, dict):
        raise RoadmapValidationError("task must be an object")
    prefix = f"sprint {sprint_index + 1} task {task_index + 1}"

    title = _req_str(raw.get("title"), f"{prefix} title", 200)
    description = _opt_str(raw.get("description"), f"{prefix} description", 2000)
    acceptance = _opt_str(
        raw.get("acceptance_criteria"), f"{prefix} acceptance_criteria", 2000
    )
    if not acceptance:
        raise RoadmapValidationError(f"{prefix} acceptance_criteria is required")

    day = raw.get("day")
    if not _is_int(day) or not 1 <= day <= target_duration_days:
        raise RoadmapValidationError(
            f"{prefix} day must be an integer 1-{target_duration_days}"
        )
    # Small models often emit a day outside the sprint's window.
    # Normalize into the window instead of rejecting the whole roadmap.
    sprint_start = sprint_index * DAYS_PER_SPRINT + 1
    day = sprint_start + (day - sprint_start) % sprint_days

    minutes = raw.get("estimated_minutes")
    if minutes is None:
        minutes = default_task_minutes
    if not _is_int(minutes) or not MIN_TASK_MINUTES <= minutes <= MAX_TASK_MINUTES:
        raise RoadmapValidationError(
            f"{prefix} estimated_minutes must be an integer "
            f"{MIN_TASK_MINUTES}-{MAX_TASK_MINUTES}"
        )

    depends_on = raw.get("depends_on", [])
    if depends_on is None:
        depends_on = []
    if not isinstance(depends_on, list) or not all(
        _is_int(d) for d in depends_on
    ):
        raise RoadmapValidationError(f"{prefix} depends_on must be a list of integers")
    if any(d < 0 or d >= task_index for d in depends_on):
        raise RoadmapValidationError(
            f"{prefix} depends_on must reference earlier tasks in the same sprint"
        )

    return {
        "title": title,
        "description": description,
        "day": day,
        "order": task_index,
        "estimated_minutes": minutes,
        "importance": _opt_choice(
            raw.get("importance"),
            ("LOW", "NORMAL", "HIGH", "CRITICAL"),
            "NORMAL",
        ),
        "difficulty": _opt_choice(
            raw.get("difficulty"),
            ("EASY", "MEDIUM", "HARD"),
            default_task_difficulty
            if default_task_difficulty in ("EASY", "MEDIUM", "HARD")
            else "MEDIUM",
        ),
        "acceptance_criteria": acceptance,
        "depends_on": sorted(set(depends_on)),
    }


def _scale_minutes(tasks: list[dict], cap: int) -> None:
    """Shrink task estimates so their total fits `cap` minutes.

    Small models routinely over-schedule. Scaling preserves the plan's shape
    while enforcing the user's time budget; rejects only when even the
    minimum-per-task total cannot fit.
    """
    total = sum(t["estimated_minutes"] for t in tasks)
    if total <= cap:
        return
    factor = cap / total
    for t in tasks:
        t["estimated_minutes"] = max(
            MIN_TASK_MINUTES,
            int(round(t["estimated_minutes"] * factor / 5) * 5),
        )
    # Rounding can leave the total slightly over; shave the largest tasks.
    while sum(t["estimated_minutes"] for t in tasks) > cap:
        biggest = max(tasks, key=lambda t: t["estimated_minutes"])
        if biggest["estimated_minutes"] <= MIN_TASK_MINUTES:
            raise RoadmapValidationError(
                "workload cannot fit the user's time budget"
            )
        biggest["estimated_minutes"] -= 5


def _validate_sprint(raw, *, sprint: dict, target_duration_days: int,
                     daily_minutes: int, default_task_minutes: int = 30,
                     default_task_difficulty: str = "MEDIUM") -> dict:
    sprint_index = sprint["index"]
    sprint_days = sprint["days"]
    if not isinstance(raw, dict):
        raise RoadmapValidationError(f"sprint {sprint_index + 1} must be an object")
    prefix = f"sprint {sprint_index + 1}"

    title = _req_str(raw.get("title"), f"{prefix} title", 200)
    description = _opt_str(raw.get("description"), f"{prefix} description", 2000)

    raw_tasks = raw.get("tasks")
    if not isinstance(raw_tasks, list):
        raise RoadmapValidationError(f"{prefix} tasks must be a list")
    # Any number of tasks per sprint is allowed — including zero. The
    # only count rule is roadmap-wide: at least one task overall
    # (enforced in validate_roadmap_payload).

    tasks = [
        _validate_task(
            t,
            sprint_index=sprint_index,
            task_index=i,
            daily_minutes=daily_minutes,
            sprint_days=sprint_days,
            target_duration_days=target_duration_days,
            default_task_minutes=default_task_minutes,
            default_task_difficulty=default_task_difficulty,
        )
        for i, t in enumerate(raw_tasks)
    ]

    # Enforce the user's time budget deterministically: first the sprint
    # cap, then per-day caps (scaling only ever reduces estimates).
    sprint_cap = math.ceil(sprint_days * daily_minutes * SPRINT_CAP_FACTOR)
    _scale_minutes(tasks, sprint_cap)
    day_cap = math.ceil(daily_minutes * DAY_CAP_FACTOR)
    per_day: dict[int, list[dict]] = {}
    for t in tasks:
        per_day.setdefault(t["day"], []).append(t)
    for day_tasks in per_day.values():
        _scale_minutes(day_tasks, day_cap)

    return {
        "title": title,
        "description": description,
        "order": sprint_index + 1,
        "start_day": sprint["start_day"],
        "end_day": sprint["end_day"],
        "tasks": tasks,
    }


def validate_roadmap_payload(
    data, *, daily_availability_minutes: int, target_duration_days: int,
    default_task_minutes: int = 30, default_task_difficulty: str = "MEDIUM",
) -> dict:
    """Validate raw model JSON into a normalized draft payload.

    `target_duration_days` comes from the goal and fixes the expected
    sprint count and day bounds. Raises RoadmapValidationError describing
    the first problem found.
    """
    if not isinstance(data, dict):
        raise RoadmapValidationError("top-level value must be an object")

    duration_days = max(1, min(int(target_duration_days), MAX_TARGET_DURATION_DAYS))
    plan = sprint_plan(duration_days)

    sprints_raw = data.get("sprints")
    if not isinstance(sprints_raw, list) or len(sprints_raw) != len(plan):
        raise RoadmapValidationError(
            f"roadmap must contain exactly {len(plan)} sprints "
            f"for a {duration_days}-day goal"
        )

    sprints = [
        _validate_sprint(
            s,
            sprint=sprint,
            target_duration_days=duration_days,
            daily_minutes=daily_availability_minutes,
            default_task_minutes=default_task_minutes,
            default_task_difficulty=default_task_difficulty,
        )
        for s, sprint in zip(sprints_raw, plan, strict=True)
    ]

    if not any(sprint["tasks"] for sprint in sprints):
        raise RoadmapValidationError(
            "roadmap must contain at least one task"
        )

    return {
        "title": _opt_str(data.get("title"), "title", 200),
        "summary": _opt_str(data.get("summary"), "summary", 2000),
        "sprints": sprints,
    }


def _parse_json(text: str) -> dict:
    try:
        data = json.loads(text)
    except (ValueError, TypeError) as exc:
        raise RoadmapValidationError("response is not valid JSON") from exc
    if not isinstance(data, dict):
        raise RoadmapValidationError("response is not a JSON object")
    return data


def _generate_validated(*, prompt: str, goal) -> dict:
    """One generation+validation pass shared by fresh and revision flows.

    Retries once with a correction hint on recoverable validation
    failures; OllamaUnavailable propagates immediately.
    """
    correction = None
    last_error: Exception | None = None

    for _attempt in range(MAX_ATTEMPTS):
        if correction is None:
            current_prompt = prompt
        else:
            current_prompt = (
                prompt
                + "\n\nYour previous reply was invalid. Problem: "
                + correction
                + "\nReturn the FULL corrected JSON object only."
            )
        try:
            raw = client.ollama_generate(
                current_prompt,
                json_schema=ROADMAP_JSON_SCHEMA,
                num_ctx=ROADMAP_NUM_CTX,
                num_predict=ROADMAP_NUM_PREDICT,
                temperature=ROADMAP_TEMPERATURE,
            )
        except client.OllamaError as exc:
            last_error = exc
            break

        try:
            data = _parse_json(raw)
            return validate_roadmap_payload(
                data,
                daily_availability_minutes=goal.daily_availability_minutes,
                target_duration_days=getattr(
                    goal, "target_duration_days", DEFAULT_TARGET_DURATION_DAYS
                ),
                default_task_minutes=getattr(
                    goal, "default_task_minutes", 30
                ),
                default_task_difficulty=getattr(
                    goal, "default_task_difficulty", "MEDIUM"
                ),
            )
        except RoadmapValidationError as exc:
            last_error = exc
            logger.info("roadmap draft rejected: %s", exc)
            correction = str(exc)

    logger.warning("roadmap generation failed: %s", last_error)
    raise RoadmapGenerationError("Model did not produce a valid roadmap.") from last_error


def generate_roadmap_payload(*, goal) -> dict:
    """Generate and validate a roadmap draft for the given goal.

    Returns the normalized draft dict. Raises client.OllamaUnavailable when
    Ollama cannot be reached and RoadmapGenerationError when the model keeps
    producing unusable output.
    """
    return _generate_validated(
        prompt=build_roadmap_prompt(goal), goal=goal
    )


def generate_roadmap_revision_payload(*, goal, roadmap, feedback: str) -> dict:
    """Generate a revised roadmap draft from learner feedback.

    `roadmap` is the goal's APPROVED roadmap (sprints/tasks prefetched);
    its content and per-task progress go into the prompt. Same output
    contract and validation as fresh generation.
    """
    return _generate_validated(
        prompt=build_roadmap_revision_prompt(
            goal, roadmap=roadmap, feedback=feedback
        ),
        goal=goal,
    )


def ai_model_name() -> str:
    return settings.OLLAMA_MODEL


def prompt_version() -> str:
    return ROADMAP_PROMPT_VERSION


def revision_prompt_version() -> str:
    return ROADMAP_REVISION_PROMPT_VERSION
