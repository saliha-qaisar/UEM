from rest_framework import viewsets
from jobs.models import Refund, RefundItem
from inventories.models import InventoryRequest
from jobs.serializers import (
    RefundSerializer,
    RefundItemSerializer,
    RefundItemInstanceSerializer,
)
from jobs.utils import (
    validate_request_keys,
    get_job_or_404,
    validate_refund_payload_structure,
    parse_nested_querydict,
)
from jobs.enums import JobStatus, RefundReason, RefundItemType, RefundStatus
from users.authentications import UserLoggedInAuthentication
from django.db import transaction
from users.utils import (
    get_user_from_token,
    format_serializer_errors,
    clean_error_message,
)
from rest_framework.exceptions import ValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated


class RefundViewSet(viewsets.ModelViewSet):
    queryset = Refund.objects.all()
    serializer_class = RefundSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        try:
            request_data = request.POST.copy()
            data = parse_nested_querydict(request_data)
            print(data)
            validate_refund_payload_structure(data)
            user = get_user_from_token(request)
            print(user)

            with transaction.atomic():
                try:
                    reason = data["reason"]
                    description = data.get("description", None)
                    job = get_job_or_404(data["job"])

                    if job.status not in [
                        JobStatus.COMPLETED.value,
                        JobStatus.CANCELLED.value,
                        JobStatus.DISPUTED.value,
                    ]:
                        raise Exception(
                            "Refund can only be created against a Job that is Completed, Disputed, or Cancelled."
                        )
                    if reason == RefundReason.OTHER.value:
                        if not description or not description.strip():
                            raise Exception(
                                "Refund Creation: You must provide description if the selected refund reason is Other."
                            )

                    refund_data = {
                        "job": int(data["job"]),
                        "reason": reason,
                        "description": description,
                        "type": data["type"],
                        "initiated_by": user,
                    }
                    print("request", request.user)
                    serializer = RefundSerializer(
                        data=refund_data, context=self.get_serializer_context()
                    )

                    if serializer.is_valid():
                        print("valid")
                        refund = serializer.save()
                        print("saved")
                    else:
                        raise ValidationError(
                            f"Refund Creation: {format_serializer_errors(serializer=serializer)}"
                        )

                    print("yes")
                    service_data = data.get("service", None)
                    if service_data:
                        if (
                            service_data["refund_amount"]
                            > service_data["original_amount"]
                        ):
                            raise Exception(
                                "Service Refund Creation: Refund amount cannot exceed the original amount."
                            )

                        service_data["type"] = RefundItemType.SERVICE.value
                        service_data["refund"] = refund.id
                        serializer = RefundItemSerializer(data=service_data)
                        if serializer.is_valid():
                            serializer.save()
                        else:
                            raise ValidationError(
                                f"Service Refund Creation: {format_serializer_errors(serializer=serializer)}"
                            )

                    additional_hours = data.get("additional_hours", None)
                    print(additional_hours)
                    if additional_hours:
                        if (
                            additional_hours["refund_amount"]
                            > additional_hours["original_amount"]
                        ):
                            raise Exception(
                                "Additional Hours Refund Creation: Refund amount cannot exceed the original amount."
                            )

                        additional_hours["type"] = RefundItemType.ADDITIONAL_HOURS.value
                        additional_hours["refund"] = refund.id
                        serializer = RefundItemSerializer(data=additional_hours)
                        if serializer.is_valid():
                            serializer.save()
                        else:
                            raise ValidationError(
                                f"Additional Hours Refund Creation: {format_serializer_errors(serializer=serializer)}"
                            )

                    additional_services = data.get("additional_services", None)
                    if additional_services:
                        if (
                            additional_services["refund_amount"]
                            > additional_services["original_amount"]
                        ):
                            raise Exception(
                                "Additional Services Refund Creation: Refund amount cannot exceed the original amount."
                            )

                        additional_services["type"] = (
                            RefundItemType.ADDITIONAL_SERVICE.value
                        )
                        additional_services["refund"] = refund.id
                        serializer = RefundItemSerializer(data=additional_services)
                        if serializer.is_valid():
                            serializer.save()
                        else:
                            raise ValidationError(
                                f"Additional Services Refund Creation: {format_serializer_errors(serializer=serializer)}"
                            )

                    inventory_items = data.get("inventory_items", None)
                    if inventory_items:
                        for idx, item in enumerate(inventory_items, start=1):

                            if item["refund_amount"] > item["original_amount"]:
                                raise ValidationError(
                                    f"Inventory Item {idx} Refund Creation: Refund amount cannot exceed the original amount."
                                )

                            ir = item.pop("inventory_request")
                            try:
                                inventory_request = InventoryRequest.objects.get(id=ir)
                            except Exception as e:
                                raise ValidationError(
                                    f"Inventory Item {idx} Refund Creation: {str(e)}"
                                )

                            charge_id = item["charge_id"]
                            ir_ri, created = RefundItem.objects.get_or_create(
                                inventory_request=inventory_request,
                                refund=refund,
                                charge_id=charge_id,
                                type=RefundItemType.INVENTORY.value,
                            )
                            item["refund_item"] = ir_ri.id
                            serializer = RefundItemInstanceSerializer(data=item)
                            if serializer.is_valid():
                                serializer.save()
                            else:
                                raise ValidationError(
                                    f"Inventory Item {idx} Refund Creation: {format_serializer_errors(serializer=serializer)}"
                                )

                    return Response(status=status.HTTP_200_OK)

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))

                    return Response(
                        {"errors": f"{e}"}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    def partial_update(self, request, *args, **kwargs):
        try:
            refund = self.get_object()
            if refund.status in [
                RefundStatus.FAILED.value,
                RefundStatus.PROCESSED.value,
            ]:
                raise Exception(
                    f"This refund is already set to {refund.status} and can be changed by a Finance Manager."
                )

            validate_request_keys(
                request_data=request.data,
                required_keys=["status"],
            )

            refund_status = data["status"]
            if refund_status in [
                RefundStatus.FAILED.value,
                RefundStatus.PROCESSED.value,
            ]:
                raise Exception(
                    f"Refund can be set to {refund_status} by a Finance Manager only."
                )

            user = get_user_from_token(request)

            with transaction.atomic():
                try:
                    serializer = RefundSerializer(
                        refund, data=request.data, partial=True
                    )

                    if serializer.is_valid():
                        serializer.save()
                    else:
                        raise ValidationError(
                            format_serializer_errors(serializer=serializer)
                        )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))

                    return Response(
                        {"errors": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )
