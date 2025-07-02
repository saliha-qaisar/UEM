from rest_framework.serializers import ModelSerializer, SerializerMethodField
from jobs.models import SegregationType
from jobs.models import CategoryUnitPrice
from users.serializers.skill_serializer import SkillSerializer

from rest_framework.validators import UniqueTogetherValidator
from jobs.utils import get_jobs_by_type


class CategoryUnitPriceSerializer(ModelSerializer):

    class Meta:
        model = CategoryUnitPrice
        fields = "__all__"


class SegregationTypeSerializer(ModelSerializer):
    no_of_jobs = SerializerMethodField()

    class Meta:
        model = SegregationType
        fields = [
            "id",
            "name",
            "no_of_hours",
            "job_type",
            "discount",
            "no_of_employees",
            "price_per_unit",
            "skills",
            "category",
            "is_active",
            "no_of_jobs",
        ]
        validators = [
            UniqueTogetherValidator(
                queryset=SegregationType.objects.all(),
                fields=["name", "category", "job_type"],
                message="A segregation type with this name, category, and job type already exists.",
            )
        ]

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["skills"] = SkillSerializer(instance.skills, many=True).data

        representation["price_per_unit"] = CategoryUnitPriceSerializer(
            instance.price_per_unit, many=True
        ).data
        return representation

    def get_no_of_jobs(self, obj):
        return get_jobs_by_type(obj.id).count()


class SegregationTypeBasicSerializer(ModelSerializer):

    price = SerializerMethodField()

    def get_price(self, obj):
        return obj.price_per_unit.first().price

    class Meta:
        model = SegregationType
        fields = ["id", "name", "price"]
        validators = [
            UniqueTogetherValidator(
                queryset=SegregationType.objects.all(),
                fields=["name", "category", "job_type"],
                message="A segregation type with this name, category, and job type already exists.",
            )
        ]
