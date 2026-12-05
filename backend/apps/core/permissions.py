from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import Role


class IsAdmin(BasePermission):
    """Full administrative access."""

    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated and request.user.role == Role.ADMIN
        )


class IsScrumMaster(BasePermission):
    """Access for users with the SCRUM_MASTER role."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == Role.SCRUM_MASTER
        )


class IsOwnerOrAdmin(BasePermission):
    """
    Object-level guard for detail routes. Expects the view to expose
    `get_owner(obj)` or the object itself to have an `owner`/`user` FK.
    Out-of-scope objects should return 404 in the view (see AGENTS.md §6).
    """

    admin_only = False

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role == Role.ADMIN:
            return True
        owner = getattr(obj, "owner", getattr(obj, "user", None))
        return owner is not None and owner.pk == request.user.pk


class ReadOnlyForUnauthenticatedScopedUsers(BasePermission):
    """Example scaffold: mentors may read assigned users' data, users only their own."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return request.user and request.user.is_authenticated
        return True
