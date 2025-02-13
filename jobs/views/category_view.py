import json
from collections import defaultdict

from django.forms import ValidationError
from django.db import transaction

from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from rest_framework import status

from jobs.models.attachment import Attachment
from jobs.serializers.attachment_serializer import AttachmentSerializer
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.utils import format_serializer_errors

from jobs.enums import JobType, CategoryTypes
from jobs.models import Category, CategoryType, CategoryUnitPrice
from jobs.serializers import CategorySerializer, SegregationTypeSerializer
from collections import defaultdict

from users.utils.user_utility import get_user_from_token


def extract_images(files):
    images_dict = defaultdict(list)

    for key, file_list in files.lists():  # Get lists of files
        if "children" in key and "images" in key:
            keys = key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
            child_index = keys[1]  # Extract the child index
            images_dict[child_index].extend(file_list)  # Store files under child index

    return images_dict  # Returns a dict of {child_index: [file1, file2, ...]}


def save_attachments(images_by_child, category_lookup, user):
    """
    Function to save attachments for a job.
    This can be reused across create, update, and partial_update methods.
    """
    try:

        attachments = []
        for child_index, files in images_by_child.items():
            sub_category = category_lookup.get(child_index)  # Get subcategory instance
            if sub_category:
                for file in files:
                    attachments.append(
                        Attachment(category=sub_category, media=file, upload_by=user)
                    )

        # Bulk insert all attachments
        if attachments:
            Attachment.objects.bulk_create(attachments)
    except Exception as e:
        return ValidationError(
            f"Error Occured while trying to save attachment for {sub_category.name}"
        )


def convert_dict_to_list(d):
    """Recursively converts dicts with integer keys to lists"""
    if isinstance(d, dict):
        try:
            keys = list(d.keys())
            if all(k.isdigit() for k in keys):
                return [convert_dict_to_list(d[k]) for k in sorted(keys, key=int)]
            else:
                return {k: convert_dict_to_list(v) for k, v in d.items()}
        except AttributeError:
            return d
    elif isinstance(d, list):
        return [convert_dict_to_list(i) for i in d]
    else:
        return d


def parse_nested_querydict(querydict):
    """Convert QueryDict into a proper nested dictionary, handling files correctly"""
    data = defaultdict(dict)

    for key, value in querydict.lists():
        if isinstance(value[0], str):
            keys = key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
            temp = data
            for k in keys[:-1]:
                temp = temp.setdefault(k, {})

            try:
                parsed_value = json.loads(value[0])  # Convert "[1,4]" to [1,4]
                temp[keys[-1]] = parsed_value
            except (json.JSONDecodeError, TypeError):
                temp[keys[-1]] = value[0]

    return convert_dict_to_list(data)


class CategoryViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def create(self, request, *args, **kwargs):
        with transaction.atomic():
            try:
                images_by_child = extract_images(request.FILES)

                job_category, _ = CategoryType.objects.get_or_create(
                    name=CategoryTypes.JOB_CATEGORY.value
                )
                job_sub_category, _ = CategoryType.objects.get_or_create(
                    name=CategoryTypes.JOB_SUB_CATEGORY.value
                )
                request_data = request.POST.copy()
                data = parse_nested_querydict(request_data)
                category = {
                    "name": data["name"].lower(),
                    "category_type": job_category.id,
                }

                serializer = CategorySerializer(data=category)
                if serializer.is_valid():
                    serializer.save()
                    parent_category = serializer.instance
                    i = 0
                    category_lookup = {}
                    for i, child in enumerate(data["children"]):
                        sub_category = {
                            "name": child["name"].lower(),
                            "parent_category": parent_category.id,
                            "category_type": job_sub_category.id,
                            "description": child["description"],
                        }

                        sub_category_serializer = CategorySerializer(data=sub_category)
                        if sub_category_serializer.is_valid():
                            sub_category_serializer.save()
                            sub_category = sub_category_serializer.instance
                            category_lookup[str(i)] = sub_category
                            for type in child["type"]:

                                price, _created = (
                                    CategoryUnitPrice.objects.get_or_create(
                                        unit=1, price=type["price"]
                                    )
                                )
                                seggregation_type = {
                                    "skills": type["skills"],
                                    "name": type["name"].lower(),
                                    "category": sub_category.id,
                                    "price_per_unit": [price.id],
                                    "job_type": type["job_type"],
                                }

                                if seggregation_type["job_type"] == JobType.FIXED.value:
                                    seggregation_type["no_of_hours"] = type[
                                        "number_of_hours"
                                    ]
                                    seggregation_type["no_of_employees"] = type[
                                        "no_of_employees"
                                    ]

                                seggregation_serializer = SegregationTypeSerializer(
                                    data=seggregation_type
                                )
                                if seggregation_serializer.is_valid():
                                    seggregation_serializer.save()
                                else:
                                    raise ValidationError(
                                        f"Type Creation: {format_serializer_errors(
                                        serializer=seggregation_serializer
                                    )}"
                                    )
                        else:

                            raise ValidationError(
                                f"Sub Category Creation:{format_serializer_errors(
                                        serializer=sub_category_serializer
                                    )}"
                            )
                    user = get_user_from_token(request)
                    save_attachments(images_by_child, category_lookup, user)

                    return Response(
                        {
                            "details": "Category created successfully",
                            "data": serializer.data,
                        },
                        status=status.HTTP_201_CREATED,
                    )
                raise ValidationError(
                    f"Category Creation:{format_serializer_errors(serializer=serializer)}"
                )

            except Exception as e:
                transaction.set_rollback(True)

                return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="job-categories")
    def categories(self, request):
        try:
            categories = Category.objects.filter(parent_category__isnull=True)
            serializer = self.get_serializer(categories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="job-sub-categories")
    def sub_categories(self, request):
        try:
            category_id = request.query_params.get("job_category_id")
            if not category_id:
                return Response(
                    {"error": "job_category_id is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Fetch the category
            category = Category.objects.get(id=category_id)

            # Get all subcategories of the category using the related_name "children"
            subcategories = category.children.all()
            serializer = self.get_serializer(subcategories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Category.DoesNotExist:
            return Response(
                {"error": "Category not found"}, status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
