from django.core.management.base import BaseCommand
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from jobs.models import Job
from datetime import timedelta
from django.utils import timezone


class Command(BaseCommand):
    help = "Send dummy job requests to employees via WebSocket"

    def handle(self, *args, **kwargs):

        employee_ids = [4, 5]

        try:
            job = Job.objects.get(id=1)
        except Job.DoesNotExist:
            self.stdout.write(self.style.ERROR("Job with id=1 does not exist!"))
            return

        channel_layer = get_channel_layer()

        for emp_id in employee_ids:
            expires_at = timezone.now() + timedelta(minutes=0.1)
            async_to_sync(channel_layer.group_send)(
                f"employee_{emp_id}",
                {
                    "type": "send_job_request",
                    "title": "Job Request",
                    "message": f"{job.client.first_name} requested {job.segregation_type.category.name} job.",
                    "expires_at": expires_at.isoformat(),
                    "job_id": job.id,
                },
            )
            self.stdout.write(
                self.style.SUCCESS(f"Sent job {job.id} to employee {emp_id}")
            )
