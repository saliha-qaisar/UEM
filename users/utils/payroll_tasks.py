from celery import shared_task
from datetime import date
from django.utils import timezone
from rest_framework import serializers
from users.constants import PAYROLL_EXECUTION_DATE
from users.enums import EmployeePaymentType
from users.models import Employee, ServiceProvider, Payroll
from users.utils.payroll_utility import (
    calculate_payroll,
    create_or_update_payroll_stats,
)
from users.enums.payroll_type import PayrollType
from users.serializers.payroll_serializer import PayrollSerializer


@shared_task
def calculate_monthly_payroll_for_all():
    """
    Calculates payroll for all active employees and service providers.
    """
    today = timezone.now().date()
    calculation_date = date(today.year, today.month, PAYROLL_EXECUTION_DATE)

    results = {
        "calculation_date": calculation_date.strftime("%Y-%m-%d"),
        "employees_processed": 0,
        "service_providers_processed": 0,
        "errors": [],
        "created_payrolls": [],
        "skipped_payrolls": [],
        "payroll_stats_created": False,
    }

    employees = Employee.objects.filter(status__iexact="Active").exclude(
        id__in=ServiceProvider.objects.values_list("employee_ptr_id", flat=True)
    )

    for employee in employees:
        try:
            payroll = process_single_payroll(employee, calculation_date)
            results["employees_processed"] += 1

            serializer = PayrollSerializer(payroll)
            if payroll.created:
                results["created_payrolls"].append(serializer.data)
            else:
                results["skipped_payrolls"].append(
                    {
                        "type": "Employee",
                        "id": employee.id,
                        "name": employee.get_full_name(),
                        "reason": "Payroll already exists",
                    }
                )

        except Exception as e:
            results["errors"].append(
                f"Employee {employee.id} ({employee.get_full_name()}): {str(e)}"
            )

    # Process service providers
    service_providers = ServiceProvider.objects.filter(status="Active")
    for sp in service_providers:
        try:
            payroll = process_single_payroll(sp, calculation_date)
            results["service_providers_processed"] += 1

            serializer = PayrollSerializer(payroll)
            if payroll.created:
                results["created_payrolls"].append(serializer.data)
            else:
                results["skipped_payrolls"].append(
                    {
                        "type": "ServiceProvider",
                        "id": sp.id,
                        "name": sp.get_full_name(),
                        "reason": "Payroll already exists",
                    }
                )

        except Exception as e:
            results["errors"].append(
                f"ServiceProvider {sp.id} ({sp.get_full_name()}): {str(e)}"
            )

    try:
        if results["employees_processed"] > 0:
            create_or_update_payroll_stats(
                calculation_date, PayrollType.Employee_Payroll.value
            )
        if results["service_providers_processed"] > 0:
            create_or_update_payroll_stats(
                calculation_date, PayrollType.Service_Provider_Payroll.value
            )
        results["payroll_stats_created"] = True
    except Exception as e:
        results["errors"].append(f"Error creating PayrollStats: {str(e)}")

    return results


def process_single_payroll(employee, calculation_date, bonus=0.0):
    """
    Process payroll for a single employee/service provider using serializer-first convention.
    """
    try:

        payroll_result = calculate_payroll(employee, calculation_date, bonus)

        if employee.payment_type != EmployeePaymentType.MONTHLY.value:
            job_details = payroll_result.get("job_details", {})
            jobs = job_details.get("jobs", [])

            if len(jobs) == 0:
                return None

        if isinstance(employee, ServiceProvider):
            payroll_type = PayrollType.Service_Provider_Payroll.value

            service_provider_details = {
                "company_name": employee.company_name,
                "company_registration_number": employee.company_registration_number,
                "vat_number": employee.vat_number,
                "iban_number": employee.iban_number,
                "address": employee.address,
                "workload_limit": employee.workload_limit,
            }
            job_details = payroll_result["job_details"]
            job_details["service_provider_details"] = service_provider_details

            payroll_data = {
                "employee": employee.id,
                "employee_details": employee,
                "payroll_type": payroll_type,
                "calculation_date": calculation_date,
                "bonus": payroll_result["bonus"],
                "deduction": payroll_result["deduction"],
                "gross_salary": payroll_result["gross_salary"],
                "net_salary": payroll_result["net_salary"],
                "labour_count": payroll_result["labour_count"],
                "job_details": payroll_result["job_details"],
                "status": "UNPAID",
            }
        else:
            payroll_type = PayrollType.Employee_Payroll.value

            payroll_data = {
                "employee": employee.id,
                "employee_details": employee,
                "payroll_type": payroll_type,
                "calculation_date": calculation_date,
                "bonus": payroll_result["bonus"],
                "deduction": payroll_result["deduction"],
                "gross_salary": payroll_result["gross_salary"],
                "net_salary": payroll_result["net_salary"],
                "labour_count": payroll_result["labour_count"],
                "job_details": payroll_result["job_details"],
                "status": "UNPAID",
            }

        serializer = PayrollSerializer(data=payroll_data)

        try:
            serializer.is_valid(raise_exception=True)
            payroll = serializer.save()
            payroll.created = True
            return payroll

        except serializers.ValidationError:
            payroll = Payroll.objects.get(
                employee=employee, calculation_date=calculation_date
            )
            payroll.created = False
            return payroll

    except Exception as e:
        raise Exception(
            f"Error processing payroll for {employee.get_full_name()}: {str(e)}"
        )
