from rest_framework.permissions import BasePermission
from users.enums import UserTypes, UserStatus

class IsAdminOrCoordinatorOrActiveClient(BasePermission):
    
    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            user_type = request.user._get_user_type()
            
            if user_type in [UserTypes.ADMIN, UserTypes.COORDINATOR]:
                return True
            
            return (
                user_type == UserTypes.CLIENT
                and request.user.status == UserStatus.ACTIVE
            )
        return False