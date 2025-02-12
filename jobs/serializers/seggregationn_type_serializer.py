from rest_framework.serializers import ModelSerializer
from jobs.models import SegregationType
from jobs.models import CategoryUnitPrice
from users.serializers.skill_serializer import SkillSerializer


class CategoryUnitPriceSerializer(ModelSerializer):

    class Meta:
        model = CategoryUnitPrice
        fields = "__all__"


class SegregationTypeSerializer(ModelSerializer):

    class Meta:
        model = SegregationType
        fields = "__all__"

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["skills"] = SkillSerializer(instance.skills, many=True).data

        representation["price_per_unit"] = CategoryUnitPriceSerializer(
            instance.price_per_unit, many=True
        ).data
        return representation
