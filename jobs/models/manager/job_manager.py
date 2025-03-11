from django.db import models


class JobManager(models.Manager):

    def get_upcoming_jobs_of_employee(self, employee):
        from jobs.enums import JobStatus

        jobs = self.filter(
            employees=employee,
            status__in=[
                JobStatus.EMPLOYEE_ACCEPTED.value,
                JobStatus.ESCALATED_TO_COORDINATOR.value,
            ],
        )
        return jobs
