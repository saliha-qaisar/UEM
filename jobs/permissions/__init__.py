from .job_permissions import (
    IsAdminOrCoordinatorOrClientItself,
    CanViewOrFilterClientJobs,
    CanViewEmployeeJobs,
    CanUpdateJobStatus,
    CanUpdateFeedback,
)
from .job_adds_on_permission import IsAdminOrWorkerHimself
