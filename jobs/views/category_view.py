from django.forms import ValidationError
from django.db import transaction
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework import status


from jobs.utils.slot_utility import create_slots
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.enums.delivery_worker_skill import DeliveryWorkerSkill
from users.models.skill import Skill
from users.utils import format_serializer_errors, get_user_from_token

from jobs.enums import JobType, CategoryTypes, CategoryResponse
from jobs.models import Category, CategoryType, CategoryUnitPrice, SegregationType
from jobs.serializers import CategorySerializer, SegregationTypeSerializer
import copy

from jobs.utils import (
    get_jobs_against_sub_category,
    save_attachments,
    parse_nested_querydict,
    extract_deleted_ids,
    delete_attachments,
    append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills_of_segregation,
    is_valid_structure,
    get_jobs_by_type,
)
from users.utils.serializers_utility import clean_error_message


class CategoryViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Category.objects.filter(is_active=True)
    filter_backends = [DjangoFilterBackend, SearchFilter]
    search_fields = ["name", "parent_category__name"]
    serializer_class = CategorySerializer

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                created_segregation = []

                try:
                    job_category, _ = CategoryType.objects.get_or_create(
                        name=CategoryTypes.JOB_CATEGORY.value
                    )
                    job_sub_category, _ = CategoryType.objects.get_or_create(
                        name=CategoryTypes.JOB_SUB_CATEGORY.value
                    )
                    request_data = request.POST.copy()
                    data = parse_nested_querydict(request_data)
                    is_valid_structure(data)

                    category = None

                    try:
                        category = Category.objects.get(name=data["name"].lower())
                    except Category.DoesNotExist:

                        category_data = {
                            "name": data["name"].lower(),
                            "category_type": job_category.id,
                            "parent_category": None,
                        }

                        serializer = CategorySerializer(data=category_data)
                        if serializer.is_valid():
                            serializer.save()
                            category = serializer.instance
                        else:
                            raise ValidationError(
                                f"Category Creation:{format_serializer_errors(serializer=serializer)}"
                            )

                    parent_category = category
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
                                skills = type["skills"]
                                for skill in skills:
                                    skill = Skill.objects.get(id=skill)
                                    if (
                                        skill.name
                                        == DeliveryWorkerSkill.DELIVERY_WORKER.value
                                    ):
                                        raise ValidationError(
                                            "Delivery Supervisor skill is not allowed for job categories."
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
                                    created_segregation.append(
                                        seggregation_serializer.instance.id
                                    )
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

                    media_by_child = {}
                    for i, child in enumerate(data["children"]):
                        if "media" in child:
                            media_by_child[str(i)] = child["media"]

                    save_attachments(media_by_child, category_lookup, user)
                    category_serializer = CategorySerializer(instance=category)

                    if created_segregation and len(created_segregation) > 0:
                        transaction.on_commit(
                            lambda: create_slots.delay(created_segregation)
                        )

                    return Response(
                        {
                            "details": CategoryResponse.CATEGORY_201_CREATION,
                            "data": category_serializer.data,
                        },
                        status=status.HTTP_201_CREATED,
                    )

                except Exception as e:
                    transaction.set_rollback(True)
                    err_message = clean_error_message(str(e))

                    return Response(
                        {"error": err_message}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            err_message = clean_error_message(str(e))

            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                created_segregation = []
                seggregation_type_ids_to_delete = []
                try:
                    job_sub_category, _ = CategoryType.objects.get_or_create(
                        name=CategoryTypes.JOB_SUB_CATEGORY.value
                    )
                    request_data = request.POST.copy()
                    data = parse_nested_querydict(request_data)
                    is_valid_structure(data)
                    category_name = data["name"]
                    category = self.get_object()
                    serializer = CategorySerializer(
                        instance=category, data={"name": category_name}, partial=True
                    )
                    if serializer.is_valid():
                        serializer.save()
                    else:
                        raise Exception(format_serializer_errors(serializer=serializer))
                    parent_category = serializer.instance

                    if "children" in data and isinstance(data["children"], list):
                        sub_category_ids_to_delete = extract_deleted_ids(
                            data["children"], parent_category.children.all()
                        )
                    all_updated_segregations_with_skills = []

                    category_lookup = {}
                    for i, child in enumerate(data["children"]):
                        child_id = child.get("id", None)
                        sub_category = None
                        if child_id:
                            sub_category = Category.objects.get(id=child_id)
                            sub_category.name = child["name"].lower()
                            sub_category.description = child["description"]
                            sub_category.save()
                            category_lookup[str(i)] = sub_category
                            delete_attachments(sub_category)
                        else:
                            sub_category = {
                                "name": child["name"].lower(),
                                "parent_category": parent_category.id,
                                "category_type": job_sub_category.id,
                                "description": child["description"],
                            }

                            sub_category_serializer = CategorySerializer(
                                data=sub_category
                            )
                            if sub_category_serializer.is_valid():
                                sub_category_serializer.save()
                                sub_category = sub_category_serializer.instance
                            else:

                                raise ValidationError(
                                    f"Sub Category Creation:{format_serializer_errors(
                                            serializer=sub_category_serializer
                                        )}"
                                )
                            category_lookup[str(i)] = sub_category
                        if "type" in child and isinstance(child["type"], list):
                            seggregation_type_ids_to_delete.append(
                                extract_deleted_ids(
                                    child["type"], sub_category.SegregationType.all()
                                )
                            )

                        for type in child["type"]:
                            previous_skills = None
                            type_id = type.get("id", None)
                            seggregation_type = None
                            price, _created = CategoryUnitPrice.objects.get_or_create(
                                unit=1, price=type["price"]
                            )
                            if type_id:

                                seggregation_type = SegregationType.objects.get(
                                    id=type_id
                                )
                                previous_skills = set(
                                    seggregation_type.skills.values_list(
                                        "id", flat=True
                                    )
                                )
                                current_skills = set(type["skills"])
                                newly_added_skills = list(
                                    current_skills - previous_skills
                                )
                                deleted_skills = list(previous_skills - current_skills)

                                if (
                                    len(newly_added_skills) > 0
                                    or len(deleted_skills) > 0
                                ):
                                    all_updated_segregations_with_skills.append(
                                        {
                                            "segregation_id": type_id,
                                            "new_skills": newly_added_skills,
                                            "deleted_skills": deleted_skills,
                                            "previous_skills": previous_skills,
                                            "current_skills": current_skills,
                                        }
                                    )

                                seggregation_type.name = type["name"].lower()
                                seggregation_type.price = [price.id]
                                seggregation_type.skills.set(type["skills"])
                                seggregation_type.job_type = type["job_type"]
                                if type["job_type"] == JobType.FIXED.value:
                                    seggregation_type.no_of_hours = type[
                                        "number_of_hours"
                                    ]
                                    seggregation_type.no_of_employees = type[
                                        "no_of_employees"
                                    ]
                                else:
                                    seggregation_type.no_of_hours = 0
                                    seggregation_type.no_of_employees = 0
                                seggregation_type.save()

                            else:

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
                                    seggregation_type = seggregation_serializer.instance
                                    created_segregation.append(seggregation_type.id)

                                else:
                                    raise ValidationError(
                                        f"Type Creation: {format_serializer_errors(
                                        serializer=seggregation_serializer
                                    )}"
                                    )
                        delete_attachments(sub_category)
                    for id in sub_category_ids_to_delete:
                        try:
                            sub_category = Category.objects.get(id=id)
                            jobs = get_jobs_against_sub_category(sub_category.id)

                            if jobs.count() > 0:
                                raise Exception(
                                    "Sub Category - {sub_category.name} cannot be deleted as there are active or scheduled jobs associated with it."
                                )

                            sub_category.is_active = False
                            sub_category.save()
                        except Exception as e:
                            continue
                    for items in seggregation_type_ids_to_delete:
                        if items:
                            for instance in items:

                                segregation_type_id = instance
                                try:
                                    job = get_jobs_by_type(segregation_type_id)
                                    if len(job) > 0:
                                        raise Exception(
                                            "Job Type - {segregation_type.name} cannot be deleted as there are active or scheduled jobs associated with it."
                                        )
                                    segregation_type = SegregationType.objects.get(
                                        id=segregation_type_id
                                    )
                                    segregation_type.is_active = False
                                    segregation_type.save()
                                    print(
                                        f"Deleted segregation type with ID: {segregation_type_id}"
                                    )
                                except Exception as e:
                                    print(
                                        f"Segregation type with ID {segregation_type_id} does not exist."
                                    )

                    # get user from request
                    user = get_user_from_token(request)

                    # extract media by child
                    media_by_child = {}
                    for i, child in enumerate(data["children"]):
                        if "media" in child:
                            media_by_child[str(i)] = child["media"]

                    save_attachments(media_by_child, category_lookup, user)
                    parent_category
                    category = Category.objects.get(id=parent_category.id)
                    serializer_new = CategorySerializer(instance=category)

                    if created_segregation and len(created_segregation) > 0:
                        print("New added Segregation ids ", created_segregation)
                        transaction.on_commit(
                            lambda: create_slots.delay(created_segregation)
                        )
                    if len(all_updated_segregations_with_skills) > 0:
                        # segregation_ids = [item['segregation_id'] for item in all_updated_segregations_with_skills]
                        safe_data_for_celery = []
                        for item in all_updated_segregations_with_skills:
                            safe_item = copy.deepcopy(item)
                            safe_item["previous_skills"] = list(
                                safe_item["previous_skills"]
                            )
                            safe_item["current_skills"] = list(
                                safe_item["current_skills"]
                            )
                            safe_item["new_skills"] = list(safe_item["new_skills"])
                            safe_item["deleted_skills"] = list(
                                safe_item["deleted_skills"]
                            )

                            safe_data_for_celery.append(safe_item)

                        append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills_of_segregation.delay(
                            safe_data_for_celery
                        )

                    return Response(
                        {
                            "details": CategoryResponse.CATEGORY_200_UPDATION,
                            "data": serializer_new.data,
                        },
                        status=status.HTTP_200_OK,
                    )

                except Exception as e:
                    transaction.set_rollback(True)
                    err_mess = clean_error_message(str(e))

                    return Response(
                        {"error": err_mess}, status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        try:

            category = self.get_object()
            if category.children.filter(is_active=True).count() > 0:
                raise Exception(
                    "This Category cannot be deleted as there are sub-categories associated with it."
                )

            else:
                category.is_active = False
                category.save()

                return Response(
                    {"details": CategoryResponse.CATEGORY_204_DELETION},
                    status=status.HTTP_204_NO_CONTENT,
                )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="job-categories",
        permission_classes=[AllowAny],
    )
    def get_categories(self, request):
        try:
            categories = Category.objects.filter(
                parent_category__isnull=True, is_active=True
            )
            search_term = request.query_params.get("search")
            if search_term:
                categories = categories.filter(
                    Q(name__icontains=search_term)
                    | Q(parent_category__name__icontains=search_term)
                    | Q(children__name__icontains=search_term)
                ).distinct()
            serializer = self.get_serializer(categories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"], url_path="job-sub-categories")
    def get_sub_categories(self, request):
        try:
            category_id = request.query_params.get("job_category_id")
            if not category_id:
                return Response(
                    {"error": CategoryResponse.CATEGORY_400_JOB_CATEGORY_ID},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            category = Category.objects.get(id=category_id, is_active=True)

            subcategories = category.children.all()
            search_term = request.query_params.get("search")
            if search_term:
                subcategories = subcategories.filter(
                    Q(name__icontains=search_term)
                    | Q(parent_category__name__icontains=search_term)
                )
            serializer = self.get_serializer(subcategories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Category.DoesNotExist:

            return Response(
                {"error": CategoryResponse.CATEGORY_404_NOT_FOUND},
                status=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["delete"], url_path="del-sub-categories")
    def del_sub_categories(self, request):
        try:
            sub_catgory_id = request.query_params.get("sub-category-id")
            sub_category = Category.objects.get(id=sub_catgory_id, is_active=True)

            if sub_category.SegregationType.filter(is_active=True).count() > 0:
                raise Exception(
                    "This Sub Category cannot be deleted as there are types associated with it."
                )

            jobs = get_jobs_against_sub_category(sub_catgory_id)
            if jobs.count() > 0:
                raise Exception(
                    "This type cannot be deleted as there are active or scheduled jobs associated with it."
                )
            else:

                sub_category.is_active = False
                sub_category.save()
                return Response(
                    {
                        "details": CategoryResponse.CATEGORY_SUB_CATEGORY_TYPE_204_DELETION
                    },
                    status=status.HTTP_204_NO_CONTENT,
                )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["delete"], url_path="del-type")
    def del_type(self, request):
        try:
            type_id = request.query_params.get("type-id")
            type = SegregationType.objects.get(id=type_id)

            jobs = get_jobs_by_type(type_id)
            if jobs.count() > 0:
                raise Exception(
                    "This type cannot be deleted as there are active or scheduled jobs associated with it."
                )
            else:
                type.is_active = False
                type.save()
                return Response(
                    {"details": CategoryResponse.CATEGORY_JOB_TYPE_204_DELETION},
                    status=status.HTTP_204_NO_CONTENT,
                )

        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)
