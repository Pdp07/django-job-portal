from rest_framework.permissions import BasePermission
from accounts.models import CustomUser


class IsSeeker(BasePermission):
    """Allow access only to authenticated Job Seekers (role=0)."""
    message = 'Only Job Seekers can perform this action.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == CustomUser.Role.SEEKER
        )

class IsRecruiter(BasePermission):
    """Allow access only to authenticated Recruiters (role=1)."""
    message = 'Only Recruiters can perform this action.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == CustomUser.Role.RECRUITER
        )