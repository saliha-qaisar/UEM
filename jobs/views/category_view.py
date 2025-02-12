from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from rest_framework.decorators import action
from jobs.models import Category
from jobs.serializers import CategorySerializer
from rest_framework import status
from jobs.enums import CategoryTypes
from jobs.models import CategoryType, SegregationType, CategoryUnitPrice
from users.utils import format_serializer_errors
from users.authentications.logged_in_authentication import UserLoggedInAuthentication

import json
import os
from collections import defaultdict
from django.core.files.storage import default_storage
from django.conf import settings
from django.utils.datastructures import MultiValueDict


def handle_uploaded_files(files):
    """Save uploaded files and return their stored paths"""
    saved_paths = []
    for file in files:
        path = default_storage.save(os.path.join("attachments", file.name), file)
        saved_paths.append(os.path.join(settings.MEDIA_URL, path))
    return saved_paths


def convert_dict_to_list(d):
    """Recursively converts dicts with integer keys to lists"""
    if isinstance(d, dict):
        try:
            # Convert if all keys are integers (list-like structure)
            keys = list(d.keys())
            if all(k.isdigit() for k in keys):
                return [convert_dict_to_list(d[k]) for k in sorted(keys, key=int)]
            else:
                return {k: convert_dict_to_list(v) for k, v in d.items()}
        except AttributeError:
            return d  # Return as is if it's not a dict
    elif isinstance(d, list):
        return [convert_dict_to_list(i) for i in d]
    else:
        return d


def parse_nested_querydict(querydict):
    """Convert QueryDict into a proper nested dictionary, handling files correctly"""
    data = defaultdict(dict)

    # 🔹 Step 1: Separate form data and files
    for key, value in querydict.lists():
        if isinstance(value[0], str):  # Normal form data
            keys = key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
            temp = data
            for k in keys[:-1]:
                temp = temp.setdefault(k, {})

            # Convert JSON-like strings to lists
            try:
                parsed_value = json.loads(value[0])  # Convert "[1,4]" to [1,4]
                temp[keys[-1]] = parsed_value
            except (json.JSONDecodeError, TypeError):
                temp[keys[-1]] = value[0]  # Keep as a string if not JSON

    return convert_dict_to_list(data)


class CategoryViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def create(self, request, *args, **kwargs):
        with transaction.atomic():
            try:

                pdb.set_trace()
                job_category, _created = CategoryType.objects.get_or_create(
                    name=CategoryTypes.JOB_CATEGORY.value
                )
                job_sub_category, _created = CategoryType.objects.get_or_create(
                    name=CategoryTypes.JOB_SUB_CATEGORY.value
                )
                request_data = request.POST.copy()
                data = parse_nested_querydict(request_data)
                category = {}
                category["name"] = data["name"]
                category["category_type"] = job_category.id
                serializer = CategorySerializer(data=category)
                if serializer.is_valid():
                    serializer.save()
                    parent_category = serializer.instance
                    for child in data["children"]:
                        sub_category = {}
                        type, _created = SegregationType.objects.get_or_create(
                            name=child["name"], category_type=job_sub_category
                        )
                        price, _created = CategoryUnitPrice.objects.get_or_create(
                            unit=1, price=50.0
                        )

                        sub_category["name"] = child["name"]
                        sub_category["parent_category"] = parent_category.id
                        sub_category["category_type"] = job_sub_category.id
                        sub_category["segregation_type"] = type.id
                        sub_category["price_per_unit"] = price.id
                        sub_category["no_of_employees"] = child["no_of_employees"]
                        sub_category["number_of_hours"] = child["number_of_hours"]

                        sub_category_serializer = CategorySerializer(data=sub_category)

                        if sub_category_serializer.is_valid():
                            serializer.save()
                        else:
                            return Response(
                                {
                                    "error": format_serializer_errors(
                                        serializer=sub_category_serializer
                                    )
                                },
                                status=status.HTTP_400_BAD_REQUEST,
                            )

                    return Response(
                        {
                            "details": "Category created successfully",
                            "data": serializer.data,
                        },
                        status=status.HTTP_201_CREATED,
                    )
                return Response(
                    {"error": format_serializer_errors(serializer=serializer)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            except Exception as e:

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
