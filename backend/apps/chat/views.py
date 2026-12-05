"""Chat API views. Views stay thin; business logic is in services/selected."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination

from .models import Conversation
from .permissions import IsAdminUser
from .selectors import conversations_for_user, messages_for_conversation, unread_count_for_user
from .serializers import (
    ConversationReadSerializer,
    MessageReadSerializer,
    MessageWriteSerializer,
)
from .services import (
    mark_conversation_read,
    send_message,
)


class ConversationListView(APIView):
    """GET /api/v1/chat/conversations/

    Role-scoped conversation list:
    - USER  → own conversations (learner or pace partner), including historical.
    - SCRUM_MASTER → conversations for currently assigned learners only.
    - ADMIN → all conversations (follows existing admin conventions).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        qs = conversations_for_user(user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = ConversationReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ConversationMessageListView(APIView):
    """GET /api/v1/chat/conversations/<uuid:pk>/messages/

    Paginated message history for the scoped conversation.
    Consistent chronological ordering (newest first) for frontend display.
    Handles pagination without duplicate or missing messages during normal polling.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        # Look up conversation; 404 if not found or out of scope.
        from django.shortcuts import get_object_or_404

        conversation = get_object_or_404(
            conversations_for_user(request.user),
            pk=pk,
        )

        # Re-fetch messages scoped to the user.
        messages = messages_for_conversation(conversation, request.user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(messages, request)
        serializer = MessageReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class MessageCreateView(APIView):
    """POST /api/v1/chat/conversations/<uuid:pk>/messages/

    Send a message in an active conversation.

    - Body only; sender derived from request.user.
    - Conversation must be active (not ended).
    - If sender is the pace partner, must have active MentorAssignment.
    - Blank/whitespace-only bodies rejected.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = MessageWriteSerializer

    def post(self, request, pk):
        conversation = conversation_from_pk(pk, request.user)

        # --- Validation via service layer ---
        try:
            message = send_message(
                conversation=conversation,
                sender=request.user,
                body=request.data.get("body", ""),
            )
        except ValueError as exc:
            return Response(
                {"code": "invalid_request", "message": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = MessageReadSerializer(message)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


def conversation_from_pk(pk, user):
    """Look up a conversation by pk, scoped to the user.

    Returns the conversation if the user has access, else raises 404.
    """
    from django.shortcuts import get_object_or_404

    qs = conversations_for_user(user)
    conv = get_object_or_404(qs, pk=pk)
    return conv


class ConversationMarkReadView(APIView):
    """POST /api/v1/chat/conversations/<uuid:pk>/read/

    Mark the corresponding participant's read timestamp.

    - Learner → updates user_last_read_at
    - Pace partner → updates pace_partner_last_read_at
    - Admin inspection must NOT change participant read state.
    - Unauthorized callers receive 404.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        conversation = conversation_from_pk(pk, request.user)

        # Admin check: if the user is ADMIN, do NOT modify participant timestamps.
        if getattr(request.user, "role", None) == "ADMIN":
            # Admin may view the conversation; return it without marking read.
            serializer = ConversationReadSerializer(conversation)
            return Response(serializer.data)

        # Non-admin: update the appropriate participant timestamp.
        mark_conversation_read(conversation, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UnreadCountView(APIView):
    """GET /api/v1/chat/unread-count/

    Return unread count scoped to the authenticated user.
    Learner and Pace Partner read tracking are independent.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = unread_count_for_user(request.user)
        return Response({"count": count})


class AdminConversationListView(APIView):
    """GET /api/v1/admin/chat/conversations/

    Admin-only endpoint. Paginated conversation list.
    Optional filters by learner and pace partner, following existing API conventions.
    """

    permission_classes = [IsAdminUser]

    def get(self, request):
        qs = Conversation.objects.all()

        # Optional filters
        learner_id = request.query_params.get("learner")
        pace_partner_id = request.query_params.get("pace_partner")

        if learner_id:
            qs = qs.filter(user_id=learner_id)
        if pace_partner_id:
            qs = qs.filter(pace_partner_id=pace_partner_id)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = ConversationReadSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
