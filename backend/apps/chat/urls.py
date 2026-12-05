from django.urls import path

from .views import (
    AdminConversationListView,
    ConversationListView,
    ConversationMarkReadView,
    ConversationMessageListView,
    MessageCreateView,
    UnreadCountView,
)

urlpatterns = [
    path("conversations/", ConversationListView.as_view(), name="conversation-list"),
    path(
        "conversations/<uuid:pk>/messages/",
        ConversationMessageListView.as_view(),
        name="conversation-messages",
    ),
    path(
        "conversations/<uuid:pk>/messages/",
        MessageCreateView.as_view(),
        name="message-create",
    ),
    path(
        "conversations/<uuid:pk>/read/",
        ConversationMarkReadView.as_view(),
        name="conversation-mark-read",
    ),
    path("unread-count/", UnreadCountView.as_view(), name="unread-count"),
    path(
        "admin/conversations/",
        AdminConversationListView.as_view(),
        name="admin-conversation-list",
    ),
]
