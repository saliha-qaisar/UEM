from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType

from inventories.models import ItemDamageReport, Batch, ItemInstance
from inventories.serializers.item_damage_report_serializer import (
    ItemDamageReportSerializer,
)
from inventories.enums import ItemStatus, DamageSource, DamageStatus
from jobs.models.media import Media

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.utils import format_serializer_errors, clean_error_message


@require_module_access(Modules.INVENTORY)
class ItemDamageReportViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemDamageReport.objects.all()
    serializer_class = ItemDamageReportSerializer

    @action(
        detail=False,
        methods=["post"],
        url_path="mark-by-barcode",
        permission_classes=[IsAuthenticated],
    )
    def mark_damaged_by_barcode(self, request):
        try:
            batch_barcode = request.data.get("batch_barcode", None)
            damage_source = request.data.get("damage_source", None)
            notes = request.data.get("notes", "")
            media_urls = request.data.getlist("media_urls", [])

            if not batch_barcode:
                raise Exception("Batch barcode is required")

            if len(media_urls) > 3:
                raise Exception("You cannot upload more than 3 files")

            if damage_source not in DamageSource:
                valid_sources = [source.value for source in DamageSource]
                raise Exception(
                    f"Invalid damage source. Valid options: {valid_sources}"
                )

            batch = Batch.objects.filter(batch_number=batch_barcode).first()
            if not batch:
                raise Exception(f"Batch with barcode {batch_barcode} not found")

            unassigned_instances = ItemInstance.objects.filter(
                batch=batch, status=ItemStatus.UNASSIGNED.value
            )

            if unassigned_instances.count() == 0:
                raise Exception(
                    f"No unassigned items available in batch {batch_barcode}"
                )

            coordinator = None
            if hasattr(request.user, "coordinator"):
                coordinator = request.user.coordinator
            else:
                raise Exception("Only coordinators can mark items as damaged")

            damaged_instance = unassigned_instances.first()

            damaged_instance.status = ItemStatus.DAMAGED.value
            damaged_instance.save()

            batch.quantity -= 1
            batch.save()

            damage_report = ItemDamageReport.objects.create(
                item_instance=damaged_instance,
                damage_source=damage_source,
                reported_by=coordinator,
                notes=notes,
                status=DamageStatus.DAMAGED.value,
            )

            damage_report.save_with_user(user=request.user)

            content_type = ContentType.objects.get_for_model(ItemDamageReport)
            for media_url in media_urls:
                Media.objects.create(
                    content_type=content_type,
                    object_id=damage_report.id,
                    oss_object_key=media_url,
                    upload_by=request.user,
                    metadata={"url": media_url, "type": "external_url"},
                )
            serializer = ItemDamageReportSerializer(damage_report)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["patch"],
        url_path="unmark-by-barcode",
        permission_classes=[IsAuthenticated],
    )
    def unmark_damaged_by_barcode(self, request):
        try:
            batch_barcode = request.data.get("batch_barcode", None)

            if not batch_barcode:
                raise Exception("Batch barcode is required")

            batch = Batch.objects.filter(batch_number=batch_barcode).first()
            if not batch:
                raise Exception(f"Batch with barcode {batch_barcode} not found")

            damaged_instances = ItemInstance.objects.filter(
                batch=batch, status=ItemStatus.DAMAGED.value
            )

            if damaged_instances.count() == 0:
                raise Exception(f"No damaged items found in batch {batch_barcode}")

            coordinator = None
            if hasattr(request.user, "coordinator"):
                coordinator = request.user.coordinator
            else:
                raise Exception("Only coordinators can unmark items as damaged")

            undamaged_instance = damaged_instances.first()

            undamaged_instance.status = ItemStatus.UNASSIGNED.value
            undamaged_instance.save()

            batch.quantity += 1
            batch.save()

            damage_report = (
                ItemDamageReport.objects.filter(
                    item_instance=undamaged_instance, status=DamageStatus.DAMAGED.value
                )
                .order_by('-created_at')
                .first()
            )

            if damage_report:
                damage_report.status = DamageStatus.UNDAMAGED.value
                damage_report.save_with_user(user=request.user)

                serializer = ItemDamageReportSerializer(damage_report)
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                return Response({}, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="list",
        permission_classes=[IsAuthenticated],
    )
    def get_damaged_inventory_list(self, request):
        try:
            damage_reports = (
                ItemDamageReport.objects.filter(status=DamageStatus.DAMAGED.value)
                .select_related('item_instance__batch__item', 'reported_by')
                .prefetch_related('media_attachments')
            )

            serializer = ItemDamageReportSerializer(damage_reports, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
