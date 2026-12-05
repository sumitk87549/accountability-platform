import json

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.ai import client as ai_client
from apps.ai import services as ai_services
from apps.goals.models import (
    Goal,
    GoalStatus,
    Roadmap,
    RoadmapStatus,
    RoadmapTask,
    Sprint,
)

User = get_user_model()

pytestmark = pytest.mark.django_db

DAILY_MINUTES = 45


def make_draft_payload(*, days=28, tasks_per_sprint=5, minutes=30):
    """A structurally valid draft for `days` days respecting DAILY_MINUTES.

    Weekly sprints with a shorter final sprint when `days` is not a
    multiple of 7.
    """
    num_sprints = -(-days // 7)
    sprints = []
    for s in range(num_sprints):
        start_day = s * 7 + 1
        end_day = min(start_day + 6, days)
        sprint_days = end_day - start_day + 1
        tasks = []
        for t in range(tasks_per_sprint):
            tasks.append(
                {
                    "title": f"S{s + 1} task {t + 1}",
                    "description": f"Do thing {t + 1} in week {s + 1}",
                    "day": start_day + (t % sprint_days),
                    "order": t,
                    "estimated_minutes": minutes,
                    "acceptance_criteria": f"Deliverable {t + 1} done",
                    "depends_on": [],
                }
            )
        sprints.append(
            {
                "title": f"Sprint {s + 1}",
                "description": f"Week {s + 1} focus",
                "order": s + 1,
                "start_day": start_day,
                "end_day": end_day,
                "tasks": tasks,
            }
        )
    return {
        "title": "Learn Django roadmap",
        "summary": f"{days}-day plan",
        "sprints": sprints,
    }


@pytest.fixture
def user():
    return User.objects.create_user(email="learner@example.com", password="x" * 12)


@pytest.fixture
def other_user():
    return User.objects.create_user(email="other@example.com", password="x" * 12)


@pytest.fixture
def goal(user):
    return Goal.objects.create(
        user=user,
        title="Learn Django",
        description="Build real projects",
        current_level="BEGINNER",
        daily_availability_minutes=DAILY_MINUTES,
        target_duration_days=28,
        preferred_session_slot="EVENING",
        preferred_language="ENGLISH",
        status=GoalStatus.ACTIVE,
    )


@pytest.fixture
def draft_payload():
    return make_draft_payload()


def mock_ollama(monkeypatch, payloads):
    """Patch the Ollama client; `payloads` is a list of raw response strings."""
    calls = []

    def fake_generate(prompt, **kwargs):
        calls.append(prompt)
        item = payloads[min(len(calls) - 1, len(payloads) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    monkeypatch.setattr(ai_client, "ollama_generate", fake_generate)
    return calls


class TestGenerateRoadmap:
    def test_requires_auth(self, api_client):
        assert api_client.post("/api/v1/roadmaps/generate/").status_code == 401

    def test_no_active_goal_returns_404(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 404

    def test_success_creates_draft(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "DRAFT"
        assert body["goal"] == str(goal.id)
        assert len(body["draft"]["sprints"]) == 4
        assert len(body["draft"]["sprints"][0]["tasks"]) == 5
        assert body["sprints"] == []
        assert body["ai_model"]

        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.status == RoadmapStatus.DRAFT
        assert roadmap.goal == goal

    def test_draft_goal_does_not_count_as_active(
        self, api_client, user, monkeypatch
    ):
        Goal.objects.create(
            user=user,
            title="Idea",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.DRAFT,
        )
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 404

    def test_regeneration_replaces_draft(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        first = Roadmap.objects.get(user=user)

        updated = draft_payload
        updated["title"] = "Regenerated title"
        mock_ollama(monkeypatch, [json.dumps(updated)])
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        assert resp.json()["draft"]["title"] == "Regenerated title"
        assert Roadmap.objects.filter(user=user, status=RoadmapStatus.DRAFT).count() == 1
        assert not Roadmap.objects.filter(pk=first.pk).exists()

    def test_malformed_json_retries_once_then_fails(
        self, api_client, user, goal, monkeypatch
    ):
        calls = mock_ollama(monkeypatch, ["not json at all", "still not json"])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 502
        assert resp.json()["code"] == "roadmap_generation_failed"
        assert len(calls) == 2  # one retry with correction
        assert not Roadmap.objects.filter(user=user).exists()

    def test_malformed_then_valid_succeeds(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(
            monkeypatch, ["garbage{", json.dumps(draft_payload)]
        )
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "DRAFT"

    def test_invalid_structure_rejected(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        bad = draft_payload
        bad["sprints"] = bad["sprints"][:3]  # only 3 sprints
        mock_ollama(monkeypatch, [json.dumps(bad), json.dumps(bad)])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 502
        assert not Roadmap.objects.filter(user=user).exists()

    def test_extreme_workload_is_scaled_to_budget(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        bad = draft_payload
        for sprint in bad["sprints"]:
            for task in sprint["tasks"]:
                task["estimated_minutes"] = 240  # way over daily budget
        mock_ollama(monkeypatch, [json.dumps(bad)])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        # Every day's total must fit the scaled daily cap.
        day_cap = -(-DAILY_MINUTES * 3 // 2)  # ceil(45 * 1.5)
        for sprint in resp.json()["draft"]["sprints"]:
            per_day: dict[int, int] = {}
            for task in sprint["tasks"]:
                per_day[task["day"]] = (
                    per_day.get(task["day"], 0) + task["estimated_minutes"]
                )
            assert all(total <= day_cap for total in per_day.values())

    def test_ollama_unavailable_returns_503(
        self, api_client, user, goal, monkeypatch
    ):
        mock_ollama(
            monkeypatch, [ai_client.OllamaUnavailable("down")]
        )
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 503
        assert resp.json()["code"] == "ollama_unavailable"
        assert "localhost" not in resp.json()["message"]


class TestMyRoadmap:
    def test_get_requires_auth(self, api_client):
        assert api_client.get("/api/v1/roadmaps/me/").status_code == 401

    def test_get_404_when_none(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/roadmaps/me/")
        assert resp.status_code == 404

    def test_get_returns_draft(self, api_client, user, goal, draft_payload, monkeypatch):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        resp = api_client.get("/api/v1/roadmaps/me/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "DRAFT"

    def test_get_prefers_draft_over_approved(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        draft = Roadmap.objects.get(user=user)
        _approve(draft)

        # A newer draft awaiting review takes precedence so the user can
        # preview and approve the replacement.
        Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=make_draft_payload(),
        )
        resp = api_client.get("/api/v1/roadmaps/me/")
        assert resp.json()["status"] == "DRAFT"

    def test_status_approved_returns_approved_despite_draft(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        approved = Roadmap.objects.get(user=user)
        _approve(approved)

        Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=make_draft_payload(),
        )
        resp = api_client.get("/api/v1/roadmaps/me/?status=approved")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "APPROVED"
        assert body["id"] == str(approved.id)
        assert len(body["sprints"]) > 0

    def test_status_approved_404_when_only_draft(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        resp = api_client.get("/api/v1/roadmaps/me/?status=approved")
        assert resp.status_code == 404

    def test_status_filter_rejects_unknown_value(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        resp = api_client.get("/api/v1/roadmaps/me/?status=bogus")
        assert resp.status_code == 400

    def test_other_users_roadmap_not_visible(
        self, api_client, user, other_user, draft_payload
    ):
        other_goal = Goal.objects.create(
            user=other_user,
            title="Other goal",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        Roadmap.objects.create(
            user=other_user,
            goal=other_goal,
            status=RoadmapStatus.DRAFT,
            draft=draft_payload,
        )
        api_client.force_authenticate(user)
        assert api_client.get("/api/v1/roadmaps/me/").status_code == 404


class TestPatchDraft:
    def _make_draft(self, user, goal, payload):
        return Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.DRAFT, draft=payload
        )

    def test_patch_updates_draft(self, api_client, user, goal, draft_payload):
        roadmap = self._make_draft(user, goal, draft_payload)
        api_client.force_authenticate(user)
        edited = draft_payload
        edited["sprints"][0]["title"] = "Edited sprint title"
        edited["sprints"][0]["tasks"][0]["title"] = "Edited task"
        resp = api_client.patch(
            "/api/v1/roadmaps/me/", {"draft": edited}, format="json"
        )
        assert resp.status_code == 200
        roadmap.refresh_from_db()
        assert roadmap.draft["sprints"][0]["title"] == "Edited sprint title"
        assert (
            roadmap.draft["sprints"][0]["tasks"][0]["title"] == "Edited task"
        )

    def test_patch_rejects_day_outside_sprint(
        self, api_client, user, goal, draft_payload
    ):
        self._make_draft(user, goal, draft_payload)
        bad = draft_payload
        bad["sprints"][1]["tasks"][0]["day"] = 2  # sprint 2 must use days 8-14
        api_client.force_authenticate(user)
        resp = api_client.patch("/api/v1/roadmaps/me/", {"draft": bad}, format="json")
        assert resp.status_code == 400

    def test_patch_rejects_wrong_sprint_count(
        self, api_client, user, goal, draft_payload
    ):
        self._make_draft(user, goal, draft_payload)
        bad = draft_payload
        bad["sprints"] = bad["sprints"][:2]
        api_client.force_authenticate(user)
        resp = api_client.patch("/api/v1/roadmaps/me/", {"draft": bad}, format="json")
        assert resp.status_code == 400

    def test_patch_404_without_draft(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/roadmaps/me/", {"draft": {}}, format="json"
        )
        assert resp.status_code == 404

    def test_patch_cannot_touch_other_users_draft(
        self, api_client, user, other_user, draft_payload
    ):
        other_goal = Goal.objects.create(
            user=other_user,
            title="Other",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        Roadmap.objects.create(
            user=other_user,
            goal=other_goal,
            status=RoadmapStatus.DRAFT,
            draft=draft_payload,
        )
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/roadmaps/me/", {"draft": draft_payload}, format="json"
        )
        assert resp.status_code == 404

    def test_patch_requires_auth(self, api_client):
        resp = api_client.patch(
            "/api/v1/roadmaps/me/", {"draft": {}}, format="json"
        )
        assert resp.status_code == 401


class TestApproveRoadmap:
    def _make_draft(self, user, goal, payload=None):
        return Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=payload if payload is not None else make_draft_payload(),
        )

    def test_approve_requires_auth(self, api_client, user, goal):
        roadmap = self._make_draft(user, goal)
        assert (
            api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/").status_code
            == 401
        )

    def test_approve_materializes_sprints_and_tasks(
        self, api_client, user, goal, draft_payload
    ):
        roadmap = self._make_draft(user, goal, draft_payload)
        api_client.force_authenticate(user)
        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "APPROVED"
        assert len(body["sprints"]) == 4
        assert sum(len(s["tasks"]) for s in body["sprints"]) == 20

        assert Sprint.objects.filter(roadmap=roadmap).count() == 4
        assert RoadmapTask.objects.filter(sprint__roadmap=roadmap).count() == 20
        sprint1 = Sprint.objects.get(roadmap=roadmap, order=1)
        assert (sprint1.start_day, sprint1.end_day) == (1, 7)
        task = RoadmapTask.objects.get(sprint=sprint1, order=0)
        assert task.status == "TODO"
        assert task.estimated_minutes == 30

    def test_approve_is_idempotent(self, api_client, user, goal):
        roadmap = self._make_draft(user, goal)
        api_client.force_authenticate(user)
        url = f"/api/v1/roadmaps/{roadmap.id}/approve/"
        assert api_client.post(url).status_code == 200
        resp = api_client.post(url)
        assert resp.status_code == 200
        assert RoadmapTask.objects.filter(sprint__roadmap=roadmap).count() == 20

    def test_approve_other_users_roadmap_returns_404(
        self, api_client, user, other_user
    ):
        other_goal = Goal.objects.create(
            user=other_user,
            title="Other",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        roadmap = self._make_draft(other_user, other_goal)
        api_client.force_authenticate(user)
        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 404
        roadmap.refresh_from_db()
        assert roadmap.status == RoadmapStatus.DRAFT

    def test_second_draft_supersedes_approved_roadmap(
        self, api_client, user, goal
    ):
        first = self._make_draft(user, goal)
        api_client.force_authenticate(user)
        assert (
            api_client.post(f"/api/v1/roadmaps/{first.id}/approve/").status_code == 200
        )

        # Regenerate -> new draft for the same goal; approving it replaces
        # the old approved roadmap but keeps it as SUPERSEDED history.
        second_payload = make_draft_payload()
        second = Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=second_payload,
        )
        resp = api_client.post(f"/api/v1/roadmaps/{second.id}/approve/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "APPROVED"

        first.refresh_from_db()
        second.refresh_from_db()
        assert first.status == RoadmapStatus.SUPERSEDED
        assert second.status == RoadmapStatus.APPROVED
        # History preserved: old sprints/tasks still exist on the old row.
        assert Sprint.objects.filter(roadmap=first).count() == 4
        assert RoadmapTask.objects.filter(sprint__roadmap=first).count() == 20
        # Exactly one approved roadmap per goal.
        assert (
            Roadmap.objects.filter(
                goal=goal, status=RoadmapStatus.APPROVED
            ).count()
            == 1
        )

    def test_cannot_approve_approved_roadmap_twice_creates_no_dupes(
        self, api_client, user, goal
    ):
        roadmap = self._make_draft(user, goal)
        api_client.force_authenticate(user)
        url = f"/api/v1/roadmaps/{roadmap.id}/approve/"
        api_client.post(url)
        api_client.post(url)
        assert Sprint.objects.filter(roadmap=roadmap).count() == 4


def _approve(roadmap):
    from apps.goals.services import approve_roadmap

    return approve_roadmap(roadmap=roadmap)


class TestDraftValidationUnit:
    """Direct tests for the AI-output validator (no HTTP)."""

    def test_valid_payload_normalizes(self, draft_payload):
        result = ai_services.validate_roadmap_payload(
            draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
        )
        assert len(result["sprints"]) == 4
        assert result["sprints"][0]["order"] == 1
        assert result["sprints"][0]["start_day"] == 1
        assert result["sprints"][0]["end_day"] == 7
        assert result["sprints"][0]["tasks"][0]["order"] == 0

    def test_rejects_non_dict(self):
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                ["nope"], daily_availability_minutes=30,
                target_duration_days=28
            )

    def test_rejects_wrong_sprint_count(self, draft_payload):
        draft_payload["sprints"] = draft_payload["sprints"][:2]
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
            )

    def test_day_outside_sprint_window_is_normalized(self, draft_payload):
        draft_payload["sprints"][0]["tasks"][0]["day"] = 9  # wraps to day 2
        result = ai_services.validate_roadmap_payload(
            draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
        )
        assert result["sprints"][0]["tasks"][0]["day"] == 2

    def test_rejects_day_out_of_range(self, draft_payload):
        draft_payload["sprints"][0]["tasks"][0]["day"] = 99
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
            )

    def test_rejects_minutes_out_of_range(self, draft_payload):
        draft_payload["sprints"][0]["tasks"][0]["estimated_minutes"] = 500
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
            )

    def test_rejects_forward_dependency(self, draft_payload):
        draft_payload["sprints"][0]["tasks"][0]["depends_on"] = [1]
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
            )

    def test_single_task_week_and_empty_weeks_allowed(self, draft_payload):
        # Only one task in sprint 1; sprints 2-4 empty — still valid
        # as long as the roadmap has at least one task overall.
        draft_payload["sprints"][0]["tasks"] = draft_payload["sprints"][0][
            "tasks"
        ][:1]
        for sprint in draft_payload["sprints"][1:]:
            sprint["tasks"] = []
        result = ai_services.validate_roadmap_payload(
            draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
        )
        assert len(result["sprints"][0]["tasks"]) == 1
        assert all(s["tasks"] == [] for s in result["sprints"][1:])

    def test_many_tasks_per_week_allowed(self, draft_payload):
        # No arbitrary per-week maximum: 12 tasks in one sprint is fine.
        sprint = draft_payload["sprints"][0]
        base = sprint["tasks"][0]
        sprint["tasks"] = [
            {**base, "title": f"Task {i}", "day": 1 + (i % 7)}
            for i in range(12)
        ]
        result = ai_services.validate_roadmap_payload(
            draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
        )
        assert len(result["sprints"][0]["tasks"]) == 12

    def test_rejects_roadmap_with_zero_tasks(self, draft_payload):
        for sprint in draft_payload["sprints"]:
            sprint["tasks"] = []
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                draft_payload, daily_availability_minutes=DAILY_MINUTES,
                target_duration_days=28
            )

    def test_daily_overload_is_scaled_down(self, draft_payload):
        # 45 min/day budget (cap = ceil(45*1.5) = 68); two 40-min tasks on
        # day 1 would total 80 — the validator scales them to fit.
        s = draft_payload["sprints"][0]
        s["tasks"][0]["estimated_minutes"] = 40
        s["tasks"][0]["day"] = 1
        s["tasks"][1]["estimated_minutes"] = 40
        s["tasks"][1]["day"] = 1
        for t in s["tasks"][2:]:
            t["estimated_minutes"] = 5
        result = ai_services.validate_roadmap_payload(
            draft_payload, daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=28
        )
        day1 = [
            t for t in result["sprints"][0]["tasks"] if t["day"] == 1
        ]
        assert sum(t["estimated_minutes"] for t in day1) <= 68


class TestDurationAwareRoadmaps:
    """Sprint layout follows the goal's target_duration_days."""

    def _goal_with_days(self, user, days):
        return Goal.objects.create(
            user=user,
            title="Learn Django",
            current_level="BEGINNER",
            daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=days,
            preferred_session_slot="EVENING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )

    def test_seven_day_goal_produces_seven_day_roadmap(
        self, api_client, user, monkeypatch
    ):
        self._goal_with_days(user, 7)
        payload = make_draft_payload(days=7, tasks_per_sprint=3)
        mock_ollama(monkeypatch, [json.dumps(payload)])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["draft"]["sprints"]) == 1
        assert all(
            t["day"] <= 7 for t in body["draft"]["sprints"][0]["tasks"]
        )

        # Approving materializes exactly the 7-day plan.
        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.draft["sprints"][0]["end_day"] == 7
        from apps.goals.services import approve_roadmap

        approve_roadmap(roadmap=roadmap)
        materialized = Sprint.objects.get(roadmap=roadmap)
        assert (materialized.start_day, materialized.end_day) == (1, 7)
        assert RoadmapTask.objects.filter(
            sprint=materialized, day__gt=7
        ).count() == 0

    def test_thirty_day_goal_covers_exactly_30_days(
        self, api_client, user, monkeypatch
    ):
        self._goal_with_days(user, 30)
        payload = make_draft_payload(days=30, tasks_per_sprint=4)
        mock_ollama(monkeypatch, [json.dumps(payload)])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        assert len(resp.json()["draft"]["sprints"]) == 5
        roadmap = Roadmap.objects.get(user=user)
        sprints = roadmap.draft["sprints"]
        assert sprints[-1]["end_day"] == 30
        assert sprints[-1]["start_day"] == 29
        for sprint in sprints:
            assert all(t["day"] <= 30 for t in sprint["tasks"])

    def test_validator_rejects_wrong_sprint_count_for_duration(self):
        # A 4-sprint payload is invalid for a 30-day goal (needs 5).
        payload = make_draft_payload(days=28)
        with pytest.raises(ai_services.RoadmapValidationError):
            ai_services.validate_roadmap_payload(
                payload,
                daily_availability_minutes=DAILY_MINUTES,
                target_duration_days=30,
            )

    def test_validator_accepts_dynamic_layout(self):
        payload = make_draft_payload(days=10, tasks_per_sprint=3)
        result = ai_services.validate_roadmap_payload(
            payload,
            daily_availability_minutes=DAILY_MINUTES,
            target_duration_days=10,
        )
        assert len(result["sprints"]) == 2
        assert (result["sprints"][0]["start_day"], result["sprints"][0]["end_day"]) == (1, 7)
        assert (result["sprints"][1]["start_day"], result["sprints"][1]["end_day"]) == (8, 10)

    def test_prompt_contains_target_duration(
        self, api_client, user, monkeypatch
    ):
        self._goal_with_days(user, 45)
        calls = mock_ollama(monkeypatch, ["not json"])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        prompt = calls[0]
        assert "45 days" in prompt
        assert "exactly 7 sprints" in prompt


class TestRoadmapConstraints:
    def test_db_enforces_one_approved_per_goal(self, user, goal):
        Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.APPROVED, draft={}
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            Roadmap.objects.create(
                user=user, goal=goal, status=RoadmapStatus.APPROVED, draft={}
            )

    def test_db_enforces_one_draft_per_user(self, user, goal):
        Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.DRAFT, draft={}
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            Roadmap.objects.create(
                user=user, goal=goal, status=RoadmapStatus.DRAFT, draft={}
            )


class TestOutdatedRoadmap:
    """Goal config snapshot vs current goal -> is_outdated flag."""

    def _approved_roadmap(self, user, goal, payload=None):
        roadmap = Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=payload if payload is not None else make_draft_payload(),
        )
        from apps.goals.services import approve_roadmap

        return approve_roadmap(roadmap=roadmap)

    def test_snapshot_stored_on_generate(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.goal_snapshot["title"] == "Learn Django"
        assert roadmap.goal_snapshot["target_duration_days"] == 28
        assert roadmap.goal_snapshot["daily_availability_minutes"] == DAILY_MINUTES

    def test_unchanged_goal_is_not_outdated(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        roadmap = Roadmap.objects.get(user=user)
        roadmap = _approve(roadmap)
        resp = api_client.get("/api/v1/roadmaps/me/")
        assert resp.status_code == 200
        assert resp.json()["is_outdated"] is False

    @pytest.mark.parametrize(
        "field,value",
        [
            ("target_duration_days", 60),
            ("title", "Learn Django REST"),
            ("description", "New description"),
            ("current_level", "ADVANCED"),
            ("daily_availability_minutes", 90),
            ("preferred_language", "HINDI"),
            ("preferred_session_slot", "MORNING"),
        ],
    )
    def test_goal_change_marks_roadmap_outdated(
        self, api_client, user, goal, draft_payload, monkeypatch, field, value
    ):
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        _approve(Roadmap.objects.get(user=user))

        setattr(goal, field, value)
        goal.save()
        resp = api_client.get("/api/v1/roadmaps/me/")
        assert resp.json()["is_outdated"] is True

    def test_roadmap_without_snapshot_not_flagged(self, user, goal):
        # Legacy rows approved before snapshots existed.
        roadmap = Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.APPROVED, draft={}
        )
        assert roadmap.is_outdated is False

    def test_abandoned_draft_leaves_approved_untouched(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        approved = self._approved_roadmap(user, goal, draft_payload)
        # User regenerates -> new draft; never approves it.
        mock_ollama(monkeypatch, [json.dumps(draft_payload)])
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/roadmaps/generate/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "DRAFT"
        approved.refresh_from_db()
        assert approved.status == RoadmapStatus.APPROVED

    def test_replacement_uses_latest_goal_settings(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        approved = self._approved_roadmap(user, goal, draft_payload)
        goal.target_duration_days = 7
        goal.save()

        mock_ollama(monkeypatch, [json.dumps(make_draft_payload(days=7, tasks_per_sprint=3))])
        api_client.force_authenticate(user)
        api_client.post("/api/v1/roadmaps/generate/")
        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/approve/")
        assert resp.status_code == 200

        approved.refresh_from_db()
        draft.refresh_from_db()
        assert approved.status == RoadmapStatus.SUPERSEDED
        assert draft.status == RoadmapStatus.APPROVED
        assert draft.goal_snapshot["target_duration_days"] == 7
        new_sprint = Sprint.objects.get(roadmap=draft, order=1)
        assert new_sprint.end_day == 7

    def test_old_tasks_not_mixed_into_new_roadmap(
        self, api_client, user, goal, draft_payload, monkeypatch
    ):
        from apps.board.selectors import tasks_for_user

        self._approved_roadmap(user, goal, draft_payload)
        assert tasks_for_user(user).count() == 20

        goal.title = "Updated goal"
        goal.save()
        new_payload = make_draft_payload(tasks_per_sprint=3)
        draft = Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=new_payload,
        )
        api_client.force_authenticate(user)
        api_client.post(f"/api/v1/roadmaps/{draft.id}/approve/")

        # Board shows only the new roadmap's 12 tasks; old 20 remain on
        # the superseded roadmap untouched.
        assert tasks_for_user(user).count() == 12
        old = Roadmap.objects.get(goal=goal, status=RoadmapStatus.SUPERSEDED)
        assert RoadmapTask.objects.filter(sprint__roadmap=old).count() == 20


class TestDiscardDraft:
    def _make_draft(self, user, goal, payload=None):
        return Roadmap.objects.create(
            user=user,
            goal=goal,
            status=RoadmapStatus.DRAFT,
            draft=payload if payload is not None else make_draft_payload(),
        )

    def test_discard_deletes_draft(
        self, api_client, user, goal, draft_payload
    ):
        draft = self._make_draft(user, goal, draft_payload)
        api_client.force_authenticate(user)
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/")
        assert resp.status_code == 204
        assert not Roadmap.objects.filter(pk=draft.pk).exists()
        assert api_client.get("/api/v1/roadmaps/me/").status_code == 404

    def test_discard_restores_approved_view(
        self, api_client, user, goal, draft_payload
    ):
        approved = self._make_draft(user, goal, draft_payload)
        _approve(approved)
        draft = self._make_draft(user, goal, draft_payload)

        api_client.force_authenticate(user)
        # Draft takes precedence while pending.
        assert api_client.get("/api/v1/roadmaps/me/").json()["status"] == "DRAFT"
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/")
        assert resp.status_code == 204
        body = api_client.get("/api/v1/roadmaps/me/").json()
        assert body["status"] == "APPROVED"
        assert body["id"] == str(approved.id)

    def test_cannot_discard_approved(
        self, api_client, user, goal, draft_payload
    ):
        approved = self._make_draft(user, goal, draft_payload)
        _approve(approved)
        api_client.force_authenticate(user)
        resp = api_client.post(f"/api/v1/roadmaps/{approved.id}/discard/")
        assert resp.status_code == 409
        assert Roadmap.objects.filter(pk=approved.pk).exists()

    def test_discard_other_users_draft_404(
        self, api_client, user, other_user, draft_payload
    ):
        other_goal = Goal.objects.create(
            user=other_user,
            title="Other",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        draft = self._make_draft(other_user, other_goal, draft_payload)
        api_client.force_authenticate(user)
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/")
        assert resp.status_code == 404
        assert Roadmap.objects.filter(pk=draft.pk).exists()

    def test_discard_requires_auth(self, api_client, user, goal):
        draft = self._make_draft(user, goal)
        assert (
            api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/").status_code
            == 401
        )


REVISE_URL = "/api/v1/roadmaps/revise/"


def _approved_roadmap(user, goal, payload=None):
    roadmap = Roadmap.objects.create(
        user=user,
        goal=goal,
        status=RoadmapStatus.DRAFT,
        draft=payload if payload is not None else make_draft_payload(),
    )
    return _approve(roadmap)


class TestReviseRoadmap:
    """AI-assisted revision of an approved roadmap via learner feedback."""

    def test_requires_auth(self, api_client):
        assert (
            api_client.post(REVISE_URL, {"feedback": "make it easier"}).status_code
            == 401
        )

    def test_no_active_goal_404(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "make it easier"})
        assert resp.status_code == 404

    def test_no_approved_roadmap_404(self, api_client, user, goal):
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "make it easier"})
        assert resp.status_code == 404

    def test_feedback_too_short_rejected(self, api_client, user, goal):
        _approved_roadmap(user, goal)
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "hi"})
        assert resp.status_code == 400

    def test_generates_separate_draft_from_feedback(
        self, api_client, user, goal, monkeypatch
    ):
        approved = _approved_roadmap(user, goal)
        revised = make_draft_payload()
        revised["title"] = "Revised: more practice"
        calls = mock_ollama(monkeypatch, [json.dumps(revised)])

        api_client.force_authenticate(user)
        resp = api_client.post(
            REVISE_URL,
            {"feedback": "add more hands-on practice exercises"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "DRAFT"
        assert body["draft"]["title"] == "Revised: more practice"
        assert body["prompt_version"] == "roadmap-revise-v2"

        # The prompt carried the feedback and the current plan.
        prompt = calls[0]
        assert "add more hands-on practice exercises" in prompt
        assert "S1 task 1" in prompt  # current approved tasks included
        assert "DONE" in prompt or "TODO" in prompt  # progress statuses

        # Approved roadmap untouched during generation.
        approved.refresh_from_db()
        assert approved.status == RoadmapStatus.APPROVED
        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)
        assert draft.pk != approved.pk

    def test_draft_uses_latest_goal_config(
        self, api_client, user, goal, monkeypatch
    ):
        _approved_roadmap(user, goal)
        goal.daily_availability_minutes = 90
        goal.target_duration_days = 14
        goal.save()

        payload = make_draft_payload(days=14, tasks_per_sprint=3)
        mock_ollama(monkeypatch, [json.dumps(payload)])
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "more practice"})
        assert resp.status_code == 200

        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)
        # Snapshot + validation both follow the CURRENT goal, not the
        # snapshot the approved roadmap was built from.
        assert draft.goal_snapshot["daily_availability_minutes"] == 90
        assert draft.goal_snapshot["target_duration_days"] == 14
        assert len(draft.draft["sprints"]) == 2

    def test_revision_replaces_pending_draft(
        self, api_client, user, goal, monkeypatch
    ):
        _approved_roadmap(user, goal)
        old_draft = Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.DRAFT,
            draft=make_draft_payload(),
        )
        mock_ollama(
            monkeypatch,
            [json.dumps(make_draft_payload())],
        )
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "easier start"})
        assert resp.status_code == 200
        assert not Roadmap.objects.filter(pk=old_draft.pk).exists()
        assert (
            Roadmap.objects.filter(user=user, status=RoadmapStatus.DRAFT).count()
            == 1
        )

    def test_discard_preserves_approved_and_tasks(
        self, api_client, user, goal, monkeypatch
    ):
        approved = _approved_roadmap(user, goal)
        task_count = RoadmapTask.objects.filter(
            sprint__roadmap=approved
        ).count()
        mock_ollama(monkeypatch, [json.dumps(make_draft_payload())])
        api_client.force_authenticate(user)
        api_client.post(REVISE_URL, {"feedback": "easier start"})
        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)

        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/")
        assert resp.status_code == 204
        approved.refresh_from_db()
        assert approved.status == RoadmapStatus.APPROVED
        assert (
            RoadmapTask.objects.filter(sprint__roadmap=approved).count()
            == task_count
        )

    def test_approve_activates_revision_and_preserves_history(
        self, api_client, user, goal, monkeypatch
    ):
        from apps.board.selectors import tasks_for_user

        approved = _approved_roadmap(user, goal)
        # Mark one task DONE — progress must survive the replacement.
        done_task = RoadmapTask.objects.filter(
            sprint__roadmap=approved
        ).first()
        done_task.status = "DONE"
        done_task.save()

        revised = make_draft_payload(tasks_per_sprint=3)
        revised["title"] = "Revised plan"
        mock_ollama(monkeypatch, [json.dumps(revised)])
        api_client.force_authenticate(user)
        api_client.post(REVISE_URL, {"feedback": "less theory, more practice"})
        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)

        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/approve/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "APPROVED"

        approved.refresh_from_db()
        draft.refresh_from_db()
        assert approved.status == RoadmapStatus.SUPERSEDED
        assert draft.status == RoadmapStatus.APPROVED

        # History preserved: superseded roadmap keeps its tasks incl. DONE.
        done_task.refresh_from_db()
        assert done_task.status == "DONE"
        assert (
            RoadmapTask.objects.filter(sprint__roadmap=approved).count() == 20
        )
        # New board shows only the revised roadmap's fresh TODO tasks —
        # no old progress leaks into the new plan.
        board_tasks = tasks_for_user(user)
        assert board_tasks.count() == 12
        assert set(t.status for t in board_tasks) == {"TODO"}
        # Exactly one approved roadmap per goal.
        assert (
            Roadmap.objects.filter(
                goal=goal, status=RoadmapStatus.APPROVED
            ).count()
            == 1
        )

    def test_mentor_cannot_revise_approve_or_discard(
        self, api_client, user, goal, other_user, monkeypatch
    ):
        from apps.mentoring.models import MentorProfile
        from apps.mentoring.services import assign_mentor

        approved = _approved_roadmap(user, goal)
        mentor = User.objects.create_user(
            email="sm@example.com", password="x" * 12, role="SCRUM_MASTER"
        )
        MentorProfile.objects.create(user=mentor)
        assign_mentor(user=user, mentor=mentor)
        mock_ollama(monkeypatch, [json.dumps(make_draft_payload())])

        api_client.force_authenticate(mentor)
        # Mentor has no learner goal of their own -> revise is a no-op 404.
        assert (
            api_client.post(REVISE_URL, {"feedback": "change my plan"}).status_code
            == 404
        )
        # Mentor cannot approve or discard the learner's roadmap ids.
        assert (
            api_client.post(
                f"/api/v1/roadmaps/{approved.id}/approve/"
            ).status_code
            == 404
        )
        assert (
            api_client.post(
                f"/api/v1/roadmaps/{approved.id}/discard/"
            ).status_code
            == 404
        )

    def test_other_learner_cannot_revise_someone_elses_roadmap(
        self, api_client, user, other_user, goal, monkeypatch
    ):
        _approved_roadmap(user, goal)
        other_goal = Goal.objects.create(
            user=other_user,
            title="Other",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            target_duration_days=28,
            status=GoalStatus.ACTIVE,
        )
        other_approved = _approved_roadmap(other_user, other_goal)
        mock_ollama(monkeypatch, [json.dumps(make_draft_payload())])

        api_client.force_authenticate(other_user)
        resp = api_client.post(REVISE_URL, {"feedback": "make it easier"})
        assert resp.status_code == 200
        # Only the caller's own roadmap was revised.
        assert (
            Roadmap.objects.filter(user=user, status=RoadmapStatus.DRAFT).count()
            == 0
        )
        other_approved.refresh_from_db()
        assert other_approved.status == RoadmapStatus.APPROVED

    def test_ollama_unavailable_returns_503(
        self, api_client, user, goal, monkeypatch
    ):
        _approved_roadmap(user, goal)
        mock_ollama(monkeypatch, [ai_client.OllamaUnavailable("down")])
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "make it easier"})
        assert resp.status_code == 503
        assert resp.json()["code"] == "ollama_unavailable"

    def test_invalid_output_retries_then_502(
        self, api_client, user, goal, monkeypatch
    ):
        _approved_roadmap(user, goal)
        calls = mock_ollama(monkeypatch, ["garbage{", "still garbage"])
        api_client.force_authenticate(user)
        resp = api_client.post(REVISE_URL, {"feedback": "make it easier"})
        assert resp.status_code == 502
        assert len(calls) == 2
        assert not Roadmap.objects.filter(
            user=user, status=RoadmapStatus.DRAFT
        ).exists()


MANUAL_URL = "/api/v1/roadmaps/manual/"


def _manual_task(title="Task", day=1, minutes=30, acceptance="Done when finished"):
    return {
        "title": title,
        "description": "",
        "day": day,
        "estimated_minutes": minutes,
        "acceptance_criteria": acceptance,
        "depends_on": [],
    }


def _fill_sprints(draft, tasks_per_sprint=3):
    """Give every sprint `tasks_per_sprint` valid tasks for approval."""
    for i, sprint in enumerate(draft["sprints"]):
        sprint["title"] = f"Week {i + 1}"
        start = i * 7 + 1
        sprint["tasks"] = [
            _manual_task(title=f"W{i + 1} task {j + 1}", day=start + (j % 7))
            for j in range(tasks_per_sprint)
        ]
    return draft


class TestManualRoadmap:
    """From-scratch manual draft: POST creates, PUT edits, approve gates."""

    def test_create_requires_auth(self, api_client):
        assert api_client.post(MANUAL_URL).status_code == 401
        assert api_client.put(MANUAL_URL, {}, format="json").status_code == 401

    def test_create_requires_active_goal(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post(MANUAL_URL)
        assert resp.status_code == 404

    def test_create_seeds_weekly_sprints(
        self, api_client, user, goal
    ):
        api_client.force_authenticate(user)
        resp = api_client.post(MANUAL_URL)
        assert resp.status_code == 201
        body = resp.json()
        assert body["status"] == "DRAFT"
        # 28-day goal -> 4 weekly sprints, all empty.
        assert len(body["draft"]["sprints"]) == 4
        assert all(s["tasks"] == [] for s in body["draft"]["sprints"])
        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.ai_model == ""
        assert roadmap.prompt_version == ""
        assert roadmap.goal_snapshot["target_duration_days"] == 28

    def test_create_rejects_second_draft(
        self, api_client, user, goal, draft_payload
    ):
        Roadmap.objects.create(
            user=user, goal=goal, status=RoadmapStatus.DRAFT, draft=draft_payload
        )
        api_client.force_authenticate(user)
        resp = api_client.post(MANUAL_URL)
        assert resp.status_code == 409
        assert resp.json()["code"] == "roadmap_draft_exists"

    def test_put_replaces_draft_content(self, api_client, user, goal):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        draft = {
            "title": "My plan",
            "summary": "Built by hand",
            "sprints": [
                {
                    "title": "",
                    "description": "",
                    "tasks": [_manual_task(title="Learn setup", day=1)],
                }
                for _ in range(4)
            ],
        }
        resp = api_client.put(MANUAL_URL, draft, format="json")
        assert resp.status_code == 200
        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.draft["title"] == "My plan"
        assert roadmap.draft["sprints"][0]["tasks"][0]["title"] == "Learn setup"

    def test_task_attributes_round_trip_and_materialize(
        self, api_client, user, goal
    ):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        draft = _fill_sprints(
            {
                "title": "",
                "summary": "",
                "sprints": [
                    {"title": "", "description": "", "tasks": []}
                    for _ in range(4)
                ],
            }
        )
        for sprint in draft["sprints"]:
            sprint["tasks"] = [
                {**t, "importance": "CRITICAL" if j == 0 else "NORMAL",
                 "difficulty": "HARD" if j == 0 else "EASY"}
                for j, t in enumerate(sprint["tasks"])
            ]
        resp = api_client.put(MANUAL_URL, draft, format="json")
        assert resp.status_code == 200
        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.draft["sprints"][0]["tasks"][0]["importance"] == "CRITICAL"
        assert roadmap.draft["sprints"][0]["tasks"][0]["difficulty"] == "HARD"

        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 200
        materialized = RoadmapTask.objects.get(
            sprint__roadmap=roadmap, title="W1 task 1"
        )
        assert materialized.importance == "CRITICAL"
        assert materialized.difficulty == "HARD"
        other = RoadmapTask.objects.get(
            sprint__roadmap=roadmap, title="W1 task 2"
        )
        assert other.importance == "NORMAL"
        assert other.difficulty == "EASY"

    def test_task_attributes_default_when_omitted(
        self, api_client, user, goal
    ):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        roadmap = Roadmap.objects.get(user=user)
        draft = _fill_sprints(roadmap.draft)
        resp = api_client.put(MANUAL_URL, draft, format="json")
        assert resp.status_code == 200
        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 200
        task = RoadmapTask.objects.filter(sprint__roadmap=roadmap).first()
        assert task.importance == "NORMAL"
        assert task.difficulty == "MEDIUM"

    def test_invalid_task_attribute_rejected(
        self, api_client, user, goal
    ):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        draft = _fill_sprints(
            {
                "title": "",
                "summary": "",
                "sprints": [
                    {"title": "", "description": "", "tasks": []}
                    for _ in range(4)
                ],
            }
        )
        draft["sprints"][0]["tasks"][0]["importance"] = "URGENT"
        resp = api_client.put(MANUAL_URL, draft, format="json")
        assert resp.status_code == 400

    def test_put_allows_partial_draft(self, api_client, user, goal):
        """Relaxed validation: empty sprints/tasks save fine mid-build."""
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        draft = {"title": "", "summary": "", "sprints": []}
        resp = api_client.put(MANUAL_URL, draft, format="json")
        assert resp.status_code == 200
        roadmap = Roadmap.objects.get(user=user)
        assert roadmap.draft["sprints"] == []

    def test_put_validates_field_shapes(self, api_client, user, goal):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        bad = {
            "title": "",
            "summary": "",
            "sprints": [
                {
                    "title": "",
                    "description": "",
                    "tasks": [
                        {
                            "title": "",
                            "description": "",
                            "day": 1,
                            "estimated_minutes": 500,  # over max
                            "acceptance_criteria": "",
                            "depends_on": [],
                        }
                    ],
                }
            ],
        }
        resp = api_client.put(MANUAL_URL, bad, format="json")
        assert resp.status_code == 400

    def test_put_404_without_draft(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.put(MANUAL_URL, {"sprints": []}, format="json")
        assert resp.status_code == 404

    def test_put_cannot_touch_other_users_draft(
        self, api_client, user, other_user, draft_payload
    ):
        other_goal = Goal.objects.create(
            user=other_user,
            title="Other",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        Roadmap.objects.create(
            user=other_user, goal=other_goal,
            status=RoadmapStatus.DRAFT, draft=draft_payload,
        )
        api_client.force_authenticate(user)
        resp = api_client.put(
            MANUAL_URL, {"title": "", "summary": "", "sprints": []}, format="json"
        )
        assert resp.status_code == 404

    def test_manual_draft_approves_like_ai_draft(
        self, api_client, user, goal
    ):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        roadmap = Roadmap.objects.get(user=user)
        filled = _fill_sprints(dict(roadmap.draft))
        resp = api_client.put(MANUAL_URL, filled, format="json")
        assert resp.status_code == 200

        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 200
        assert resp.json()["status"] == "APPROVED"
        assert Sprint.objects.filter(roadmap=roadmap).count() == 4
        assert RoadmapTask.objects.filter(sprint__roadmap=roadmap).count() == 12

    def test_incomplete_manual_draft_fails_approval(
        self, api_client, user, goal
    ):
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        roadmap = Roadmap.objects.get(user=user)
        # Seeded draft has zero tasks — approval requires >=1 overall.
        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 400
        assert resp.json()["code"] == "invalid_draft"
        roadmap.refresh_from_db()
        assert roadmap.status == RoadmapStatus.DRAFT

    def test_sparse_manual_draft_approves(
        self, api_client, user, goal
    ):
        """One task in one week, empty weeks elsewhere — approvable."""
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        roadmap = Roadmap.objects.get(user=user)
        draft = {
            "title": "",
            "summary": "",
            "sprints": [
                {
                    "title": f"Week {i + 1}",
                    "description": "",
                    "tasks": [
                        _manual_task(title="Only task", day=1)
                    ]
                    if i == 0
                    else [],
                }
                for i in range(4)
            ],
        }
        resp = api_client.put(MANUAL_URL, draft, format="json")
        assert resp.status_code == 200
        resp = api_client.post(f"/api/v1/roadmaps/{roadmap.id}/approve/")
        assert resp.status_code == 200
        assert RoadmapTask.objects.filter(
            sprint__roadmap=roadmap
        ).count() == 1

    def test_discard_manual_draft_preserves_approved(
        self, api_client, user, goal, draft_payload
    ):
        approved = _approved_roadmap(user, goal, draft_payload)
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/")
        assert resp.status_code == 204
        approved.refresh_from_db()
        assert approved.status == RoadmapStatus.APPROVED

    def test_scrum_master_cannot_touch_learner_draft(
        self, api_client, user, goal, other_user, draft_payload
    ):
        from apps.accounts.models import Role

        mentor = User.objects.create_user(
            email="mentor@example.com", password="x" * 12,
            role=Role.SCRUM_MASTER,
        )
        api_client.force_authenticate(user)
        api_client.post(MANUAL_URL)
        draft = Roadmap.objects.get(user=user, status=RoadmapStatus.DRAFT)

        api_client.force_authenticate(mentor)
        resp = api_client.put(
            MANUAL_URL, {"title": "", "summary": "", "sprints": []}, format="json"
        )
        assert resp.status_code == 404
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/approve/")
        assert resp.status_code == 404
        resp = api_client.post(f"/api/v1/roadmaps/{draft.id}/discard/")
        assert resp.status_code == 404
        draft.refresh_from_db()
        assert draft.status == RoadmapStatus.DRAFT
