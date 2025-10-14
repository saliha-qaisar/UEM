import csv
import io
import logging
from datetime import datetime

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.exceptions import ValidationError
from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.models import Payroll
from jobs.models import Media
from users.enums.payroll_status import PayrollStatus
from users.enums.payroll_type import PayrollType
from users.serializers.payroll_serializer import PayrollSerializer
from users.utils.payroll_utility import create_or_update_payroll_stats
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.permissions import IsAdminOrSuperAdmin
from users.pagination import CustomPagination

logger = logging.getLogger(__name__)


@require_module_access(Modules.PAYROLL)
class PayrollViewSet(viewsets.ModelViewSet):
    queryset = Payroll.objects.all().select_related("employee")
    serializer_class = PayrollSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
    pagination_class = CustomPagination

    @action(detail=False, methods=["get"], url_path="employee/list")
    def list_employee_payrolls(self, request):
        """
        List all employee payrolls with filtering and pagination.
        Query params: search, start_date, end_date
        """
        try:
            search = request.query_params.get("search")
            start_date = request.query_params.get("start_date")
            end_date = request.query_params.get("end_date")

            # Filter for employees only (exclude service providers)
            queryset = self.queryset.filter(employee__serviceprovider__isnull=True)

            if search:
                queryset = queryset.filter(employee__first_name__icontains=search)

            if start_date and end_date:
                queryset = queryset.filter(
                    calculation_date__range=[start_date, end_date]
                )

            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                paginated_response = self.get_paginated_response(serializer.data)

                if start_date and end_date:
                    total_payable = sum(
                        (p.net_salary or 0) + getattr(p, "bonus", 0) for p in queryset
                    )
                    total_paid = sum(
                        (p.net_salary or 0) + getattr(p, "bonus", 0)
                        for p in queryset
                        if p.status == PayrollStatus.PAID.value
                    )
                    total_unpaid = total_payable - total_paid

                    paginated_response.data.update(
                        {
                            "payroll_type": "Employee Payroll",
                            "start_date": start_date,
                            "end_date": end_date,
                            "total_records": queryset.count(),
                            "total_payable": round(total_payable, 2),
                            "total_paid": round(total_paid, 2),
                            "total_unpaid": round(total_unpaid, 2),
                        }
                    )

                return paginated_response

            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error in list_employee_payrolls: {e}")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["post"], url_path="employee/mark-paid")
    def mark_bulk_paid_employee(self, request):
        """
        Marks Paid Employee Payroll
        """
        payroll_ids = request.data.get("payroll_ids", [])
        user = request.user

        if not payroll_ids:
            return Response(
                {"details": "No payroll IDs provided."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                results = {"successful": [], "failed": [], "already_paid": []}
                payrolls = Payroll.objects.filter(
                    id__in=payroll_ids, employee__serviceprovider__isnull=True
                )

                if not payrolls.exists():
                    raise ValidationError(
                        "No employee payrolls found with the provided IDs"
                    )

                unique_dates = set()
                for payroll in payrolls:
                    try:
                        if payroll.status == PayrollStatus.PAID.value:
                            results["already_paid"].append(
                                PayrollSerializer(payroll).data
                            )
                            continue

                        payroll.status = PayrollStatus.PAID.value
                        payroll.save_with_user(user=user)
                        results["successful"].append(PayrollSerializer(payroll).data)
                        unique_dates.add(payroll.calculation_date)

                    except Exception as e:
                        logger.error(f"Payroll {payroll.id} failed: {e}")
                        results["failed"].append(
                            {"payroll_id": payroll.id, "error": str(e)}
                        )

                if results["successful"] and unique_dates:
                    for calc_date in unique_dates:
                        create_or_update_payroll_stats(
                            calc_date, PayrollType.Employee_Payroll.value
                        )

                return Response(results, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error in mark_bulk_paid_employee: {e}")
            return Response({"details": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="employee/export-csv")
    def export_employee_csv(self, request):
        """
        Generate and return a CSV file of employee payroll records.
        The file is uploaded to OSS and linked via Media.
        """
        try:
            payrolls = self.queryset.filter(employee__serviceprovider__isnull=True)
            serializer = PayrollSerializer(payrolls, many=True)

            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)
            writer.writerow(serializer.data[0].keys() if serializer.data else [])
            for row in serializer.data:
                writer.writerow(row.values())

            csv_content = csv_buffer.getvalue()
            csv_buffer.close()

            file_name = f"payroll_exports/employee_payroll_{datetime.now().strftime('%Y_%m_%d_%H%M%S')}.csv"
            saved_path = default_storage.save(
                file_name, ContentFile(csv_content.encode("utf-8"))
            )
            file_url = default_storage.url(saved_path)

            media = Media.objects.create(
                content_type=ContentType.objects.get_for_model(Payroll),
                object_id=0,
                media=saved_path,
                upload_by=request.user,
                media_type="csv",
                metadata={
                    "record_count": len(serializer.data),
                    "type": "employee_payroll",
                },
            )

            return Response({"file_url": file_url}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error generating employee payroll CSV: {e}")
            return Response({"details": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="service-provider/list")
    def list_service_provider_payrolls(self, request):
        """
        List all service provider payrolls with filtering and pagination.
        Query params: search, start_date, end_date
        """
        try:
            search = request.query_params.get("search")
            start_date = request.query_params.get("start_date")
            end_date = request.query_params.get("end_date")

            # Filter for service providers only
            queryset = self.queryset.filter(employee__serviceprovider__isnull=False)

            if search:
                queryset = queryset.filter(employee__first_name__icontains=search)

            if start_date and end_date:
                queryset = queryset.filter(
                    calculation_date__range=[start_date, end_date]
                )

            page = self.paginate_queryset(queryset)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                paginated_response = self.get_paginated_response(serializer.data)

                if start_date and end_date:
                    total_payable = sum(
                        (p.net_salary or 0) + getattr(p, "bonus", 0) for p in queryset
                    )
                    total_paid = sum(
                        (p.net_salary or 0) + getattr(p, "bonus", 0)
                        for p in queryset
                        if p.status == PayrollStatus.PAID.value
                    )
                    total_unpaid = total_payable - total_paid

                    paginated_response.data.update(
                        {
                            "payroll_type": "Service Provider Payroll",
                            "start_date": start_date,
                            "end_date": end_date,
                            "total_records": queryset.count(),
                            "total_payable": round(total_payable, 2),
                            "total_paid": round(total_paid, 2),
                            "total_unpaid": round(total_unpaid, 2),
                        }
                    )

                return paginated_response

            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error in list_service_provider_payrolls: {e}")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["post"], url_path="service-provider/mark-paid")
    def mark_bulk_paid_service_provider(self, request):
        """
        Marks Paid Service Provider Payroll
        """
        payroll_ids = request.data.get("payroll_ids", [])
        user = request.user

        if not payroll_ids:
            return Response(
                {"details": "No payroll IDs provided."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                results = {"successful": [], "failed": [], "already_paid": []}
                payrolls = Payroll.objects.filter(
                    id__in=payroll_ids, employee__serviceprovider__isnull=False
                )

                if not payrolls.exists():
                    raise ValidationError(
                        "No service provider payrolls found with the provided IDs"
                    )

                unique_dates = set()
                for payroll in payrolls:
                    try:
                        if payroll.status == PayrollStatus.PAID.value:
                            results["already_paid"].append(
                                PayrollSerializer(payroll).data
                            )
                            continue

                        payroll.status = PayrollStatus.PAID.value
                        payroll.save_with_user(user=user)
                        results["successful"].append(PayrollSerializer(payroll).data)
                        unique_dates.add(payroll.calculation_date)

                    except Exception as e:
                        logger.error(f"Payroll {payroll.id} failed: {e}")
                        results["failed"].append(
                            {"payroll_id": payroll.id, "error": str(e)}
                        )

                if results["successful"] and unique_dates:
                    for calc_date in unique_dates:
                        create_or_update_payroll_stats(
                            calc_date, PayrollType.Service_Provider_Payroll.value
                        )

                return Response(results, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error in mark_bulk_paid_service_provider: {e}")
            return Response({"details": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="service-provider/export-csv")
    def export_service_provider_csv(self, request):
        """
        Generate and return a CSV file of service provider payroll records.
        The file is uploaded to OSS and linked via Media.
        """
        try:
            payrolls = self.queryset.filter(employee__serviceprovider__isnull=False)
            serializer = PayrollSerializer(payrolls, many=True)

            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)
            writer.writerow(serializer.data[0].keys() if serializer.data else [])
            for row in serializer.data:
                writer.writerow(row.values())

            csv_content = csv_buffer.getvalue()
            csv_buffer.close()

            file_name = f"payroll_exports/service_provider_payroll_{datetime.now().strftime('%Y_%m_%d_%H%M%S')}.csv"
            saved_path = default_storage.save(
                file_name, ContentFile(csv_content.encode("utf-8"))
            )
            file_url = default_storage.url(saved_path)

            media = Media.objects.create(
                content_type=ContentType.objects.get_for_model(Payroll),
                object_id=0,
                media=saved_path,
                upload_by=request.user,
                media_type="csv",
                metadata={
                    "record_count": len(serializer.data),
                    "type": "service_provider_payroll",
                },
            )

            return Response({"file_url": file_url}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Error generating service provider payroll CSV: {e}")
            return Response({"details": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["get"], url_path="payment-slip")
    def get_details_for_slip(self, request, pk=None):

        try:
            payroll = self.get_object()
            serializer = PayrollSerializer(payroll)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Payroll.DoesNotExist:
            return Response(
                {"error": "Payroll not found"}, status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            logger.error(f"Error in get_payroll_details: {e}")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
