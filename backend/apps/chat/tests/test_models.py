"""Model tests for the chat app: Conversation and Message."""
from datetime import timedelta

import pytest
from django.db import IntegrityError
from django.utils import timezone

from apps.accounts.models import User
from apps.chat.models import Conversation, Message


def make_user(email="user@ex.com", role="USER"):
    return User.objects.create_user(email=email, password="x" * 12, role=role)


@pytest.mark.django_db
def test_one_active_conversation_per_learner():
    """At most one active (ended_at IS NULL) conversation per user."""
    user = make_user("learner1@ex.com")
    mentor = make_user("mentor1@ex.com", role="SCRUM_MASTER")

    # First active conversation
    conv1 = Conversation.objects.create(user=user, pace_partner=mentor)  # noqa: F841
    assert Conversation.objects.filter(user=user, ended_at__isnull=True).count() == 1

    # Creating another active conversation for the same user should fail
    # because of the partial UniqueConstraint (ended_at IS NULL).
    with pytest.raises(IntegrityError):
        Conversation.objects.create(user=user, pace_partner=mentor)


@pytest.mark.django_db
def test_multiple_historical_conversations_allowed():
    """Multiple historical (ended) conversations are allowed for the same learner."""
    user = make_user("learner2@ex.com")
    mentor = make_user("mentor2@ex.com", role="SCRUM_MASTER")

    conv1 = Conversation.objects.create(user=user, pace_partner=mentor)  # noqa: F841
    conv1.ended_at = timezone.now() + timedelta(days=1)  # type: ignore[attr-defined]
    conv1.save()

    conv2 = Conversation.objects.create(user=user, pace_partner=mentor)
    conv2.ended_at = timezone.now() + timedelta(days=2)  # type: ignore[attr-defined]
    conv2.save()

    all_convs = Conversation.objects.filter(user=user).order_by("-started_at")
    assert all_convs.count() == 2
    assert all_convs[0].ended_at is not None
    assert all_convs[1].ended_at is not None


@pytest.mark.django_db
def test_self_conversation_rejected():
    """Learner and pace partner cannot be the same user."""
    user = make_user("solo@ex.com", role="USER")

    with pytest.raises(IntegrityError):
        Conversation.objects.create(user=user, pace_partner=user)


@pytest.mark.django_db
def test_message_create_works_with_valid_conversation():
    """A message can be created and belongs to a valid conversation."""
    user = make_user("learner3@ex.com")
    mentor = make_user("mentor3@ex.com", role="SCRUM_MASTER")

    conv = Conversation.objects.create(user=user, pace_partner=mentor)
    message = Message.objects.create(
        conversation=conv,
        sender=mentor,
        body="Hello there!",
    )
    assert message.pk is not None
    assert message.conversation == conv
    assert Message.objects.filter(pk=message.pk).count() == 1


@pytest.mark.django_db
def test_message_has_sender_and_body():
    """A message has a sender and a non-blank body."""
    user = make_user("learner4@ex.com")
    mentor = make_user("mentor4@ex.com", role="SCRUM_MASTER")

    conv = Conversation.objects.create(user=user, pace_partner=mentor)
    message = Message.objects.create(
        conversation=conv,
        sender=mentor,
        body="Hi!",
    )
    assert message.body == "Hi!"
    assert message.sender == mentor
    assert str(message)  # should not raise
