from datetime import date
from rest_framework.serializers import (
    ModelSerializer,
    ValidationError,
    SerializerMethodField,
)

from jobs.enums.subscription_status import SubscriptionStatus
from jobs.models import Subscription
from jobs.serializers.package_serializer import PackageSerializer
from users.serializers.address_serializer import AddressSerializer
from users.serializers.client_serializer import ClientBasicSerializer


class SubscriptionSerializer(ModelSerializer):
    invoice_id = SerializerMethodField()
    completed_visits = SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            "id",
            "client",
            "package",
            "start_date",
            "ending_date",
            "status",
            "execution_date",
            "preferred_start_time",
            "address",
            "detailed_address",
            "next_visit_schedule",
            "invoice_id",
            "renewed",
            "parent_subscription",
            "completed_visits",
            "second_execution_date",
        ]

    def to_representation(self, instance):
        representative = super().to_representation(instance)
        representative["client"] = ClientBasicSerializer(instance.client).data
        representative["package"] = PackageSerializer(instance.package).data
        representative["address"] = AddressSerializer(instance.address).data
        representative["parent_subscription"] = (
            {
                "id": instance.parent_subscription.id,
                "package": instance.parent_subscription.package.name,
                "ending_date": instance.parent_subscription.ending_date,
                "status": instance.parent_subscription.status,
            }
            if instance.parent_subscription
            else None
        )
        return representative

    def validate(self, attrs):
        client = attrs.get("client")
        package = attrs.get("package")
        today = date.today()

        if Subscription.objects.filter(
            client=client,
            package=package,
            ending_date__gte=today,
            status__in=[SubscriptionStatus.PENDING, SubscriptionStatus.ACTIVE],
        ).exists():
            raise ValidationError(
                {
                    "package": "This client already has an active or pending payment subscription for this package."
                }
            )
        return attrs

    def get_invoice_id(self, obj):
        return (
            obj.subscription_invoice.all().first().id
            if obj.subscription_invoice.all().first()
            else None
        )

    def get_completed_visits(self, obj):
        return 0
