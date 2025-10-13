from celery import shared_task
from celery.utils.log import get_task_logger
from django.utils.timezone import now
from datetime import timedelta

from django.db import transaction

from users.utils import clean_error_message

from notifications.utils import push_notification_to_coordinators

logger = get_task_logger(__name__)


@shared_task(
    bind=True,
    queue="nightly",
    routing_key="nightly.update_contract_installment_statuses",
)
def update_contract_installment_statuses(self):
    """
    Periodic task that runs daily to update contract installment statuses
    based on start and due dates.
    """

    try:
        from users.models import ContractInstallment
        from users.enums import ContractInstallmentStatus

        today = now().date()
        logger.info(f"update_contract_installment_statuses: Starting task on {today}.")

        updated_count = 0
        installments = ContractInstallment.objects.all()

        for installment in installments:
            if installment.status != ContractInstallmentStatus.PAID.value:
                pending_start = installment.due_date - timedelta(days=6)

                if today < installment.start_date:
                    new_status = ContractInstallmentStatus.INITIAL.value

                elif today >= installment.start_date and today < pending_start:
                    new_status = ContractInstallmentStatus.ACTIVE.value

                elif today >= pending_start and today <= installment.due_date:
                    new_status = ContractInstallmentStatus.PENDING.value

                elif today > installment.due_date:
                    new_status = ContractInstallmentStatus.UNPAID.value
                else:
                    continue

                if installment.status != new_status:
                    with transaction.atomic():
                        old_status = installment.status
                        installment.status = new_status
                        installment.save_with_user(user=None, update_fields=["status"])
                        updated_count += 1
                        logger.info(
                            f"update_contract_installment_statuses: Updated installment {installment.id} status from {old_status} to {new_status}."
                        )

                        def notify():
                            if new_status == ContractInstallmentStatus.PENDING.value:
                                push_notification_to_coordinators(
                                    title="Payment Pending",
                                    message=f"Installment {installment.id} is pending payment for contract {installment.contract.id}.",
                                    type="PAYMENT_PENDING",
                                    data_id=installment.contract.id,
                                )

                            elif new_status == ContractInstallmentStatus.UNPAID.value:
                                push_notification_to_coordinators(
                                    title="Payment Overdue",
                                    message=f"Installment {installment.id} is overdue for contract {installment.contract.id}.",
                                    type="PAYMENT_OVERDUE",
                                    data_id=installment.contract.id,
                                )

                        transaction.on_commit(notify)

        logger.info(
            f"update_contract_installment_statuses: Task finished - {updated_count} installments updated on {today}."
        )
        return f"update_contract_installment_statuses: Task finished - {updated_count} installments updated on {today}."

    except Exception as e:
        err_message = clean_error_message(str(e))
        logger.exception(
            f"update_contract_installment_statuses: Error - {err_message}."
        )
        self.retry(exc=e, countdown=60)
        return f"update_contract_installment_statuses: Error - {err_message}."
