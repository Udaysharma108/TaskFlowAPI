from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAdminRole(BasePermission):
    """Only Admin-role users may proceed."""

    message = "Access restricted to Administrators."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_admin
        )


class IsManagerOrAbove(BasePermission):
    """Admin and Manager roles may proceed."""

    message = "Access restricted to Managers and Administrators."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_manager
        )


class IsOwnerOrManagerOrAbove(BasePermission):
    """
    Object-level permission:
    - Admins and Managers can do anything.
    - Employees can only modify objects they own (assigned_to == request.user).
    """

    message = "You do not have permission to modify this resource."

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False

        # Admins and Managers bypass all object-level checks
        if request.user.is_manager:
            return True

        # Employees get read-only access to objects assigned to them
        if request.method in SAFE_METHODS:
            assignee = getattr(obj, "assigned_to", None)
            return assignee == request.user

        # Employees cannot mutate objects owned by others
        assignee = getattr(obj, "assigned_to", None)
        return assignee == request.user


class IsAuthenticatedReadOnly(BasePermission):
    """Any authenticated user may read; write is blocked."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.method in SAFE_METHODS
        )


class IsSelfOrAdmin(BasePermission):
    """
    User profile update:
    - Admins can update any profile.
    - Other users can only update their own profile.
    """

    message = "You can only modify your own profile."

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_admin:
            return True
        return obj == request.user
