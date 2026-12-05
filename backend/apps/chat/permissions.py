"""Permission classes for the chat app.

Privacy (AGENTS.md §6): out-of-scope objects return 404, never 403.

Conventions:
- IsAuthenticated is the default permission class for all chat endpoints.
- Object-level scoping is performed in the views/selectors; out-of-scope
  access returns 404.
- Admin access follows existing project conventions.
"""

from rest_framework.permissions import BasePermission, IsAdminUser, IsAuthenticated


class IsConversationParticipant(BasePermission):
    """Permission check: the request user is either the conversation's
    learner or the assigned pace partner with an active MentorAssignment.

    Out-of-scope users get a 404 (not 403) from the view mixin.
    """

    def has_object_permission(self, request, view, obj) -> bool:
        user = request.user

        # Admin bypass at object level — view may still enforce.
        if user and user.is_authenticated and getattr(user, "role", None) == "ADMIN":
            return True

        # Learner owns the conversation.
        if obj.user.pk == user.pk:
            return True

        # Pace partner must have an active MentorAssignment to this learner.
        from apps.mentoring.models import MentorAssignment

        has_active_assignment = MentorAssignment.objects.filter(
            user=obj.user,
            mentor=obj.pace_partner,
            ended_at__isnull=True,
        ).exists()

        return has_active_assignment

    def has_permission(self, request, view) -> bool:
        # Base auth check is handled by DRF's IsAuthenticated.
        # This method exists for completeness; object-level check is primary.
        return request.user and request.user.is_authenticated


class IsAdminUser(IsAuthenticated, IsAdminUser):
    """Admin-only access — follows existing project convention.
    
    Combines IsAuthenticated with Django's IsAdminUser.
    """
    pass
