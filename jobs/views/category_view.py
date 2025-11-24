from django.forms import ValidationError
from django.db import transaction
from django.db.models import Q
import copy
import os
from django.contrib.auth.models import AnonymousUser
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from users.decorators.module_access_decorators import require_module_access
from users.permissions import (
    IsAdminOrSuperAdmin,
    IsClient,
    IsAdminOrCoordinatorOrActiveClient,
    IsAdminOrWorkerHimself,
)
from jobs.utils.job_utility import get_recommended_subcategories
from jobs.utils import (
    create_slots,
    get_jobs_against_category,
    delete_sub_category,
    delete_type,
    validate_request_keys,
    save_attachments,
    parse_nested_querydict,
    extract_deleted_ids,
    delete_attachments,
    append_and_delete_employee_in_segregations_based_on_added_or_deleted_skills_of_segregation,
    is_valid_structure,
    toggle_children_and_segregations,
    toggle_sub_category_status,
)
from jobs.enums import JobType, CategoryTypes, CategoryResponse
from jobs.models import Category, CategoryType, CategoryUnitPrice, SegregationType
from jobs.serializers import CategorySerializer, SegregationTypeSerializer
from jobs.tasks.category_initalization_task import process_category_csv


from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.enums import DeliveryWorkerSkill, UserTypes
from users.models import Skill
from users.pagination import CustomPagination
from users.permissions.user_permission import Modules
from users.utils import format_serializer_errors, get_user_from_token
from users.utils.serializers_utility import clean_error_message


@require_module_access(Modules.JOB)
class CategoryViewSet(ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    # queryset = Category.objects.filter(is_active=True)
    filter_backends = [DjangoFilterBackend, SearchFilter]
    search_fields = ["name", "parent_category__name"]
    serializer_class = CategorySerializer
    pagination_class = CustomPagination
    skip_module_access_actions = [
        "list",
        "job-categories",
        "get-active-categories",
        "valid-segregation-and-categories",
    ]

    def get_queryset(self):
        queryset = Category.objects.all()
        user = self.request.user

        if (
            not user
            or isinstance(user, AnonymousUser)
            or not hasattr(user, UserTypes.COORDINATOR)
        ):
            queryset = queryset.filter(is_active=True)

        return queryset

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
                        category = Category.objects.get(name__iexact=data["name"])
                        if not category.is_active:
                            raise Exception(
                                f"The category '{category.name}' is currently inactive. Updates are not allowed."
                            )

                    except Category.DoesNotExist:
                        category_data = {
                            "name": data["name"],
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
                            "name": child["name"],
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
                                    "name": type["name"],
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
                        # create_slots(created_segregation)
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
                    if not category.is_active:
                        raise Exception(
                            f"The category '{category.name}' is currently inactive. Updates are not allowed."
                        )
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
                            if (
                                not sub_category.is_active
                                or sub_category.parent_category.is_active == False
                            ):
                                raise Exception(
                                    f"Updates are not allowed because the sub-category '{sub_category.name}' "
                                    f"and/or its parent category '{sub_category.parent_category.name}' is inactive."
                                )
                            sub_category.name = child["name"].lower()
                            sub_category.description = child["description"]
                            sub_category.save()
                            category_lookup[str(i)] = sub_category
                            delete_attachments(sub_category)
                        else:
                            sub_category = {
                                "name": child["name"],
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
                                if (
                                    not seggregation_type.is_active
                                    or seggregation_type.category.is_active == False
                                    or seggregation_type.category.parent_category.is_active
                                    == False
                                ):
                                    raise Exception(
                                        f"Updates are not allowed because the segregation type '{seggregation_type.name}' "
                                        f"and/or its parent category  is inactive."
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

                                seggregation_type.name = type["name"]
                                seggregation_type.price_per_unit.set([price])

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
                                    "name": type["name"],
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

                    for items in seggregation_type_ids_to_delete:
                        if items:
                            for instance in items:

                                segregation_type_id = instance
                                try:
                                    segregation_type = SegregationType.objects.get(
                                        id=segregation_type_id
                                    )

                                    # Skip if its category is already going to be deleted.
                                    if (
                                        segregation_type.category_id
                                        in sub_category_ids_to_delete
                                    ):
                                        continue

                                    delete_type(segregation_type)
                                    print(
                                        f"Deleted segregation type with ID: {segregation_type_id}"
                                    )
                                except Exception as e:
                                    print(
                                        f"Segregation type with ID {segregation_type_id} does not exist."
                                    )

                    for id in sub_category_ids_to_delete:
                        try:
                            sub_category = Category.objects.get(id=id)
                            delete_sub_category(sub_category=sub_category)
                        except Exception as e:
                            print(f"Sub Category with ID {id} does not exist.")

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

            if category.category_type.name != CategoryTypes.JOB_CATEGORY:
                raise Exception(f" {category.name } is not a Category.")
            job_count = get_jobs_against_category(category.id).count()
            if job_count > 0:
                raise Exception(
                    f"This Category cannot be deleted as there {job_count}  jobs associated with it."
                )

            else:
                category.delete()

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
            user = get_user_from_token(request)
            categories = Category.objects.filter(
                parent_category__isnull=True,
            )
            if (
                not user
                or isinstance(user, AnonymousUser)
                or not hasattr(user, UserTypes.COORDINATOR)
            ):
                categories = categories.filter(is_active=True)
            search_term = request.query_params.get("search")
            if search_term:
                categories = categories.filter(
                    Q(name__icontains=search_term)
                    | Q(parent_category__name__icontains=search_term)
                    | Q(children__name__icontains=search_term)
                ).distinct()
            page = self.paginate_queryset(categories)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = self.get_serializer(categories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="job-sub-categories",
        permission_classes=[AllowAny],
    )
    def get_sub_categories(self, request):
        try:
            subcategories = Category.objects.filter(
                is_active=True, parent_category__isnull=False
            )

            search_term = request.query_params.get("search")
            if search_term:
                subcategories = subcategories.filter(
                    Q(name__icontains=search_term)
                    | Q(parent_category__name__icontains=search_term)
                )
            page = self.paginate_queryset(subcategories)
            if page is not None:
                serializer = self.get_serializer(page, many=True)
                return self.get_paginated_response(serializer.data)
            serializer = self.get_serializer(subcategories, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["delete"], url_path="del-sub-categories")
    def del_sub_categories(self, request, pk=None):
        try:
            sub_category_id = request.query_params.get("sub-category-id")

            sub_category = Category.objects.get(id=sub_category_id)

            if sub_category.category_type.name != CategoryTypes.JOB_SUB_CATEGORY:
                raise Exception(f"{sub_category.name}  is not a Sub-Category.")

            else:

                delete_sub_category(sub_category)

            return Response(
                {"details": CategoryResponse.CATEGORY_SUB_CATEGORY_TYPE_204_DELETION},
                status=status.HTTP_204_NO_CONTENT,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["delete"], url_path="del-type")
    def del_type(self, request, pk=None):
        try:
            type_id = request.query_params.get("type-id")
            segregation_type = SegregationType.objects.get(id=type_id)

            delete_type(segregation_type)

            return Response(
                {"details": CategoryResponse.CATEGORY_JOB_TYPE_204_DELETION},
                status=status.HTTP_204_NO_CONTENT,
            )

        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["patch"], url_path="disable-or-enable-category")
    def disable_or_enable_category(self, request, pk=None):
        try:
            category = self.get_object()

            validate_request_keys(request.data)

            if category.category_type.name != CategoryTypes.JOB_CATEGORY:
                raise Exception(f" {category.name } is not a Category.")

            new_status = not category.is_active
            category.is_active = new_status
            category.save(update_fields=["is_active"])

            # Apply the same status to children and segregations
            toggle_children_and_segregations(category, new_status)

            if new_status:
                segregration_type_ids = list(
                    SegregationType.objects.filter(
                        category__parent_category=category
                    ).values_list('id', flat=True)
                )
                if segregration_type_ids:
                    create_slots.delay(segregration_type_ids)

            return Response(
                {"details": CategoryResponse.CATEGORY_201_STATUS_UPDATED},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["patch"], url_path="disable-or-enable-sub-category")
    def disable_or_enable_sub_category(self, request, pk=None):
        try:
            # import pdb; pdb.set_trace()
            category = self.get_object()
            new_status = not category.is_active

            validate_request_keys(request.data)

            if category.category_type.name != CategoryTypes.JOB_SUB_CATEGORY:
                raise Exception(f" {category.name } is not a Sub Category.")

            toggle_sub_category_status(category, status=not category.is_active)

            if new_status:
                segregration_type_ids = list(
                    SegregationType.objects.filter(category=category).values_list(
                        'id', flat=True
                    )
                )
                if segregration_type_ids:
                    create_slots.delay(segregration_type_ids)

            return Response(
                {"details": CategoryResponse.CATEGORY_SUB_CATEGORY_201_STATUS_UPDATED},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["patch"], url_path="disable-or-enable-type")
    def disable_or_enable_type(self, request, pk=None):
        try:
            validate_request_keys(request.data)
            segregation_type_id = request.query_params.get("type_id", None)

            if segregation_type_id:
                segregation_type = SegregationType.objects.get(id=segregation_type_id)
            new_status = not segregation_type.is_active

            if not new_status and segregation_type.is_only_in_hierarchy():
                toggle_sub_category_status(segregation_type.category, status=new_status)

            segregation_type.is_active = new_status
            segregation_type.save(update_fields=["is_active"])

            if new_status:
                create_slots.delay([segregation_type_id])

            return Response(
                {
                    "details": CategoryResponse.CATEGORY_SUB_CATEGORY_TYPE_201_STATUS_UPDATED
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-active-categories",
    )
    def get_active_categories(self, request):

        try:
            categories = categories = Category.objects.filter(
                parent_category__isnull=True, is_active=True
            )

            serializer = self.get_serializer(
                categories, many=True, context={"is_active": True}
            )
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_mess = clean_error_message(str(e))
            return Response({"error": err_mess}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="valid-segregation-and-categories",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def get_valid_segregation_and_categories(self, request, pk=None):
        try:
            job_id = request.query_params.get("job_id")
            if not job_id:
                raise ValueError("job_id is required")

            from jobs.models import Job

            job = Job.objects.get(id=job_id)

            employee_count = (
                job.segregation_type.no_of_employees
                if job.segregation_type.job_type == JobType.FIXED
                else job.no_of_employees
            )
            common_skills = set(
                job.segregation_type.skills.values_list("id", flat=True)
            )

            top_categories = Category.objects.filter(
                parent_category__isnull=True, is_active=True
            ).prefetch_related("children__SegregationType", "children")

            valid_categories = []

            for category in top_categories:
                has_valid_subcategory = False
                for child in category.children.all():

                    matching_segregations = child.SegregationType.filter(
                        skills__id__in=common_skills, is_active=True
                    ).distinct()
                    if matching_segregations.exists():
                        has_valid_subcategory = True
                        break
                if has_valid_subcategory:
                    valid_categories.append(category)

            serializer = self.get_serializer(
                valid_categories,
                many=True,
                context={
                    "request": request,
                    "common_skills": common_skills,
                    "employee_count": employee_count,
                },
            )

            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=True,
        methods=["patch"],
        url_path="disable-or-enable-popular",
        permission_classes=[IsAdminOrSuperAdmin],
    )
    def toggle_popular(self, request, pk=None):
        try:
            category = self.get_object()

            if category.parent_category is None:
                return Response(
                    {"error": "Popular status can only be toggled for sub-categories."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not category.is_active:
                return Response(
                    {"error": "Cannot modify popular status of inactive categories."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            category.is_popular = not category.is_popular
            category.save(update_fields=["is_popular"])

            serializer = self.get_serializer(category)
            return Response(
                {
                    "details": "Category popularity updated successfully.",
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="popular-services",
        permission_classes=[IsAdminOrCoordinatorOrActiveClient],
    )
    def popular_services(self, request):
        try:
            popular_subcategories = (
                Category.objects.filter(
                    is_active=True,
                    is_popular=True,
                    parent_category__isnull=False,
                    parent_category__is_active=True,
                )
                .select_related("category_type", "parent_category")
                .order_by("name")
            )

            result = []
            for subcategory in popular_subcategories:
                subcategory_data = self.get_serializer(subcategory).data
                result.append(subcategory_data)

            return Response(result, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="reordered-services",
        permission_classes=[IsAuthenticated, IsClient],
    )
    def recommended_subcategories(self, request):
        try:
            client_id = request.user.id
            limit = int(request.query_params.get("limit", 10))

            recommendations = get_recommended_subcategories(client_id, limit)

            if not recommendations:
                return Response(
                    {"message": "You have no previous orders yet."},
                    status=status.HTTP_200_OK,
                )

            serialized_data = CategorySerializer(
                recommendations["data"], many=True, context={"request": request}
            ).data

            return Response({"data": serialized_data}, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["post"],
        url_path="bulk-create-categories",
        url_name="bulk-create-categories",
        parser_classes=[MultiPartParser],
    )
    def bulk_create_serviceproviders(self, request, *args, **kwargs):
        """
        Handles bulk service provider creation via CSV/XLS/XLSX upload.
        """
        try:
            sheet_file = request.FILES.get("sheet")
            if not sheet_file:
                return Response(
                    {"detail": "Sheet file is required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            allowed_extensions = [".csv", ".xls", ".xlsx"]
            file_extension = os.path.splitext(sheet_file.name)[1].lower()

            if file_extension not in allowed_extensions:
                return Response(
                    {
                        "detail": f"Invalid file format. Allowed types: {', '.join(allowed_extensions)}"
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            file_path = f"/tmp/{sheet_file.name}"
            with open(file_path, "wb") as temp_file:
                for chunk in sheet_file.chunks():
                    temp_file.write(chunk)

            task = process_category_csv.delay(file_path)

            return Response(
                {
                    "details": "Bulk category creation initiated",
                    "data": {"task_id": task.id},
                },
                status=status.HTTP_202_ACCEPTED,
            )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
