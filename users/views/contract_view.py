from datetime import datetime, date
from calendar import monthrange
from dateutil.relativedelta import relativedelta

from django.utils.timezone import now
from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework.exceptions import ValidationError
from rest_framework import status, filters, viewsets
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

from jobs.utils import validate_request_keys, parse_nested_querydict, upload_media
from jobs.enums import MediaType
from users.models import ContractClient, Contract, ContractServices, ContractInstallment
from users.filter_sets import ContractFilter
from users.enums import (
    ContractPaymentTerms,
    ContractResponse,
    ContractInstallmentStatus,
)
from users.utils import (
    format_serializer_errors,
    clean_error_message,
    get_user_from_token,
    validate_address_boundry,
)
from users.authentications import UserLoggedInAuthentication
from users.pagination import CustomPagination
from users.serializers import (
    ContractClientSerializer,
    ContractSerializer,
    ContractServicesSerializer,
    ContractInstallmentSerializer,
    AddressSerializer,
)
from users.constants import (
    CONTRACT_REQUIRED_KEYS,
    CONTRACT_OPTIONAL_KEYS,
    CONTRACT_SERVICE_DAYS,
)
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules


@require_module_access(Modules.CONTRACT_CLIENT)
class ContractViewSet(viewsets.ModelViewSet):
    queryset = Contract.objects.all()
    serializer_class = ContractSerializer
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, DjangoFilterBackend]
    filterset_class = ContractFilter
    search_fields = [
        "id",
    ]
    pagination_class = CustomPagination

    def validate_services(self, services):
        required_fields = [
            "segregation_type",
            "start_date",
            "end_date",
            "no_of_hours",
            "no_of_employees",
            "price",
        ]

        for index, service in enumerate(services):
            missing_fields = [
                field for field in required_fields if not service.get(field)
            ]
            if missing_fields:
                raise Exception(
                    f"Missing required fields in service #{index + 1}: {', '.join(missing_fields)}"
                )

            if service["end_date"] < service["start_date"]:
                raise Exception(
                    f"Service #{index + 1}: end_date cannot be before start_date."
                )

            if (
                service["no_of_hours"] <= 0
                or service["no_of_employees"] <= 0
                or service["price"] <= 0
            ):
                raise Exception(
                    f"Service #{index + 1}: hours, employees, and price must be positive numbers."
                )

        return services

    def validate(self, data):
        validate_request_keys(
            data,
            required_keys=CONTRACT_REQUIRED_KEYS,
            optional_keys=CONTRACT_OPTIONAL_KEYS,
        )
        company_name = data.get("company_name", "").strip()
        if company_name:
            vat = data.get("vat_number", "").strip()
            crn = data.get("crn", "").strip()
            if not vat or not crn:
                raise Exception(
                    "Please provide both VAT number and CRN for the company."
                )
        else:
            resident_id = data.get("resident_id", "").strip()
            if not resident_id:
                raise Exception("Please provide the Resident ID for the client.")

        address = data["address"]
        latitude = address["latitude"]
        longitude = address["longitude"]
        validate_address_boundry(
            user=None, latitude=latitude, longitude=longitude, is_contract_client=True
        )

        start_date = data["start_date"]
        end_date = data["end_date"]
        start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

        if start_date < now().date():
            raise Exception(
                "The contract start date cannot be in the past. Please select a valid date."
            )
        if start_date > end_date:
            raise Exception("The contract end date must be after the start date.")

        service_days = data["service_days"]
        if not service_days:
            raise Exception("Please select at least one service day.")

        normalized_service_days = [day.lower() for day in service_days]
        if not all(day in CONTRACT_SERVICE_DAYS for day in normalized_service_days):
            raise Exception("Invalid service days provided.")

        if len(set(normalized_service_days)) != len(normalized_service_days):
            raise Exception(
                "Duplicate service days are not allowed. Please remove duplicates."
            )

        payment_start_date = data["payment_start_date"]
        payment_start_date = datetime.strptime(payment_start_date, "%Y-%m-%d").date()
        if payment_start_date < start_date:
            raise Exception(
                "The payment start date cannot be earlier than the contract start date."
            )
        if (
            payment_start_date.month != start_date.month
            or payment_start_date.year != start_date.year
        ):
            raise Exception(
                "The payment start date must be within the same month and year as the contract start date."
            )

        contract_proposal = data.get("contract_proposal", None)
        if contract_proposal and len(contract_proposal) > 3:
            raise Exception(
                "You can upload a maximum of 3 files for the contract proposal."
            )

        service_proposal = data.get("service_proposal", None)
        if service_proposal and len(service_proposal) > 3:
            raise Exception(
                "You can upload a maximum of 3 files for the service proposal."
            )

        services = data["services"]
        if not services:
            raise Exception("Please select at least one service.")
        self.validate_services(services=services)
        for service in services:
            service_start_date = service["start_date"]
            service_end_date = service["end_date"]

            service_start_date = datetime.strptime(
                service_start_date, "%Y-%m-%d"
            ).date()
            service_end_date = datetime.strptime(service_end_date, "%Y-%m-%d").date()

            if service_start_date < start_date:
                raise Exception(
                    "The service start date cannot be earlier than the contract start date."
                )

            if service_end_date > end_date:
                raise Exception(
                    "The service end date cannot be later than the contract end date."
                )

            if service_start_date > service_end_date:
                raise Exception(
                    "The service end date must be after the service start date."
                )

    def create(self, request, *args, **kwargs):
        try:
            request_data = request.POST.copy()
            data = parse_nested_querydict(request_data)
            user = get_user_from_token(request=request)

            self.validate(data)

            with transaction.atomic():
                try:
                    contract_client_data = {
                        "first_name": data["first_name"],
                        "last_name": data["last_name"],
                        "contact_number": data["contact_number"],
                        "email": data.get("email", None),
                        "company_name": data.get("company_name", None),
                        "vat_number": data.get("vat_number", None),
                        "crn": data.get("crn", None),
                        "resident_id": data.get("resident_id", None),
                        "pin_code": data.get("pin_code", None),
                    }
                    address = data["address"]
                    address_data = {
                        "address": address["address"],
                        "latitude": address["latitude"],
                        "longitude": address["longitude"],
                        "title": address.get("title", None),
                    }

                    contract_client_serializer = ContractClientSerializer(
                        data=contract_client_data
                    )

                    if contract_client_serializer.is_valid():
                        contract_client = contract_client_serializer.save()

                        address_data["contract_client"] = contract_client.id
                        address_serializer = AddressSerializer(data=address_data)
                        if address_serializer.is_valid():
                            address_serializer.save()
                        else:
                            raise ValidationError(
                                format_serializer_errors(serializer=address_serializer)
                            )

                    else:
                        raise ValidationError(
                            format_serializer_errors(contract_client_serializer)
                        )

                    contract_proposal = data.get("contract_proposal", None)
                    service_proposal = data.get("service_proposal", None)

                    start_date = data["start_date"]
                    end_date = data["end_date"]
                    payment_start_date = data["payment_start_date"]
                    start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                    end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                    payment_start_date = datetime.strptime(
                        payment_start_date, "%Y-%m-%d"
                    ).date()

                    delta = relativedelta(end_date, start_date)
                    duration = delta.years * 12 + delta.months
                    if delta.days > 0 or (start_date == end_date):
                        duration += 1

                    contract_data = {
                        "contract_client": contract_client.id,
                        "start_date": start_date,
                        "end_date": end_date,
                        "duration": duration,
                        "service_days": data["service_days"],
                        "payment_term": data["payment_term"],
                        "payment_start_date": payment_start_date,
                    }

                    contract_serializer = ContractSerializer(data=contract_data)

                    if contract_serializer.is_valid():
                        contract = contract_serializer.save()

                        if contract_proposal:
                            upload_media(
                                media_urls=contract_proposal,
                                object=contract,
                                user=user,
                                media_type=MediaType.CONTRACT_PROPOSAL.value,
                            )

                        if service_proposal:
                            upload_media(
                                media_urls=service_proposal,
                                object=contract,
                                user=user,
                                media_type=MediaType.SERVICE_PROPOSAL.value,
                            )

                    else:
                        raise ValidationError(
                            format_serializer_errors(contract_serializer)
                        )

                    services = data["services"]
                    total_amount = 0.0
                    for service in services:
                        total_amount += float(service["price"])
                        service_data = {
                            "contract": contract.id,
                            "start_date": service["start_date"],
                            "end_date": service["end_date"],
                            "segregation_type": service["segregation_type"],
                            "no_of_hours": service["no_of_hours"],
                            "no_of_employees": service["no_of_employees"],
                            "price": service["price"],
                        }
                        service_serializer = ContractServicesSerializer(
                            data=service_data
                        )
                        if service_serializer.is_valid():
                            service_serializer.save()
                        else:
                            raise ValidationError(
                                format_serializer_errors(service_serializer)
                            )

                    total_amount = round(total_amount, 2)
                    contract.amount = total_amount
                    contract.save(update_fields=["amount"])

                    payment_term = data["payment_term"]
                    if (
                        payment_term
                        == ContractPaymentTerms.UPFRONT_ONE_TIME_PAYMENT.value
                    ):
                        last_day = monthrange(
                            payment_start_date.year, start_date.month
                        )[1]
                        due_date = date(
                            payment_start_date.year, start_date.month, last_day
                        )

                        contract_installment_data = {
                            "contract": contract.id,
                            "start_date": payment_start_date,
                            "due_date": due_date,
                            "amount": total_amount,
                        }

                        contract_installment_serializer = ContractInstallmentSerializer(
                            data=contract_installment_data,
                            context=self.get_serializer_context(),
                        )
                        if contract_installment_serializer.is_valid():
                            contract_installment_serializer.save()
                        else:
                            raise ValidationError(
                                format_serializer_errors(
                                    contract_installment_serializer
                                )
                            )

                    elif payment_term == ContractPaymentTerms.MONTHLY.value:
                        monthly_amount = round(total_amount / duration, 2)

                        for i in range(duration):
                            if i == 0:
                                start_date = payment_start_date
                            else:
                                next_month = payment_start_date.month + i
                                next_year = (
                                    payment_start_date.year + (next_month - 1) // 12
                                )
                                next_month = ((next_month - 1) % 12) + 1
                                start_date = date(next_year, next_month, 1)

                            last_day = monthrange(start_date.year, start_date.month)[1]
                            due_date = date(start_date.year, start_date.month, last_day)

                            contract_installment_data = {
                                "contract": contract.id,
                                "start_date": start_date,
                                "due_date": due_date,
                                "amount": monthly_amount,
                            }

                            contract_installment_serializer = (
                                ContractInstallmentSerializer(
                                    data=contract_installment_data,
                                    context=self.get_serializer_context(),
                                )
                            )
                            if contract_installment_serializer.is_valid():
                                contract_installment_serializer.save()
                            else:
                                raise ValidationError(
                                    format_serializer_errors(
                                        contract_installment_serializer
                                    )
                                )

                    elif payment_term == ContractPaymentTerms.QUARTERLY.value:
                        quarters = (duration + 2) // 3
                        quarterly_amount = round(total_amount / quarters, 2)

                        for i in range(quarters):
                            if i == 0:
                                start_date = payment_start_date
                            else:
                                next_month = payment_start_date.month + (i * 3)
                                next_year = (
                                    payment_start_date.year + (next_month - 1) // 12
                                )
                                next_month = ((next_month - 1) % 12) + 1
                                start_date = date(next_year, next_month, 1)

                            last_day = monthrange(start_date.year, start_date.month)[1]
                            due_date = date(start_date.year, start_date.month, last_day)

                            contract_installment_data = {
                                "contract": contract.id,
                                "start_date": start_date,
                                "due_date": due_date,
                                "amount": quarterly_amount,
                            }

                            contract_installment_serializer = (
                                ContractInstallmentSerializer(
                                    data=contract_installment_data,
                                    context=self.get_serializer_context(),
                                )
                            )
                            if contract_installment_serializer.is_valid():
                                contract_installment_serializer.save()
                            else:
                                raise ValidationError(
                                    format_serializer_errors(
                                        contract_installment_serializer
                                    )
                                )
                    contract_serializer = self.get_serializer(contract)
                    return Response(
                        {
                            "details": f"{ContractResponse.CONTRACT_201_CREATION.value}",
                            "data": contract_serializer.data,
                        },
                        status=status.HTTP_201_CREATED,
                    )
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{ContractResponse.CONTRACT_400_CREATION_ERROR.value} {err_message}."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ContractResponse.CONTRACT_400_CREATION_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-client-info",
    )
    def update_client_info(self, request, *args, **kwargs):
        try:
            contract = self.get_object()
            contract_client = contract.contract_client
            data = parse_nested_querydict(request.data)

            validate_request_keys(
                data,
                optional_keys=[
                    "first_name",
                    "last_name",
                    "contact_number",
                    "email",
                    "company_name",
                    "vat_number",
                    "crn",
                    "resident_id",
                    "pin_code",
                    "address",
                ],
            )

            with transaction.atomic():
                try:
                    serializer = ContractClientSerializer(
                        contract_client, data=data, partial=True
                    )

                    if serializer.is_valid():
                        contract_client = serializer.save()

                        address = data.get("address", None)
                        if address:
                            latitude = address["latitude"]
                            longitude = address["longitude"]
                            validate_address_boundry(
                                user=None,
                                latitude=latitude,
                                longitude=longitude,
                                is_contract_client=True,
                            )
                            address_data = {
                                "address": address["address"],
                                "latitude": latitude,
                                "longitude": longitude,
                                "title": address.get("title", None),
                                "contract_client": contract_client.id,
                            }

                            address_instance = contract_client.addresses.first()
                            if address_instance:
                                address_serializer = AddressSerializer(
                                    address_instance, data=address_data
                                )
                            else:
                                address_serializer = AddressSerializer(
                                    data=address_data
                                )

                            if address_serializer.is_valid():
                                address_serializer.save()
                            else:
                                raise ValidationError(
                                    format_serializer_errors(
                                        serializer=address_serializer
                                    )
                                )

                        return Response(
                            {
                                "details": f"{ContractResponse.CONTRACT_200_CLIENT_INFO_UPDATION.value}",
                                "data": self.get_serializer(contract).data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{ContractResponse.CONTRACT_400_CLIENT_INFO_UPDATION_ERROR.value} {err_message}"
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ContractResponse.CONTRACT_400_CLIENT_INFO_UPDATION_ERROR.value} {err_message}"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            contract = self.get_object()
            validate_request_keys(request.data, required_keys=["status"])

            with transaction.atomic():
                try:
                    serializer = self.get_serializer(
                        contract, data=request.data, partial=True
                    )

                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": f"{ContractResponse.CONTRACT_200_STATUS_UPDATION.value}",
                                "data": serializer.data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))
                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{ContractResponse.CONTRACT_400_STATUS_UPDATION_ERROR.value} {err_message}."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ContractResponse.CONTRACT_400_STATUS_UPDATION_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["get"],
        url_path="get-installments",
    )
    def get_installments(self, request, *args, **kwargs):
        try:
            contract = self.get_object()
            installments_qs = contract.installments.all()

            page = self.paginate_queryset(installments_qs)
            if page is not None:
                serializer = ContractInstallmentSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = ContractInstallmentSerializer(installments_qs, many=True)
            return Response(
                {
                    "details": f"{ContractResponse.CONTRACT_200_INSTALLMENTS_LIST.value}",
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ContractResponse.CONTRACT_400_INSTALLMENTS_LIST_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["get"],
        url_path="get-services",
    )
    def get_services(self, request, *args, **kwargs):
        try:
            contract = self.get_object()
            services_qs = contract.services.all()

            page = self.paginate_queryset(services_qs)
            if page is not None:
                serializer = ContractServicesSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = ContractServicesSerializer(services_qs, many=True)
            return Response(
                {
                    "details": f"{ContractResponse.CONTRACT_200_SERVICES_LIST.value}",
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ContractResponse.CONTRACT_400_SERVICES_LIST_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=True,
        methods=["patch"],
        url_path="update-installment-status",
    )
    def update_installment_status(self, request, *args, **kwargs):
        try:
            contract = self.get_object()
            validate_request_keys(
                request.data,
                required_keys=["installment_id", "status"],
            )

            intallment_status = request.data["status"]
            if intallment_status not in [
                ContractInstallmentStatus.PAID.value,
                ContractInstallmentStatus.UNPAID.value,
            ]:
                raise Exception(
                    "Installment status can only be updated to 'Paid' or 'Unpaid'"
                )

            with transaction.atomic():
                try:
                    installment = contract.installments.get(
                        id=request.data["installment_id"]
                    )

                    serializer = ContractInstallmentSerializer(
                        installment,
                        data={"status": intallment_status},
                        partial=True,
                        context=self.get_serializer_context(),
                    )

                    if serializer.is_valid():
                        serializer.save()
                        return Response(
                            {
                                "details": f"{ContractResponse.CONTRACT_200_INSTALLMENT_STATUS_UPDATION.value}",
                                "data": self.get_serializer(contract).data,
                            },
                            status=status.HTTP_200_OK,
                        )
                    else:
                        raise ValidationError(format_serializer_errors(serializer))

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))
                    return Response(
                        {
                            "error": f"{ContractResponse.CONTRACT_400_INSTALLMENT_STATUS_UPDATION_ERROR.value} {err_message}."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {
                    "error": f"{ContractResponse.CONTRACT_400_INSTALLMENT_STATUS_UPDATION_ERROR.value} {err_message}."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="get-company-names",
    )
    def get_company_names(self, request, *args, **kwargs):
        try:
            """
            Returns all unique, non-empty company names from ContractClient.
            """
            company_names = (
                ContractClient.objects.exclude(company_name__isnull=True)
                .exclude(company_name__exact="")
                .values_list("company_name", flat=True)
                .distinct()
            )

            return Response(
                {"data": list(company_names)},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
