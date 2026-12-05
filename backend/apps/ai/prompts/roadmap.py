"""Versioned prompts for AI features (AGENTS.md §9). Bump the version
whenever the prompt text changes; it is stored on generated artifacts."""

ROADMAP_PROMPT_VERSION = "roadmap-v6"
ROADMAP_REVISION_PROMPT_VERSION = "roadmap-revise-v2"

# JSON schema passed to Ollama's `format` option so decoding is constrained
# to this shape — small local models otherwise drop required fields.
ROADMAP_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "summary": {"type": "string"},
        "sprints": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "tasks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "description": {"type": "string"},
                                "day": {"type": "integer"},
                                "order": {"type": "integer"},
                                "estimated_minutes": {"type": "integer"},
                                "importance": {
                                    "type": "string",
                                    "enum": [
                                        "LOW", "NORMAL", "HIGH", "CRITICAL"
                                    ],
                                },
                                "difficulty": {
                                    "type": "string",
                                    "enum": ["EASY", "MEDIUM", "HARD"],
                                },
                                "acceptance_criteria": {"type": "string"},
                                "depends_on": {
                                    "type": "array",
                                    "items": {"type": "integer"},
                                },
                            },
                            "required": [
                                "title",
                                "description",
                                "day",
                                "order",
                                "estimated_minutes",
                                "acceptance_criteria",
                            ],
                        },
                    },
                },
                "required": ["title", "description", "tasks"],
            },
        },
    },
    "required": ["title", "summary", "sprints"],
}

_LANGUAGE_NAMES = {
    "ENGLISH": "English",
    "HINDI": "Hindi (Devanagari script)",
}

_LEVEL_NAMES = {
    "BEGINNER": "beginner (little to no prior experience)",
    "INTERMEDIATE": "intermediate (knows the basics, building fluency)",
    "ADVANCED": "advanced (comfortable, wants depth and polish)",
}

_SLOT_NAMES = {
    "MORNING": "morning",
    "AFTERNOON": "afternoon",
    "EVENING": "evening",
    "FLEXIBLE": "flexible",
}


def build_roadmap_prompt(goal, *, correction: str | None = None) -> str:
    """Prompt for a day-by-day learning roadmap as strict JSON.

    The sprint layout derives from the goal's `target_duration_days`:
    weekly sprints where possible, with a shorter final sprint when the
    duration is not a multiple of 7.
    """
    language = _LANGUAGE_NAMES.get(goal.preferred_language, "English")
    level = _LEVEL_NAMES.get(goal.current_level, goal.current_level)
    slot = _SLOT_NAMES.get(goal.preferred_session_slot, "flexible")
    minutes = goal.daily_availability_minutes
    duration_days = int(getattr(goal, "target_duration_days", 30) or 30)
    default_difficulty = (
        getattr(goal, "default_task_difficulty", None) or "MEDIUM"
    )
    num_sprints = -(-duration_days // 7)
    windows = "; ".join(
        f"sprint {i + 1}: days {i * 7 + 1}-{min(i * 7 + 7, duration_days)}"
        for i in range(num_sprints)
    )
    description = (goal.description or "").strip() or "(none provided)"

    prompt = f"""You are a practical learning coach. Create a personalized learning
roadmap and reply with ONLY a JSON object — no markdown, no commentary.

Learner profile:
- Goal: {goal.title}
- Goal description: {description}
- Current level: {level}
- Daily time available: {minutes} minutes per day (preferred session slot: {slot})
- Target duration: exactly {duration_days} days — do NOT plan beyond this.
- Write all titles and descriptions in: {language}

Requirements:
- Produce exactly {num_sprints} sprints covering {duration_days} days in total.
  Use weekly sprints of 7 days; the final sprint may be shorter.
  Day windows: {windows}.
- Spread tasks across the days; do not put every task on day 1.
- Respect the daily budget: the sum of estimated_minutes for tasks sharing the
  same day must not exceed {minutes} minutes (small rounding tolerance is fine,
  do not exceed it by more than ~25%).
- Each task: a concrete action the learner can finish in the estimated time.
  Prefer building, practicing and demonstrating over passive reading. Avoid
  generic filler ("study chapter 3", "revise notes").
- estimated_minutes must be between 5 and 240.
- For every task also set:
  - "importance": LOW | NORMAL | HIGH | CRITICAL — how much this task
    matters to the goal. Most tasks are NORMAL; reserve HIGH/CRITICAL
    for foundational or capstone work.
  - "difficulty": EASY | MEDIUM | HARD — how demanding the task is.
    The learner's default difficulty preference is {default_difficulty};
    adjust per task when the work genuinely differs.
- acceptance_criteria: the tangible deliverable that proves the task is done
  (e.g. "a working function that...", "a repo commit described in words").
- The last sprint must culminate in a tangible final project or capstone that
  ties the goal together.
- Do not invent certifications, paid courses, or specific external resources.
  Refer to "official docs" or "reputable tutorials" generically if needed.
- Optionally include "depends_on": a list of integer indexes (0-based, within
  the same sprint's tasks array) of earlier tasks that must be done first.
  Every index must be smaller than the task's own position in the array —
  a task can never depend on itself or a later task. When in doubt, use [].

JSON shape (follow exactly):
{{
  "title": "short roadmap title",
  "summary": "2-3 sentence overview of the plan",
  "sprints": [
    {{
      "title": "Sprint 1 title",
      "description": "what this week covers",
      "tasks": [
        {{
          "title": "task title",
          "description": "what to do",
          "day": 1,
          "order": 0,
          "estimated_minutes": 30,
          "importance": "NORMAL",
          "difficulty": "MEDIUM",
          "acceptance_criteria": "what done looks like",
          "depends_on": []
        }}
      ]
    }}
  ]
}}

Produce {num_sprints} sprints. Every sprint must contain at least 3 tasks
and at most 5 (a short final sprint may have fewer, but never fewer than
1). Keep descriptions to one or two sentences and acceptance_criteria
under 20 words."""

    if correction:
        prompt += (
            "\n\nYour previous reply was invalid. Problem: "
            f"{correction}\nReturn the FULL corrected JSON object only."
        )
    return prompt


def _current_plan_lines(roadmap) -> str:
    """Compact text rendering of the approved roadmap for the prompt.

    Task status is included so the model can weigh real progress
    (DONE work is finished — do not re-plan it as if undone).
    """
    lines = []
    for sprint in roadmap.sprints.all():
        lines.append(
            f"- Sprint {sprint.order} \"{sprint.title}\" "
            f"(days {sprint.start_day}-{sprint.end_day})"
        )
        for task in sprint.tasks.all():
            lines.append(
                f"    [{task.status}] day {task.day}: {task.title} "
                f"({task.estimated_minutes} min)"
            )
    return "\n".join(lines)


def build_roadmap_revision_prompt(
    goal, *, roadmap, feedback: str, correction: str | None = None
) -> str:
    """Prompt for revising an EXISTING approved roadmap per learner feedback.

    Returns the same validated JSON shape as build_roadmap_prompt so the
    existing validator applies unchanged.
    """
    language = _LANGUAGE_NAMES.get(goal.preferred_language, "English")
    level = _LEVEL_NAMES.get(goal.current_level, goal.current_level)
    minutes = goal.daily_availability_minutes
    duration_days = int(getattr(goal, "target_duration_days", 30) or 30)
    default_difficulty = (
        getattr(goal, "default_task_difficulty", None) or "MEDIUM"
    )
    num_sprints = -(-duration_days // 7)
    windows = "; ".join(
        f"sprint {i + 1}: days {i * 7 + 1}-{min(i * 7 + 7, duration_days)}"
        for i in range(num_sprints)
    )
    description = (goal.description or "").strip() or "(none provided)"
    plan = _current_plan_lines(roadmap)

    prompt = f"""You are a practical learning coach revising an existing learning
roadmap. Reply with ONLY a JSON object — no markdown, no commentary.

Learner profile:
- Goal: {goal.title}
- Goal description: {description}
- Current level: {level}
- Daily time available: {minutes} minutes per day
- Target duration: exactly {duration_days} days — do NOT plan beyond this.
- Write all titles and descriptions in: {language}

Learner's requested changes:
{feedback}

Current approved roadmap (tasks marked DONE/IN_PROGRESS/TODO are real
progress — DONE tasks are finished work, do not re-plan them as new):
{plan}

Requirements:
- Apply the learner's feedback meaningfully; it is the priority.
- Preserve the original goal and the {duration_days}-day target duration
  unless the feedback explicitly asks to change them.
- Preserve useful existing tasks where appropriate and avoid unnecessary
  changes — this is a revision, not a rewrite from scratch.
- Keep task difficulty and workload realistic for the daily budget.
- Maintain a coherent learning progression across the whole plan.
- Produce exactly {num_sprints} sprints covering {duration_days} days.
  Use weekly sprints of 7 days; the final sprint may be shorter.
  Day windows: {windows}.
- Spread tasks across the days; do not put every task on day 1.
- Respect the daily budget: the sum of estimated_minutes for tasks sharing
  the same day must not exceed {minutes} minutes (small rounding tolerance
  is fine, do not exceed it by more than ~25%).
- Each task: a concrete action the learner can finish in the estimated
  time. Prefer building, practicing and demonstrating over passive
  reading. Avoid generic filler.
- estimated_minutes must be between 5 and 240.
- For every task also set:
  - "importance": LOW | NORMAL | HIGH | CRITICAL — how much this task
    matters to the goal. Most tasks are NORMAL; reserve HIGH/CRITICAL
    for foundational or capstone work.
  - "difficulty": EASY | MEDIUM | HARD — how demanding the task is.
    The learner's default difficulty preference is {default_difficulty};
    adjust per task when the work genuinely differs.
- acceptance_criteria: the tangible deliverable that proves the task is
  done (e.g. "a working function that...", "a repo commit described in
  words").
- The last sprint must culminate in a tangible final project or capstone
  that ties the goal together.
- Do not invent certifications, paid courses, or specific external
  resources. Refer to "official docs" or "reputable tutorials" generically.
- Optionally include "depends_on": a list of integer indexes (0-based,
  within the same sprint's tasks array) of earlier tasks that must be done
  first. Every index must be smaller than the task's own position — a
  task can never depend on itself or a later task. When in doubt, use [].

JSON shape (follow exactly):
{{
  "title": "short roadmap title",
  "summary": "2-3 sentence overview of the plan",
  "sprints": [
    {{
      "title": "Sprint 1 title",
      "description": "what this week covers",
      "tasks": [
        {{
          "title": "task title",
          "description": "what to do",
          "day": 1,
          "order": 0,
          "estimated_minutes": 30,
          "importance": "NORMAL",
          "difficulty": "MEDIUM",
          "acceptance_criteria": "what done looks like",
          "depends_on": []
        }}
      ]
    }}
  ]
}}

Produce {num_sprints} sprints. Every sprint must contain at least 3 tasks
and at most 8 (a short final sprint may have fewer, but never fewer than
1). Keep descriptions to one or two sentences and acceptance_criteria
under 20 words."""

    if correction:
        prompt += (
            "\n\nYour previous reply was invalid. Problem: "
            f"{correction}\nReturn the FULL corrected JSON object only."
        )
    return prompt
