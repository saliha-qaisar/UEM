from celery import shared_task
from django.utils.timezone import now
from django.db import transaction
from jobs.enums import PaymentStatus
from jobs.models import ContractPayment
from inventories.utils.status_history_util import log_status_change
from notifications.utils import (
    push_notification_to_coordinators,
    push_notification_to_user,
    push_real_time_notification_to_user,
)


@shared_task(queue="default", routing_key="task.update_payment_statuses")
def update_contract_payment_statuses():
    """
    Periodic task that updates ContractPayment statuses based on
    start_date, due_date, and current status.
    """

    today = now().date()
    updated = []

    with transaction.atomic():
        for cp in ContractPayment.objects.select_for_update().all():
            old_status = cp.status
            new_status = None
            notify_title = None
            notify_message = None

            # INITIAL -> ACTIVE
            if cp.status == PaymentStatus.INITIAL.value and today >= cp.start_date:
                new_status = PaymentStatus.ACTIVE.value
                notify_title = "Payment Activated"
                notify_message = f"Payment {cp.id} is now active."

            # ACTIVE -> PENDING
            elif cp.status == PaymentStatus.ACTIVE.value and today >= cp.due_date:
                new_status = PaymentStatus.PENDING.value
                notify_title = "Payment Pending"
                notify_message = f"Payment {cp.id} is pending. Due date has passed."

            # PENDING -> UNPAID
            elif cp.status == PaymentStatus.PENDING.value and today > cp.due_date:
                new_status = PaymentStatus.UNPAID.value
                notify_title = "Payment Overdue"
                notify_message = f"Payment {cp.id} is overdue."

            # Paid stays Paid → no action
            if new_status and new_status != old_status:
                cp.status = new_status
                cp.save(update_fields=["status"])
                log_status_change(cp, new_status, user=None) 
                updated.append((cp.id, old_status, new_status))

                if notify_title and notify_message:
                    transaction.on_commit(
                        lambda cp=cp, notify_title=notify_title, notify_message=notify_message: (
                            push_notification_to_coordinators(
                                title=notify_title,
                                message=notify_message,
                                type="PAYMENT_STATUS_UPDATE",
                                data_id=cp.id,
                            ),
                        )
                    )

    return updated
