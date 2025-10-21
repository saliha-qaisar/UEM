from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import AnonymousUser
from django.db.models import Q
from rest_framework.serializers import ModelSerializer
from rest_framework import serializers

from jobs.models.segregation_type import SegregationType
from jobs.serializers import CategoryTypeSerializer
from jobs.models import Category
from jobs.serializers.seggregationn_type_serializer import SegregationTypeSerializer
from jobs.enums import CategoryTypes, JobType
from jobs.utils import get_jobs_against_category, get_jobs_against_sub_category

from users.enums import UserTypes


class CategorySerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    name = serializers.CharField(validators=[])

    media = serializers.SerializerMethodField()
    segregation_types = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()
    no_of_jobs = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "description",
            "segregation_types",
            "media",
            "category_type",
            "parent_category",
            "is_active",
            "children",
            "no_of_jobs",
            "is_popular",
        ]

    def parent_category(self, obj):
        """Return minimal nested parent info."""
        parent = obj.parent_category
        if not parent:
            return None
        return {
            "id": parent.id,
            "name": parent.name,
            "category_type": (
                parent.category_type.name if parent.category_type else None
            ),
        }

    def to_representation(self, instance):
        """Override to provide a nested representation."""
        representation = super().to_representation(instance)
        representation["category_type"] = CategoryTypeSerializer(
            instance.category_type
        ).data
        if instance.parent_category is None:
            representation.pop("is_popular", None)
        representation["parent_category"] = self.parent_category(instance)
        return representation

    def get_children(self, obj):
        """
        Recursively fetch active children categories.
        """
        request = self.context.get("request")
        user = getattr(request, "user", None)
        children_qs = obj.children.all().select_related("category_type")
        is_active = self.context.get("isactive", False)

        if (
            is_active
            or not user
            or isinstance(user, AnonymousUser)
            or not hasattr(user, UserTypes.COORDINATOR)
        ):
            children_qs = children_qs.filter(is_active=True).select_related(
                "category_type"
            )
        valid_children = []
        for child in children_qs:
            segregation_types = self.get_segregation_types(child)
            if segregation_types:
                valid_children.append(child)

        serializer = CategorySerializer(valid_children, many=True, context=self.context)
        return serializer.data

    def get_media(self, obj):
        from jobs.models.media import Media

        """
        This function is related to  { attachments = ( serializers.SerializerMethodField() ) }
        It fetches all attachments for a category and append it to that category in segregation_types field.
        attachments don't exist on Model Level.

        """
        content_type = ContentType.objects.get_for_model(Category)
        media_qs = Media.objects.filter(content_type=content_type, object_id=obj.id)
        return [
            {
                "media_url": media.oss_object_key,
            }
            for media in media_qs
        ]

    def get_segregation_types(self, obj):
        """
        This function is related to  { segregation_types = serializers.SerializerMethodField()}
        It fetches all seggregations for a category and append it to that category in attachments field.
        segregation_types don't exist on Model Level.

        """
        request = self.context.get("request")
        user = getattr(request, "user", None)
        common_skills = self.context.get("common_skills", None)
        employee_count = self.context.get("employee_count", None)
        is_active = self.context.get("isactive", False)

        segregation_types = SegregationType.objects.filter(category=obj)
        if (
            is_active
            or not user
            or isinstance(user, AnonymousUser)
            or not hasattr(user, UserTypes.COORDINATOR)
        ):
            segregation_types = segregation_types.filter(is_active=True)
        if common_skills is not None:

            segregation_types = segregation_types.filter(
                skills__id__in=common_skills, is_active=True
            ).distinct()
            job_type_filter = Q(job_type=JobType.HOURLY.value)
            if employee_count is not None:
                job_type_filter |= Q(
                    job_type=JobType.FIXED.value, no_of_employees=int(employee_count)
                )
            else:
                job_type_filter |= Q(job_type=JobType.FIXED.value)
            segregation_types = segregation_types.filter(job_type_filter)

        serializer = SegregationTypeSerializer(segregation_types, many=True)
        return serializer.data if serializer.data else []

    def get_no_of_jobs(self, obj):
        """
        Returns job count based on the category type logic.
        """
        if obj.category_type.name == CategoryTypes.JOB_CATEGORY.value:
            return get_jobs_against_category(obj.id).count()
        else:
            return get_jobs_against_sub_category(obj.id).count()

    def validate(self, data):
        name = data.get("name")
        parent = data.get("parent_category")
        instance = getattr(self, "instance", None)

        qs = Category.objects.filter(name=name)

        if parent:
            qs = qs.filter(parent_category=parent)
        else:
            qs = qs.filter(parent_category__isnull=True)

        if instance:
            qs = qs.exclude(pk=instance.pk)

        if qs.exists():
            if parent:
                raise serializers.ValidationError(
                    {
                        "name": "This name already exists under the selected parent category."
                    }
                )
            else:
                raise serializers.ValidationError(
                    {"name": "This top-level category name already exists."}
                )

        return data
