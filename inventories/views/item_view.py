from django.db.models import (
    Q,
    Sum,
    F,
    FloatField,
    ExpressionWrapper,
    FloatField,
    Value,
    Subquery,
    OuterRef,
    ExpressionWrapper,
)
from django.db.models.functions import Coalesce, Cast
from django_filters.rest_framework import DjangoFilterBackend

from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter

from inventories.models.batch import Batch
from inventories.models import Item, ItemCategory
from inventories.serializers import ItemSerializer
from inventories.filter_sets import ItemFilter
from inventories.models import Item
from inventories.serializers import ItemSerializer
from inventories.filter_sets import ItemFilter

from jobs.models.job import Job

from users.permissions import IsAdminOrWorkerHimself
from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.utils.serializers_utility import (
    clean_error_message,
    format_serializer_errors,
)
from users.pagination import CustomPagination


@require_module_access(Modules.INVENTORY)
class ItemViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend]
    filterset_class = ItemFilter
    pagination_class = CustomPagination
    search_fields = ["name", "batches__batch_number", "barcode"]
    skip_module_access_actions = ["get-items-against-job"]

    def create(self, request, *args, **kwargs):
        try:
            request_data = request.POST.copy()
            print("Incoming skill_set:", request.data.get("skill_set"))

            if request_data.get("image", None) == "":
                request_data["image"] = None
            category_name = request_data.get("category", None)
            if category_name:
                request_data.pop("category")
                category, _ = ItemCategory.objects.get_or_create(name=category_name)
                request_data["category"] = category.id
            else:
                raise Exception("Category is required")

            serializer = self.get_serializer(data=request_data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    def partial_update(self, request, *args, **kwargs):
        try:
            item = self.get_object()
            request_data = request.POST.copy()
            if request_data.get("image", None) == "":
                request_data["image"] = None
            serializer = self.get_serializer(item, data=request_data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                raise Exception(format_serializer_errors(serializer=serializer))
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response(
                {"error": f"{err_message}"}, status=status.HTTP_400_BAD_REQUEST
            )

    @action(
        detail=False,
        methods=["get"],
        url_path="get-items-against-job",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def get_items_against_job(self, request):
        try:
            job_id = request.query_params.get("job_id", None)
            search_query = request.query_params.get("search", "").strip()

            if job_id:

                job = Job.objects.get(id=int(job_id))
            else:
                raise Exception("Job not found")

            job_skills = job.segregation_type.skills.all()

            items = (
                Item.objects.filter(skill_set__in=job_skills).distinct().order_by("id")
            )
            items = [item for item in items if item.get_available_quantity() != 0]

            if search_query:
                batch_quantity_subquery = (
                    Batch.objects.filter(item=OuterRef("pk"))
                    .values("item")
                    .annotate(total_qty=Sum("quantity"))
                    .values("total_qty")[:1]
                )

                queryset = (
                    Item.objects.filter(skill_set__in=job_skills)
                    .distinct()
                    .order_by("id")
                    .annotate(
                        total_quantity=Coalesce(Subquery(batch_quantity_subquery), 0)
                    )
                )

                queryset = queryset.annotate(
                    first_batch_purchase_price=Coalesce(
                        Subquery(
                            Batch.objects.filter(item=OuterRef("pk")).values(
                                "purchase_price"
                            )[:1]
                        ),
                        Cast(Value(0), FloatField()),
                    ),
                    first_batch_markup=Coalesce(
                        Subquery(
                            Batch.objects.filter(item=OuterRef("pk")).values("markup")[
                                :1
                            ]
                        ),
                        Cast(Value(0), FloatField()),
                    ),
                    calculated_price=ExpressionWrapper(
                        Cast(F("first_batch_purchase_price"), FloatField())
                        + (
                            Cast(F("first_batch_purchase_price"), FloatField())
                            * Cast(F("first_batch_markup"), FloatField())
                            / 100
                        ),
                        output_field=FloatField(),
                    ),
                )

                items = queryset.filter(
                    Q(name__icontains=search_query)
                    | Q(calculated_price__icontains=search_query)
                    | Q(total_quantity__icontains=search_query)
                )

            page = self.paginate_queryset(items)
            if page is not None:
                serializer = ItemSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = ItemSerializer(items, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="get-available-quantity-against-barcode",
        permission_classes=[IsAdminOrWorkerHimself],
    )
    def get_available_quantity_against_barcode(self, request):
        try:
            barcode = request.query_params.get("barcode", None)
            item_id = request.query_params.get("item_id", None)
            batch = Batch.objects.filter(batch_number=barcode, item__id=item_id).first()
            if batch:
                quantity = batch.get_available_quantity()
                response = {"available_quantity": quantity}

                return Response(response, status=status.HTTP_200_OK)
            else:
                raise Exception("Batch not found")
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
