"""Notification centre + reminder preference APIs.

Privacy rule under test throughout: notifications are private to their
recipient — other users, mentors and admins cannot read or mutate them
(there is no scoping parameter at all).
"""

import pytest
from django.contrib.auth import get_user_model

from apps.board.tests.test_task_review import make_mentor, make_user
from apps.notifications.models import (
    Notification,
    NotificationPreference,
    NotificationType,
)
from apps.notifications.services import notify

User = get_user_model()

pytestmark = pytest.mark.django_db

LIST = "/api/v1/notifications/"
UNREAD = "/api/v1/notifications/unread-count/"
READ_ALL = "/api/v1/notifications/read-all/"
PREFS = "/api/v1/notifications/preferences/"
PAUSE = "/api/v1/notifications/preferences/pause/"


@pytest.fixture
def learner():
    return make_user("learner@ex.com")


@pytest.fixture
def other():
    return make_user("other@ex.com")


def make_notification(user, **kwargs):
    defaults = dict(
        type=NotificationType.REMINDER_CHECKIN,
        title="Ping",
        message="Hello",
    )
    defaults.update(kwargs)
    return notify(recipient=user, **defaults)


class TestListAndCount:
    def test_lists_only_own_notifications(self, api_client, learner, other):
        make_notification(learner, title="Mine")
        make_notification(other, title="Theirs")
        api_client.force_authenticate(learner)
        res = api_client.get(LIST)
        assert res.status_code == 200
        titles = [n["title"] for n in res.json()["results"]]
        assert titles == ["Mine"]

    def test_unread_count(self, api_client, learner, other):
        make_notification(learner)
        make_notification(learner)
        n = make_notification(learner)
        from apps.notifications.services import mark_read

        mark_read(notification=n)
        make_notification(other)  # must not leak into learner's count
        api_client.force_authenticate(learner)
        res = api_client.get(UNREAD)
        assert res.status_code == 200
        assert res.json()["count"] == 2

    def test_unread_filter(self, api_client, learner):
        make_notification(learner, title="Read me")
        from apps.notifications.services import mark_read

        mark_read(notification=Notification.objects.get(title="Read me"))
        make_notification(learner, title="Unread me")
        api_client.force_authenticate(learner)
        res = api_client.get(f"{LIST}?unread=1")
        titles = [n["title"] for n in res.json()["results"]]
        assert titles == ["Unread me"]

    def test_pagination(self, api_client, learner):
        for i in range(25):
            make_notification(learner, title=f"N{i}")
        api_client.force_authenticate(learner)
        res = api_client.get(LIST)
        body = res.json()
        assert body["count"] == 25
        assert len(body["results"]) == 20
        assert body["next"] is not None

    def test_requires_auth(self, api_client):
        assert api_client.get(LIST).status_code == 401
        assert api_client.get(UNREAD).status_code == 401


class TestMarkRead:
    def test_mark_one_read(self, api_client, learner, other):
        mine = make_notification(learner)
        theirs = make_notification(other)
        api_client.force_authenticate(learner)
        res = api_client.post(f"{LIST}{mine.id}/read/")
        assert res.status_code == 200
        assert res.json()["is_read"] is True
        # Other user's notification is invisible -> 404, not a leak.
        assert api_client.post(f"{LIST}{theirs.id}/read/").status_code == 404

    def test_mark_read_idempotent(self, api_client, learner):
        n = make_notification(learner)
        api_client.force_authenticate(learner)
        assert api_client.post(f"{LIST}{n.id}/read/").status_code == 200
        assert api_client.post(f"{LIST}{n.id}/read/").status_code == 200
        assert Notification.objects.get(pk=n.pk).read_at is not None

    def test_mark_all_read(self, api_client, learner, other):
        for _ in range(3):
            make_notification(learner)
        make_notification(other)
        api_client.force_authenticate(learner)
        res = api_client.post(READ_ALL)
        assert res.status_code == 200
        assert res.json()["count"] == 0
        assert api_client.get(UNREAD).json()["count"] == 0
        # The other user's notifications are untouched.
        assert Notification.objects.filter(recipient=other, read_at__isnull=True).count() == 1

    def test_mentor_cannot_read_learner_notifications(self, api_client, learner):
        n = make_notification(learner)
        mentor = make_mentor()
        api_client.force_authenticate(mentor)
        # Mentors have no access to learner notification history at all.
        assert api_client.get(LIST).json()["count"] == 0
        assert api_client.post(f"{LIST}{n.id}/read/").status_code == 404


class TestPreferences:
    def test_defaults_provisioned(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.get(PREFS)
        assert res.status_code == 200
        body = res.json()
        assert body["reminder_days"] == [0, 1, 2, 3, 4, 5]
        assert body["reminder_time"] == "09:00:00"
        assert body["reminder_timezone"] == "Asia/Kolkata"
        assert body["paused"] is False
        assert body["checkin_enabled"] is True

    def test_patch_persists(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.patch(
            PREFS,
            {
                "reminder_days": [1, 3, 5],
                "reminder_time": "19:30",
                "reminder_timezone": "America/New_York",
                "checkin_enabled": False,
                "paused": True,
            },
            format="json",
        )
        assert res.status_code == 200
        body = res.json()
        assert body["reminder_days"] == [1, 3, 5]
        assert body["reminder_time"] == "19:30:00"
        assert body["reminder_timezone"] == "America/New_York"
        assert body["checkin_enabled"] is False
        assert body["paused"] is True
        pref = NotificationPreference.objects.get(user=learner)
        assert pref.reminder_days == [1, 3, 5]
        assert pref.paused is True

    def test_days_validated(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.patch(PREFS, {"reminder_days": [7]}, format="json")
        assert res.status_code == 400
        res = api_client.patch(PREFS, {"reminder_days": "x"}, format="json")
        assert res.status_code == 400

    def test_timezone_validated(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.patch(PREFS, {"reminder_timezone": "Mars/Olympus"}, format="json")
        assert res.status_code == 400

    def test_pause_endpoint(self, api_client, learner):
        api_client.force_authenticate(learner)
        res = api_client.post(PAUSE, {"paused": True}, format="json")
        assert res.status_code == 200
        assert res.json()["paused"] is True
        res = api_client.post(PAUSE, {"paused": False}, format="json")
        assert res.json()["paused"] is False
        res = api_client.post(PAUSE, {"paused": "yes"}, format="json")
        assert res.status_code == 400

    def test_preferences_are_private(self, api_client, learner, other):
        api_client.force_authenticate(other)
        api_client.patch(PREFS, {"paused": True}, format="json")
        api_client.force_authenticate(learner)
        res = api_client.get(PREFS)
        assert res.json()["paused"] is False


class TestDedupe:
    def test_dedupe_key_prevents_duplicates(self, api_client, learner):
        n1 = notify(
            recipient=learner,
            type=NotificationType.TASK_ASSIGNED,
            title="t",
            message="m",
            dedupe_key="task-assigned:abc",
        )
        n2 = notify(
            recipient=learner,
            type=NotificationType.TASK_ASSIGNED,
            title="t",
            message="m",
            dedupe_key="task-assigned:abc",
        )
        assert n1.pk == n2.pk
        assert Notification.objects.filter(recipient=learner).count() == 1

    def test_dedupe_is_per_recipient(self, learner, other):
        notify(recipient=learner, type=NotificationType.TASK_ASSIGNED,
               title="t", message="m", dedupe_key="same")
        notify(recipient=other, type=NotificationType.TASK_ASSIGNED,
               title="t", message="m", dedupe_key="same")
        assert Notification.objects.count() == 2
