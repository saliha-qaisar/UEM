from functools import wraps
from django.http import JsonResponse
from django.core.exceptions import PermissionDenied
from django.utils.decorators import method_decorator
from rest_framework import status as Status
from rest_framework.response import Response
from users.permissions import get_user_permissions, has_module_access


from rest_framework.permissions import BasePermission
from rest_framework.response import Response


import logging

logger = logging.getLogger(__name__)


class ModuleAccessPermission(BasePermission):
    """
    Simple checkpoint for module-based access control
    Works with your existing has_module_access function
    """

    def has_permission(self, request, view):
        """
        Check if user has permission to access the required module
        """
        try:

            if not request.user or not request.user.is_authenticated:
                return False
            skip_actions = getattr(view, "skip_module_access_actions", [])

            if view.action in skip_actions:
                return True

            required_module = getattr(
                view, "required_module", []
            )  #### Module that is required to access this ViewSets

            action_required_modules = getattr(
                view, "action_required_modules", {}
            )  ### Module Override for a specific action

            if view.action in action_required_modules:

                required_modules = action_required_modules[view.action]
            elif required_module:

                required_modules = required_module
            else:

                required_modules = []

            has_access = has_module_access(request.user, required_modules)

            if not has_access:
                logger.warning(
                    f"Access denied: User {request.user.id} tried to access not allowed modules. "
                )

            return has_access

        except Exception as e:
            logger.error(f"Error in module permission check: {str(e)}")
            return False

    def get_message(self):
        return "You don't have permission to access this module-----"


def require_module_access(module):
    """
    Decorator to easily add module requirements to views
    """

    def decorator(view_class):
        view_class.required_module = module

        if hasattr(view_class, "permission_classes"):

            permission_classes = list(view_class.permission_classes)
            if ModuleAccessPermission not in permission_classes:
                permission_classes.append(ModuleAccessPermission)
            view_class.permission_classes = permission_classes
        else:
            view_class.permission_classes = [ModuleAccessPermission]

        return view_class

    return decorator


def require_designation(*allowed_designations):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(self, request, *args, **kwargs):
            if hasattr(request.user, "coordinator"):
                user_designation = request.user.coordinator.designation.name
                if user_designation not in [d.value for d in allowed_designations]:
                    raise PermissionDenied("Insufficient permissions")
            return view_func(self, request, *args, **kwargs)

        return wrapper

    return decorator
