from .user_permission import CustomUserPermission
from .is_admin_or_super_admin import IsAdminOrSuperAdmin
from .employee_permissions import (
    IsEmployeeActive,
    CanCreateorViewAllEmployee,
    CanUpdateOrDeleteEmployee,
    CanViewOffboardedEmployee,
)
from .coordinator_permissions import (
    IsCoordinatorActive,
    CanCreateorViewAllCoordinator,
    CanUpdateOrDeleteCoordinator,
    CanViewOffboardedCoordinator,
)
