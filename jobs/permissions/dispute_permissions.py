from rest_framework.permissions import BasePermission

from users.decorators.module_access_decorators import ModuleAccessPermission
from users.enums import UserTypes


class CanFetchDispute(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                return ModuleAccessPermission().has_permission(request, view)
            if request.user._get_user_type() in [
                UserTypes.CLIENT,
            ]:
                return True

        return False

    def has_object_permission(self, request, view, obj):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                return ModuleAccessPermission().has_permission(request, view)
            if request.user._get_user_type() in [
                UserTypes.CLIENT,
            ]:
                return obj.job.client.id == request.user.id

        return False


class CanCreateDispute(BasePermission):
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            if hasattr(request.user, "coordinator"):
                return ModuleAccessPermission().has_permission(request, view)

            if request.user._get_user_type() in [
                UserTypes.CLIENT,
            ]:
                job_id = request.data.get("job", None)

                if job_id is None:
                    return False

                from jobs.models import Job

                try:
                    job = Job.objects.get(id=job_id)
                except Job.DoesNotExist:
                    return False

                return job.client.id == request.user.id

        return False
