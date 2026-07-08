from datetime import date
from django.db.models import Sum
from django.utils.timezone import now
from rest_framework import serializers
from users.models import ContractClient, Contract, ContractServices, ContractInstallment
from users.enums import ContractInstallmentStatus
from jobs.enums import MediaType
from users.serializers import AddressSerializer


class ContractClientSerializer(serializers.ModelSerializer):
    address = serializers.SerializerMethodField()

    class Meta:
        model = ContractClient
        fields = "__all__"

    def get_address(self, obj):
        client_address = obj.addresses.first()
        if client_address:
            return {
                "id": client_address.id,
                "address": client_address.address,
                "latitude": client_address.latitude,
                "longitude": client_address.longitude,
                "title": client_address.title,
                "active": client_address.active,
            }
        return None


class ContractServicesSerializer(serializers.ModelSerializer):
    segregation_type_name = serializers.SerializerMethodField()

    class Meta:
        model = ContractServices
        fields = "__all__"

    def get_segregation_type_name(self, obj):
        return obj.segregation_type.name if obj.segregation_type else None


class ContractInstallmentSerializer(serializers.ModelSerializer):
    verified_by = serializers.SerializerMethodField()

    class Meta:
        model = ContractInstallment
        fields = "__all__"

    def save(self, **kwargs):
        user = self.context["request"].user
        if self.instance is not None:
            return self.update(self.instance, self.validated_data)
        return self.create(self.validated_data, user=user)

    def create(self, validated_data, user=None):
        instance = ContractInstallment(**validated_data)
        instance.save_with_user(user)
        return instance

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        user = self.context["request"].user
        instance.save_with_user(user)
        return instance

    def get_verified_by(self, obj):
        last_entry = (
            obj.status_history.filter(
                status__in=[
                    ContractInstallmentStatus.PAID.value,
                    ContractInstallmentStatus.UNPAID.value,
                ]
            )
            .order_by("-created_at")
            .first()
        )
        if last_entry and last_entry.changed_by:
            user = last_entry.changed_by
            return f"{user.first_name} {user.last_name}"
        return None


class ContractSerializer(serializers.ModelSerializer):
    services = serializers.SerializerMethodField()
    installments = serializers.SerializerMethodField()
    no_of_hours = serializers.SerializerMethodField()
    no_of_employees = serializers.SerializerMethodField()
    payment_activity_log = serializers.SerializerMethodField()
    contract_proposal = serializers.SerializerMethodField()
    service_proposal = serializers.SerializerMethodField()

    class Meta:
        model = Contract
        fields = "__all__"

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        representation["contract_client"] = ContractClientSerializer(
            instance.contract_client
        ).data
        return representation

    def get_services(self, obj):
        services_qs = obj.services.all().order_by("start_date")
        return ContractServicesSerializer(services_qs, many=True).data

    def get_installments(self, obj):
        installments_qs = obj.installments.all().order_by("start_date")
        return ContractInstallmentSerializer(installments_qs, many=True).data

    def get_no_of_hours(self, obj):
        return obj.services.aggregate(total=Sum("no_of_hours"))["total"] or 0

    def get_no_of_employees(self, obj):
        return obj.services.aggregate(total=Sum("no_of_employees"))["total"] or 0

    def get_payment_activity_log(self, obj):
        today = date.today()

        installment = (
            obj.installments.filter(due_date__gte=today).order_by("due_date").first()
        )
        if not installment:
            installment = (
                obj.installments.filter(due_date__lt=today)
                .order_by("-due_date")
                .first()
            )

        if not installment:
            return None

        logs = installment.status_history.all().order_by("created_at")

        result = []
        previous_status = None
        for log in logs:
            if previous_status is not None:
                result.append(
                    {
                        "from": previous_status,
                        "to": log.status,
                        "changed_by": (
                            f"{log.changed_by.first_name} {log.changed_by.last_name}"
                            if log.changed_by
                            else None
                        ),
                        "changed_at": log.created_at,
                    }
                )
            previous_status = log.status

        return result

    def get_contract_proposal(self, obj):
        from django.contrib.contenttypes.models import ContentType
        from jobs.models.media import Media

        content_type = ContentType.objects.get_for_model(Contract)
        media_qs = Media.objects.filter(
            content_type=content_type,
            object_id=obj.id,
            media_type=MediaType.CONTRACT_PROPOSAL.value,
        )
        return [media.oss_object_key for media in media_qs]

    def get_service_proposal(self, obj):
        from django.contrib.contenttypes.models import ContentType
        from jobs.models.media import Media

        content_type = ContentType.objects.get_for_model(Contract)
        media_qs = Media.objects.filter(
            content_type=content_type,
            object_id=obj.id,
            media_type=MediaType.SERVICE_PROPOSAL.value,
        )
        return [media.oss_object_key for media in media_qs]
