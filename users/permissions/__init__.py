from .user_permission import (
    CustomUserPermission,
    get_user_permissions,
    has_module_access,
)
from .is_admin_or_super_admin import IsAdminOrSuperAdmin
from .is_client import IsClient
from .is_admin_or_super_admin_or_client import IsAdminOrCoordinatorOrActiveClient
from .employee_permissions import (
    IsEmployeeActive,
    CanCreateOrViewAllEmployee,
    CanUpdateOrDeleteEmployee,
    CanViewOffboardedEmployee,
    CanUpdateNumberOfEmployee,
)
from .coordinator_permissions import (
    IsCoordinatorActive,
    CanCreateOrViewAllCoordinator,
    CanUpdateOrDeleteCoordinator,
    CanViewOffboardedCoordinator,
)
from .service_provider_permissions import (
    IsserviceProviderActive,
    CanCreateOrViewAllServiceprovider,
    CanUpdateOrDeleteServiceprovider,
    CanUpdateNumberOfServiceprovider,
)

from .vendor_permission import VendorPermission
from .availed_leave_permissions import IsAdminOrWorkerHimself
from .address_permission import AddressPermission, IsUserAddress
from .client_permission import IsClientActive, CanUpdateInfoOfClient
from .is_employee import IsEmployee
