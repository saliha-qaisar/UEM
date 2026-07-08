from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import AnonymousUser

from rest_framework.serializers import ModelSerializer
from rest_framework import serializers

from jobs.models.segregation_type import SegregationType
from jobs.serializers import CategoryTypeSerializer
from jobs.models import Category

from jobs.enums import CategoryTypes, JobType
from jobs.utils import get_jobs_against_category, get_jobs_against_sub_category

from django.db.models import Exists, OuterRef
from users.enums import UserTypes


class CategorySerializer(ModelSerializer):
    """
    Serializer for the Job model.
    """

    name = serializers.CharField(validators=[])

    media = serializers.SerializerMethodField()
    # segregation_types = serializers.SerializerMethodField()
    children = serializers.SerializerMethodField()
    no_of_jobs = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "description",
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

        # Subquery to check if a segregation type exists for each category
        segregation_exists = SegregationType.objects.filter(category=OuterRef("pk"))

        # Base queryset: all children
        children_qs = (
            obj.children.all()
            .select_related("category_type")
            .annotate(has_segregation=Exists(segregation_exists))
            .filter(has_segregation=True)
        )

        # Apply is_active filtering (for non-coordinator or anonymous users)
        if (
            is_active
            or not user
            or isinstance(user, AnonymousUser)
            or not hasattr(user, UserTypes.COORDINATOR)
        ):
            children_qs = children_qs.filter(is_active=True)

        serializer = CategorySerializer(children_qs, many=True, context=self.context)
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
