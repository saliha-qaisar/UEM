from __future__ import absolute_import, unicode_literals
import os
from celery import Celery
from django.conf import settings
from kombu import Queue

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "meem_facility_api.settings")

app = Celery("meem_facility_api")

app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.task_queues = (
    Queue("default", routing_key="task.#"),
    Queue("worker_assignment", routing_key="worker.assignment.#"),
    Queue("nightly", routing_key="nightly.#"),
    Queue("post_expiry_job_checkup", routing_key="post.expiry.job.checkup.#"),
    Queue("pre_expiry_job_checkup", routing_key="pre.expiry.job.checkup.#"),
    Queue("job_completion_refund", routing_key="job.completion.refund.#"),
    Queue("job_cancellation_refund", routing_key="job.cancellation.refund.#"),
)

app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)

app.conf.beat_scheduler = "django_celery_beat.schedulers.DatabaseScheduler"
app.conf.task_acks_late = True
app.conf.task_reject_on_worker_lost = True
app.conf.broker_transport_options = {"visibility_timeout": 3600}
app.conf.task_default_retry_delay = 60
app.conf.task_annotations = {"*": {"max_retries": 5}}
app.conf.enable_utc = False
app.conf.timezone = "Asia/Riyadh"
