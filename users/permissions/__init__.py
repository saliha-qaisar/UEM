from .address_permission import AddressPermission
from .availed_leave_permissions import IsAdminOrWorkerHimself
from .client_permission import IsClientActive
from .coordinator_permissions import (
    CanCreateOrViewAllCoordinator,
    CanUpdateOrDeleteCoordinator,
    CanViewOffboardedCoordinator,
    IsCoordinatorActive,
)
from .employee_permissions import (
    CanCreateOrViewAllEmployee,
    CanUpdateOrDeleteEmployee,
    CanViewOffboardedEmployee,
    IsEmployeeActive,
)
from .is_admin_or_super_admin import IsAdminOrSuperAdmin
from .service_provider_permissions import (
    CanCreateOrViewAllServiceprovider,
    CanUpdateOrDeleteServiceprovider,
    CanViewOffboardedServiceprovider,
    IsserviceProviderActive,
)
from .user_permission import CustomUserPermission
from .vendor_permission import VendorPermission
from .availed_leave_permissions import IsAdminOrWorkerHimself
from .address_permission import AddressPermission
from .client_permission import IsClientActive
from .is_employee import IsEmployee
