import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.accounts.models import Role
from apps.goals.models import Goal, GoalStatus
from apps.goals.services import ActiveGoalExists, create_goal

User = get_user_model()

pytestmark = pytest.mark.django_db

GOAL_PAYLOAD = {
    "title": "Learn Django",
    "description": "Build real projects",
    "current_level": "BEGINNER",
    "daily_availability_minutes": 45,
    "preferred_session_slot": "EVENING",
    "preferred_language": "ENGLISH",
}


@pytest.fixture
def user():
    return User.objects.create_user(email="learner@example.com", password="x" * 12)


@pytest.fixture
def other_user():
    return User.objects.create_user(email="other@example.com", password="x" * 12)


def make_goal(user, **overrides):
    data = {**GOAL_PAYLOAD, **overrides}
    return Goal.objects.create(user=user, status=GoalStatus.ACTIVE, **data)


class TestGetMyGoal:
    def test_requires_auth(self, api_client):
        assert api_client.get("/api/v1/goals/me/").status_code == 401

    def test_returns_404_when_no_goal(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/goals/me/")
        assert resp.status_code == 404
        assert resp.json()["code"] == "not_found"

    def test_returns_own_goal(self, api_client, user):
        goal = make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.get("/api/v1/goals/me/")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == str(goal.id)
        assert body["title"] == "Learn Django"
        assert body["status"] == "ACTIVE"
        assert "user" not in body

    def test_other_users_goal_not_visible(self, api_client, user, other_user):
        make_goal(other_user, title="Someone else's goal")
        api_client.force_authenticate(user)
        assert api_client.get("/api/v1/goals/me/").status_code == 404

    def test_scrum_master_gets_own_goal_only(self, api_client, user):
        mentor = User.objects.create_user(
            email="mentor@example.com", password="x" * 12, role=Role.SCRUM_MASTER
        )
        make_goal(user)
        api_client.force_authenticate(mentor)
        # No invented cross-user access: mentor sees own (empty) goal space.
        assert api_client.get("/api/v1/goals/me/").status_code == 404


class TestCreateGoal:
    def test_requires_auth(self, api_client):
        resp = api_client.post("/api/v1/goals/", GOAL_PAYLOAD)
        assert resp.status_code == 401

    def test_create_success(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/goals/", GOAL_PAYLOAD)
        assert resp.status_code == 201
        body = resp.json()
        assert body["title"] == "Learn Django"
        assert body["status"] == "ACTIVE"
        assert body["daily_availability_minutes"] == 45
        goal = Goal.objects.get(user=user)
        assert goal.status == GoalStatus.ACTIVE

    def test_create_minimal_payload(self, api_client, user):
        api_client.force_authenticate(user)
        payload = {
            "title": "Read more",
            "current_level": "ADVANCED",
            "daily_availability_minutes": 15,
            "preferred_session_slot": "FLEXIBLE",
            "preferred_language": "HINDI",
        }
        resp = api_client.post("/api/v1/goals/", payload)
        assert resp.status_code == 201
        assert resp.json()["description"] == ""

    @pytest.mark.parametrize("minutes", [1, 1440])
    def test_availability_boundary_values_accepted(self, api_client, user, minutes):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/", {**GOAL_PAYLOAD, "daily_availability_minutes": minutes}
        )
        assert resp.status_code == 201
        assert resp.json()["daily_availability_minutes"] == minutes

    @pytest.mark.parametrize("minutes", [0, -5, 1441])
    def test_availability_out_of_range_rejected(self, api_client, user, minutes):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/", {**GOAL_PAYLOAD, "daily_availability_minutes": minutes}
        )
        assert resp.status_code == 400
        assert "daily_availability_minutes" in resp.json()["fields"]

    def test_empty_title_rejected(self, api_client, user):
        api_client.force_authenticate(user)
        for bad in ("", "   ", "ab"):
            resp = api_client.post("/api/v1/goals/", {**GOAL_PAYLOAD, "title": bad})
            assert resp.status_code == 400, bad
            assert "title" in resp.json()["fields"]

    def test_cannot_set_user_or_status(self, api_client, user, other_user):
        api_client.force_authenticate(user)
        payload = {
            **GOAL_PAYLOAD,
            "user": str(other_user.id),
            "status": "DRAFT",
        }
        resp = api_client.post("/api/v1/goals/", payload)
        assert resp.status_code == 201
        goal = Goal.objects.get(user=user)
        assert goal.status == GoalStatus.ACTIVE
        assert not Goal.objects.filter(user=other_user).exists()

    def test_duplicate_active_goal_rejected(self, api_client, user):
        make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/goals/", GOAL_PAYLOAD)
        assert resp.status_code == 409
        assert resp.json()["code"] == "goal_already_exists"
        assert Goal.objects.filter(user=user).count() == 1

    def test_validation_errors(self, api_client, user):
        api_client.force_authenticate(user)
        cases = [
            ({**GOAL_PAYLOAD, "title": ""}, "title"),
            ({**GOAL_PAYLOAD, "title": "ab"}, "title"),
            ({**GOAL_PAYLOAD, "current_level": "EXPERT"}, "current_level"),
            ({**GOAL_PAYLOAD, "daily_availability_minutes": 0}, "daily_availability_minutes"),
            ({**GOAL_PAYLOAD, "daily_availability_minutes": -30}, "daily_availability_minutes"),
            ({**GOAL_PAYLOAD, "preferred_session_slot": "NIGHT"}, "preferred_session_slot"),
            ({**GOAL_PAYLOAD, "preferred_language": "FRENCH"}, "preferred_language"),
            ({k: v for k, v in GOAL_PAYLOAD.items() if k != "title"}, "title"),
        ]
        for payload, field in cases:
            resp = api_client.post("/api/v1/goals/", payload)
            assert resp.status_code == 400, payload
            body = resp.json()
            assert body["code"]
            assert field in body["fields"]


class TestUpdateMyGoal:
    def test_requires_auth(self, api_client):
        assert api_client.patch("/api/v1/goals/me/", GOAL_PAYLOAD).status_code == 401

    def test_update_success(self, api_client, user):
        goal = make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/goals/me/", {"title": "Learn Django + DRF", "daily_availability_minutes": 60}
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["title"] == "Learn Django + DRF"
        assert body["daily_availability_minutes"] == 60
        # Untouched fields preserved
        assert body["current_level"] == "BEGINNER"
        goal.refresh_from_db()
        assert goal.title == "Learn Django + DRF"

    def test_update_404_when_no_goal(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.patch("/api/v1/goals/me/", {"title": "New goal title"})
        assert resp.status_code == 404

    def test_update_cannot_change_status_or_user(self, api_client, user, other_user):
        make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/goals/me/",
            {"status": "DRAFT", "user": str(other_user.id), "title": "Updated"},
        )
        assert resp.status_code == 200
        goal = Goal.objects.get(user=user)
        assert goal.status == GoalStatus.ACTIVE
        assert goal.title == "Updated"

    def test_update_validation_error(self, api_client, user):
        make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.patch("/api/v1/goals/me/", {"daily_availability_minutes": 0})
        assert resp.status_code == 400


class TestModelConstraints:
    def test_db_enforces_one_active_goal_per_user(self, user):
        make_goal(user)
        with pytest.raises(IntegrityError), transaction.atomic():
            Goal.objects.create(
                user=user,
                title="Second",
                current_level="BEGINNER",
                daily_availability_minutes=30,
                preferred_session_slot="MORNING",
                preferred_language="ENGLISH",
                status=GoalStatus.ACTIVE,
            )

    def test_draft_plus_active_allowed(self, user):
        make_goal(user)
        Goal.objects.create(
            user=user,
            title="Draft idea",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.DRAFT,
        )
        assert Goal.objects.filter(user=user).count() == 2

    def test_service_rejects_duplicate_active(self, user):
        make_goal(user)
        with pytest.raises(ActiveGoalExists):
            create_goal(user=user, data=GOAL_PAYLOAD)


class TestGoalDuration:
    def test_default_duration_is_30_days(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/goals/", GOAL_PAYLOAD)
        assert resp.status_code == 201
        assert resp.json()["target_duration_days"] == 30
        assert Goal.objects.get(user=user).target_duration_days == 30

    def test_existing_goal_defaults_to_30(self, user):
        # Goals created without the field (pre-migration rows) get 30.
        goal = Goal.objects.create(
            user=user,
            title="Old goal",
            current_level="BEGINNER",
            daily_availability_minutes=30,
            preferred_session_slot="MORNING",
            preferred_language="ENGLISH",
            status=GoalStatus.ACTIVE,
        )
        assert goal.target_duration_days == 30

    @pytest.mark.parametrize(
        "amount,unit,expected",
        [
            (1, "MONTHS", 30),
            (3, "MONTHS", 90),
            (12, "MONTHS", 360),
            (7, "DAYS", 7),
            (30, "DAYS", 30),
            (365, "DAYS", 365),
        ],
    )
    def test_duration_converted_to_days(
        self, api_client, user, amount, unit, expected
    ):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/",
            {
                **GOAL_PAYLOAD,
                "target_duration": amount,
                "target_duration_unit": unit,
            },
        )
        assert resp.status_code == 201
        assert resp.json()["target_duration_days"] == expected

    @pytest.mark.parametrize(
        "amount,unit",
        [
            (0, "DAYS"),
            (-5, "DAYS"),
            (366, "DAYS"),
            (0, "MONTHS"),
            (13, "MONTHS"),  # 390 days > 365
        ],
    )
    def test_invalid_durations_rejected(self, api_client, user, amount, unit):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/",
            {
                **GOAL_PAYLOAD,
                "target_duration": amount,
                "target_duration_unit": unit,
            },
        )
        assert resp.status_code == 400
        assert "target_duration" in resp.json()["fields"]

    def test_unit_without_amount_rejected(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/",
            {**GOAL_PAYLOAD, "target_duration_unit": "DAYS"},
        )
        assert resp.status_code == 400

    def test_invalid_unit_rejected(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/",
            {
                **GOAL_PAYLOAD,
                "target_duration": 10,
                "target_duration_unit": "WEEKS",
            },
        )
        assert resp.status_code == 400

    def test_patch_updates_duration(self, api_client, user):
        make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/goals/me/",
            {"target_duration": 2, "target_duration_unit": "MONTHS"},
        )
        assert resp.status_code == 200
        assert resp.json()["target_duration_days"] == 60
        assert Goal.objects.get(user=user).target_duration_days == 60

    def test_patch_invalid_duration_rejected(self, api_client, user):
        make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/goals/me/",
            {"target_duration": 400, "target_duration_unit": "DAYS"},
        )
        assert resp.status_code == 400

    def test_db_constraint_enforces_duration_bounds(self, user):
        for bad in (0, 366):
            with pytest.raises(IntegrityError), transaction.atomic():
                Goal.objects.create(
                    user=user,
                    title="Bad duration",
                    current_level="BEGINNER",
                    daily_availability_minutes=30,
                    target_duration_days=bad,
                    preferred_session_slot="MORNING",
                    preferred_language="ENGLISH",
                    status=GoalStatus.ACTIVE,
                )


class TestGoalTaskPreferences:
    """Optional planning prefs: default task minutes + difficulty."""

    def test_create_with_preferences(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post(
            "/api/v1/goals/",
            {
                **GOAL_PAYLOAD,
                "default_task_minutes": 45,
                "default_task_difficulty": "HARD",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["default_task_minutes"] == 45
        assert body["default_task_difficulty"] == "HARD"

    def test_preferences_default_when_omitted(self, api_client, user):
        api_client.force_authenticate(user)
        resp = api_client.post("/api/v1/goals/", GOAL_PAYLOAD)
        assert resp.status_code == 201
        body = resp.json()
        assert body["default_task_minutes"] == 30
        assert body["default_task_difficulty"] == "MEDIUM"

    def test_invalid_preferences_rejected(self, api_client, user):
        api_client.force_authenticate(user)
        for payload in (
            {"default_task_minutes": 0},
            {"default_task_minutes": 500},
            {"default_task_difficulty": "IMPOSSIBLE"},
        ):
            resp = api_client.post(
                "/api/v1/goals/", {**GOAL_PAYLOAD, **payload}
            )
            assert resp.status_code == 400

    def test_patch_updates_preferences(self, api_client, user):
        make_goal(user)
        api_client.force_authenticate(user)
        resp = api_client.patch(
            "/api/v1/goals/me/",
            {"default_task_minutes": 60, "default_task_difficulty": "EASY"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["default_task_minutes"] == 60
        assert body["default_task_difficulty"] == "EASY"
