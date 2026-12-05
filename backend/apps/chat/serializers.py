"""Serializers for the chat app.

Privacy (AGENTS.md §6): notifications are private to their recipient —
mentors and admins never see a learner's notification history through the API.
The same privacy principle applies to chat: users only see their own
conversations and messages unless they have the appropriate role scope.
"""

from rest_framework import serializers

from apps.chat.models import Conversation, Message


class ConversationReadSerializer(serializers.ModelSerializer):
    """Read-only serializer for conversation metadata."""

    learner_email = serializers.EmailField(source="user.email", read_only=True)
    pace_partner_email = serializers.EmailField(source="pace_partner.email", read_only=True)
    learner_name = serializers.CharField(
        source="user.get_full_name", read_only=True, default=""
    )
    pace_partner_name = serializers.CharField(
        source="pace_partner.get_full_name", read_only=True, default=""
    )

    class Meta:
        model = Conversation
        fields = [
            "id",
            "started_at",
            "ended_at",
            "user_last_read_at",
            "pace_partner_last_read_at",
            "learner_email",
            "pace_partner_email",
            "learner_name",
            "pace_partner_name",
        ]
        read_only_fields = fields


class MessageReadSerializer(serializers.ModelSerializer):
    """Read-only serializer for a message."""

    sender_email = serializers.EmailField(source="sender.email", read_only=True)
    sender_name = serializers.CharField(
        source="sender.get_full_name", read_only=True, default=""
    )

    class Meta:
        model = Message
        fields = [
            "id",
            "sender",
            "sender_email",
            "sender_name",
            "body",
            "created_at",
        ]
        read_only_fields = ["id", "sender", "sender_email", "sender_name", "body", "created_at"]


class MessageWriteSerializer(serializers.Serializer):
    """Writer serializer for sending a message.

    Only `body` is accepted.  `sender` is derived from request.user at the
    view level; `conversation` is derived from the URL pk.  Neither should
    ever be supplied by the client.
    """

    body = serializers.CharField(
        max_length=4000,
        trim_whitespace=True,
        error_messages={"blank": "Message body cannot be blank."},
    )


class ConversationMarkReadSerializer(serializers.Serializer):
    """Empty writer serializer for marking a conversation read.

    The view determines which participant timestamp to update based on the
    authenticated user's role relative to the conversation.
    """
    pass
