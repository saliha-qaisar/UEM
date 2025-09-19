import datetime
import json
from datetime import date, datetime

from django.db import transaction
from django.http import QueryDict
from django.contrib.contenttypes.models import ContentType
from django_filters.rest_framework import DjangoFilterBackend

from urllib.parse import urlencode

from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from rest_framework.filters import SearchFilter
from rest_framework.exceptions import PermissionDenied


from jobs.enums.media_type import MediaType
from jobs.utils.media_utility import upload_media
from notifications.utils.push_notification_utils import push_notification_to_user
from notifications.utils.push_real_time_notifications_utils import (
    push_real_time_notification_to_user,
)
from notifications.utils.silent_notification_utils import (
    send_silent_notification_to_user,
)
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.enums import LeavesTypesStatus, AvailedLeavesStatus
from users.enums.user_actions import GeneralActions
from users.models import AvailedLeave, AssignedLeave, LeaveType
from users.models.employee import Employee
from users.permissions.user_permission import Modules
from users.serializers import AvailedLeaveSerializer
from users.permissions import IsAdminOrWorkerHimself, IsAdminOrSuperAdmin
from users.utils import (
    format_serializer_errors,
    clean_error_message,
    check_date_overlap,
)
from users.utils.availed_leave_utils import check_leaves_overlap
from users.pagination import CustomPagination
from users.filter_sets import AvailedLeaveFilter


from jobs.models import Media, JobEmployee
from jobs.utils import (
    remove_employee_from_slots_on_date,
    get_employee_jobs_in_date_range,
)
from jobs.filter_sets import JobFilter
from jobs.enums import EmployeeJobStatus, JobStatus, CancellationReason
from users.utils.user_utility import get_user_from_token, save_media_for_employee


@require_module_access(Modules.LEAVES)
class AvailedLeaveViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = AvailedLeave.objects.all()
    serializer_class = AvailedLeaveSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = AvailedLeaveFilter
    pagination_class = CustomPagination

    def get_permissions(self):
        if self.action in ["create", "get_availed_leaves_of_employee"]:
            self.permission_classes = [IsAdminOrWorkerHimself]

        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    request_data = request.POST.copy()

                    media_urls = request.data.getlist("media_urls", None)
                    if len(media_urls) > 3:
                        raise Exception("You cannot upload more than 3 files")

                    start_date = request_data.get("start_date", None)
                    end_date = request_data.get("end_date", None)

                    if start_date:
                        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                    if end_date:
                        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

                    if not end_date:
                        end_date = start_date
                        request_data["end_date"] = end_date
                    if start_date > end_date:
                        raise Exception("Start date should be less than end date")
                    if start_date < date.today() or end_date < date.today():
                        raise Exception("Cannot Apply leaves in past")

                    is_overlap = check_date_overlap(start_date, end_date)
                    is_leave_overlap = check_leaves_overlap(start_date, end_date)
                    user = get_user_from_token(request)
                    leave_type = LeaveType.objects.filter(
                        id=int(request_data["leave_type"])
                    ).first()

                    if is_overlap:
                        raise Exception("You cannot apply leave on Public Holiday")

                    if is_leave_overlap:
                        if start_date == end_date:
                            raise Exception(
                                f"You already have an applied/approved {leave_type.type} leave on {start_date}."
                            )
                        else:
                            raise Exception(
                                f"You already have an applied/approved {leave_type.type} leave between {start_date} and {end_date}."
                            )

                    leave_type = LeaveType.objects.filter(
                        id=int(request_data["leave_type"])
                    ).first()

                    request_data.pop("leave_type")

                    assigned_leaves = AssignedLeave.objects.filter(
                        leave_type=leave_type,
                        employee=request.user,
                        year=start_date.year,
                    ).first()

                    if not assigned_leaves:
                        raise Exception(
                            "You are not alloted this leave type,Please contact Coordinator"
                        )
                    reason = request_data.get("reason", None)
                    leave = {
                        "assigned_leave": assigned_leaves.id,
                        "employee": request.user.id,
                        "start_date": start_date,
                        "end_date": end_date,
                    }

                    if reason:
                        leave["reason"] = reason

                    serializer = self.get_serializer(data=leave)
                    if serializer.is_valid(raise_exception=True):
                        instance = serializer.save()
                        if media_urls:
                            upload_media(
                                media_urls=media_urls,
                                object=instance,
                                user=user,
                                media_type=MediaType.DEFAULT.value,
                            )

                        return Response(
                            {
                                "details": "Leave Availed Successfully",
                                "data": serializer.data,
                            },
                            status=status.HTTP_201_CREATED,
                        )
                    raise Exception(
                        {"error": format_serializer_errors(serializer=serializer)},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": err_message},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": err_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"], url_path="get-availed-leaves-of-employee")
    def get_availed_leaves_of_employee(self, request, *args, **kwargs):
        try:
            employee_id = request.query_params.get("employee_id", None)
            status_param = request.query_params.get("status", None)
            if not employee_id:
                raise ValueError("employee_id is required")
            employee = Employee.objects.get(id=employee_id)

            availed_leaves = AvailedLeave.objects.filter(
                assigned_leave__employee=employee
            )
            if status_param:
                filterset = AvailedLeaveFilter(
                    request.query_params, queryset=availed_leaves, request=request
                )
                if filterset.is_valid():
                    availed_leaves = filterset.qs
                else:
                    raise Exception("Invalid query params")
            page = self.paginate_queryset(availed_leaves)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(availed_leaves, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False, methods=["get"], url_path="get_pending_leaves_for_coordinator"
    )
    def get_pending_leaves_for_coordinator(self, request, *args, **kwargs):
        try:

            availed_leaves = AvailedLeave.objects.filter(
                status=AvailedLeavesStatus.PENDING.value
            )
            page = self.paginate_queryset(availed_leaves)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = self.get_serializer(availed_leaves, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["patch"], url_path="approve-or-reject-leave")
    def approve_or_reject_leave(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                try:
                    leave = self.get_object()
                    status_value = request.data.get("status", None)
                    if not status_value:
                        raise Exception("Status is required.")

                    serializer = self.get_serializer(
                        leave,
                        data={"status": status_value, "approved_by": request.user.id},
                        partial=True,
                    )

                    if serializer.is_valid(raise_exception=True):
                        serializer.save()
                        title = "Leave Request Rejected"
                        message = f"Your leave request for {leave.formatted_dates()} has been rejected"
                        if status_value == AvailedLeavesStatus.APPROVED.value:

                            assigned_leave = AssignedLeave.objects.filter(
                                id=leave.assigned_leave.id
                            ).first()
                            leave_days = (leave.end_date - leave.start_date).days + 1
                            assigned_leave.utilized_count = (
                                assigned_leave.utilized_count + leave_days
                            )
                            if (
                                assigned_leave.leave_type.count
                                - assigned_leave.utilized_count
                                < 0
                            ):
                                assigned_leave.utilized_count = (
                                    assigned_leave.leave_type.count
                                    - assigned_leave.utilized_count
                                )
                            assigned_leave.save()

                            remove_employee_from_slots_on_date.delay(
                                employee_id=leave.assigned_leave.employee.id,
                                start_date=leave.start_date,
                                end_date=leave.end_date,
                            )
                            filterset_data = {
                                "employee_id": str(leave.assigned_leave.employee.id),
                                "date_range": json.dumps(
                                    {
                                        "start_date": leave.start_date.strftime(
                                            "%Y-%m-%d"
                                        ),
                                        "end_date": leave.end_date.strftime("%Y-%m-%d"),
                                    }
                                ),
                            }
                            query_string = urlencode(filterset_data)
                            query_dict = QueryDict(query_string, mutable=True)
                            jobs = get_employee_jobs_in_date_range(
                                employee_id=leave.assigned_leave.employee.id,
                                date_range={
                                    "start_date": leave.start_date,
                                    "end_date": leave.end_date,
                                },
                                filterset_class=JobFilter,
                                filterset_data=query_dict,
                            )
                            for job in jobs:
                                job_employee = JobEmployee.objects.filter(
                                    employee=leave.assigned_leave.employee,
                                    job=job,
                                ).first()
                                job_employee.status = EmployeeJobStatus.CANCELLED.value
                                job_employee.cancellation_reason = (
                                    CancellationReason.NO_SHOW.value
                                )
                                job_employee.save()
                                job.status = JobStatus.ESCALATED_TO_COORDINATOR.value
                                job.save()
                            title = "Leave Request Accepted"
                            message = f"Your leave request for {leave.formatted_dates()} has been accepted"
                        payload = {
                            "data_id": str(leave.id),
                            "type": "leave_update",
                            "worker_id": str(leave.assigned_leave.employee.id),
                        }

                        transaction.on_commit(
                            lambda: (
                                push_notification_to_user(
                                    user=leave.assigned_leave.employee,
                                    title=title,
                                    message=message,
                                    type="leave_update",
                                    data_id=str(leave.id),
                                ),
                                send_silent_notification_to_user(
                                    user=leave.assigned_leave.employee,
                                    data_payload=payload,
                                ),
                                push_real_time_notification_to_user(
                                    user=leave.assigned_leave.employee,
                                    title=title,
                                    body=message,
                                    type="leave_update",
                                    data_id=str(leave.id),
                                ),
                            )
                        )
                        leave.refresh_from_db()
                        refreshed_serializer = self.get_serializer(leave)

                        return Response(
                            {
                                "details": "Leave Updated Successfully.",
                                "data": refreshed_serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    raise Exception(
                        {"error": format_serializer_errors(serializer=serializer)},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
