from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.checkins.models import CheckIn
from apps.mentoring.models import MentorAssignment

User = get_user_model()

pytestmark = pytest.mark.django_db

BASE = "/api/v1/checkins/"


def make_user(email, role="USER"):
    return User.objects.create_user(email=email, password="x" * 12, role=role)


def today():
    return timezone.localdate()


def payload(**overrides):
    data = {
        "report_date": str(today()),
        "yesterday_accomplishments": "Did the roadmap tasks",
        "today_plan": "Continue sprint 1",
        "blockers": "",
        "proof_url": "",
    }
    data.update(overrides)
    return data


def make_checkin(user, day=None, **overrides):
    return CheckIn.objects.create(
        user=user,
        report_date=day or today(),
        yesterday_accomplishments="yesterday",
        today_plan="today",
        **overrides,
    )


class TestAuth:
    def test_anonymous_list_rejected(self, api_client):
        assert api_client.get(BASE).status_code == 401

    def test_anonymous_post_rejected(self, api_client):
        assert api_client.post(BASE, payload(), format="json").status_code == 401

    def test_anonymous_today_rejected(self, api_client):
        assert api_client.get(f"{BASE}today/").status_code == 401

    def test_anonymous_detail_rejected(self, api_client):
        c = make_checkin(make_user("a@ex.com"))
        assert api_client.get(f"{BASE}{c.id}/").status_code == 401
        assert api_client.patch(f"{BASE}{c.id}/", payload(), format="json").status_code == 401


class TestCreate:
    def test_create_today(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(BASE, payload(), format="json")
        assert res.status_code == 201
        assert res.data["user"] == user.id
        assert res.data["report_date"] == str(today())
        assert CheckIn.objects.filter(user=user).count() == 1

    def test_create_late_report_yesterday(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(
            BASE, payload(report_date=str(today() - timedelta(days=1))), format="json"
        )
        assert res.status_code == 201

    def test_exactly_90_days_ago_accepted(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(
            BASE,
            payload(report_date=str(today() - timedelta(days=90))),
            format="json",
        )
        assert res.status_code == 201

    def test_91_days_ago_rejected(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(
            BASE,
            payload(report_date=str(today() - timedelta(days=91))),
            format="json",
        )
        assert res.status_code == 400
        assert "report_date" in str(res.data)
        assert CheckIn.objects.count() == 0

    def test_future_date_rejected(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(
            BASE, payload(report_date=str(today() + timedelta(days=1))), format="json"
        )
        assert res.status_code == 400
        assert "report_date" in str(res.data)
        assert CheckIn.objects.count() == 0

    def test_duplicate_same_date_rejected(self, api_client):
        user = make_user("u@ex.com")
        make_checkin(user)
        api_client.force_authenticate(user)
        res = api_client.post(BASE, payload(), format="json")
        assert res.status_code == 409
        assert res.data["code"] == "checkin_exists"
        assert CheckIn.objects.filter(user=user).count() == 1

    def test_required_fields_validated(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(
            BASE,
            {"report_date": str(today()), "yesterday_accomplishments": "", "today_plan": ""},
            format="json",
        )
        assert res.status_code == 400

    def test_invalid_proof_url_rejected(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(BASE, payload(proof_url="not-a-url"), format="json")
        assert res.status_code == 400

    def test_user_field_in_payload_ignored(self, api_client):
        user = make_user("u@ex.com")
        other = make_user("other@ex.com")
        api_client.force_authenticate(user)
        res = api_client.post(BASE, payload(user=str(other.id)), format="json")
        assert res.status_code == 201
        assert CheckIn.objects.get().user == user


class TestEdit:
    def test_patch_own_checkin(self, api_client):
        user = make_user("u@ex.com")
        c = make_checkin(user)
        api_client.force_authenticate(user)
        res = api_client.patch(
            f"{BASE}{c.id}/",
            {"blockers": "waiting on review", "today_plan": "new plan"},
            format="json",
        )
        assert res.status_code == 200
        c.refresh_from_db()
        assert c.blockers == "waiting on review"
        assert c.today_plan == "new plan"

    def test_patch_cannot_change_owner(self, api_client):
        user = make_user("u@ex.com")
        other = make_user("other@ex.com")
        c = make_checkin(user)
        api_client.force_authenticate(user)
        api_client.patch(f"{BASE}{c.id}/", {"user": str(other.id)}, format="json")
        c.refresh_from_db()
        assert c.user == user

    def test_patch_other_users_checkin_404(self, api_client):
        user = make_user("u@ex.com")
        other = make_user("other@ex.com")
        c = make_checkin(other)
        api_client.force_authenticate(user)
        assert api_client.patch(
            f"{BASE}{c.id}/", {"today_plan": "hax"}, format="json"
        ).status_code == 404

    def test_patch_report_date_window_enforced(self, api_client):
        user = make_user("u@ex.com")
        c = make_checkin(user)
        api_client.force_authenticate(user)
        res = api_client.patch(
            f"{BASE}{c.id}/",
            {"report_date": str(today() - timedelta(days=91))},
            format="json",
        )
        assert res.status_code == 400
        c.refresh_from_db()
        assert c.report_date == today()

    def test_patch_future_date_rejected(self, api_client):
        user = make_user("u@ex.com")
        c = make_checkin(user)
        api_client.force_authenticate(user)
        res = api_client.patch(
            f"{BASE}{c.id}/",
            {"report_date": str(today() + timedelta(days=2))},
            format="json",
        )
        assert res.status_code == 400


class TestListAndToday:
    def test_list_own_newest_first(self, api_client):
        user = make_user("u@ex.com")
        make_checkin(user, day=today() - timedelta(days=3))
        make_checkin(user, day=today())
        make_checkin(user, day=today() - timedelta(days=1))
        make_checkin(make_user("other@ex.com"))
        api_client.force_authenticate(user)
        res = api_client.get(BASE)
        assert res.status_code == 200
        dates = [r["report_date"] for r in res.data["results"]]
        assert dates == sorted(dates, reverse=True)
        assert len(dates) == 3

    def test_list_date_filter(self, api_client):
        user = make_user("u@ex.com")
        make_checkin(user)
        make_checkin(user, day=today() - timedelta(days=1))
        api_client.force_authenticate(user)
        res = api_client.get(f"{BASE}?date={today()}")
        assert res.status_code == 200
        assert len(res.data["results"]) == 1

    def test_today_empty(self, api_client):
        user = make_user("u@ex.com")
        api_client.force_authenticate(user)
        res = api_client.get(f"{BASE}today/")
        assert res.status_code == 200
        assert res.data == {"checkin": None}

    def test_today_returns_checkin(self, api_client):
        user = make_user("u@ex.com")
        make_checkin(user)
        api_client.force_authenticate(user)
        res = api_client.get(f"{BASE}today/")
        assert res.status_code == 200
        assert res.data["checkin"]["report_date"] == str(today())


class TestMentorAndAdmin:
    """SCRUM_MASTER reads check-ins of users with an ACTIVE assignment;
    ADMIN retains full read access."""

    def test_mentor_sees_assigned_users_reports(self, api_client):
        mentor = make_user("m@ex.com", role="SCRUM_MASTER")
        mentee = make_user("mentee@ex.com")
        MentorAssignment.objects.create(user=mentee, mentor=mentor)
        make_checkin(mentee)
        make_checkin(make_user("other@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(BASE)
        assert res.status_code == 200
        results = res.data["results"]
        assert len(results) == 1
        assert results[0]["user_email"] == "mentee@ex.com"

    def test_mentor_sees_nothing_when_unassigned(self, api_client):
        mentor = make_user("m@ex.com", role="SCRUM_MASTER")
        make_checkin(make_user("mentee@ex.com"))
        api_client.force_authenticate(mentor)
        res = api_client.get(BASE)
        assert res.status_code == 200
        assert len(res.data["results"]) == 0

    def test_ex_mentor_loses_access_after_switch(self, api_client):
        old_mentor = make_user("old@ex.com", role="SCRUM_MASTER")
        new_mentor = make_user("new@ex.com", role="SCRUM_MASTER")
        mentee = make_user("mentee@ex.com")
        MentorAssignment.objects.create(user=mentee, mentor=old_mentor)
        c = make_checkin(mentee)
        # Switch: close old row, open new one (as the service does).
        MentorAssignment.objects.filter(user=mentee, ended_at__isnull=True).update(
            ended_at=timezone.now()
        )
        MentorAssignment.objects.create(user=mentee, mentor=new_mentor)

        api_client.force_authenticate(old_mentor)
        assert api_client.get(f"{BASE}{c.id}/").status_code == 404
        assert api_client.get(BASE).data["results"] == []

        api_client.force_authenticate(new_mentor)
        assert api_client.get(f"{BASE}{c.id}/").status_code == 200

    def test_mentor_reads_assigned_detail(self, api_client):
        mentor = make_user("m@ex.com", role="SCRUM_MASTER")
        mentee = make_user("mentee@ex.com")
        MentorAssignment.objects.create(user=mentee, mentor=mentor)
        c = make_checkin(mentee)
        api_client.force_authenticate(mentor)
        assert api_client.get(f"{BASE}{c.id}/").status_code == 200

    def test_mentor_cannot_read_unassigned_detail(self, api_client):
        mentor = make_user("m@ex.com", role="SCRUM_MASTER")
        other_mentor = make_user("m2@ex.com", role="SCRUM_MASTER")
        mentee = make_user("mentee@ex.com")
        MentorAssignment.objects.create(user=mentee, mentor=other_mentor)
        c = make_checkin(mentee)
        api_client.force_authenticate(mentor)
        assert api_client.get(f"{BASE}{c.id}/").status_code == 404

    def test_mentor_cannot_patch(self, api_client):
        mentor = make_user("m@ex.com", role="SCRUM_MASTER")
        mentee = make_user("mentee@ex.com")
        MentorAssignment.objects.create(user=mentee, mentor=mentor)
        c = make_checkin(mentee)
        api_client.force_authenticate(mentor)
        assert api_client.patch(
            f"{BASE}{c.id}/", {"today_plan": "x"}, format="json"
        ).status_code == 404

    def test_admin_sees_all(self, api_client):
        admin = make_user("admin@ex.com", role="ADMIN")
        make_checkin(make_user("a@ex.com"))
        make_checkin(make_user("b@ex.com"))
        api_client.force_authenticate(admin)
        res = api_client.get(BASE)
        assert res.status_code == 200
        assert len(res.data["results"]) == 2

    def test_admin_reads_any_detail(self, api_client):
        admin = make_user("admin@ex.com", role="ADMIN")
        c = make_checkin(make_user("a@ex.com"))
        api_client.force_authenticate(admin)
        assert api_client.get(f"{BASE}{c.id}/").status_code == 200
