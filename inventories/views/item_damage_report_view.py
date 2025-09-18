from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from django.utils import timezone

from inventories.models import ItemDamageReport, Batch, ItemInstance
from inventories.serializers.item_damage_report_serializer import ItemDamageReportSerializer
from inventories.enums import ItemStatus, DamageSource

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
            damage_source = request.data.get("damage_source", DamageSource.WAREHOUSE_DAMAGE.value)
            notes = request.data.get("notes", "")
            media_urls = request.data.getlist("media_urls", [])
            
            if not batch_barcode:
                raise Exception("Batch barcode is required")
            
            if len(media_urls) > 3:
                raise Exception("You cannot upload more than 3 files")
            
            if damage_source not in [choice.value for choice in DamageSource]:
                valid_sources = [choice.value for choice in DamageSource]
                raise Exception(f"Invalid damage source. Valid options: {valid_sources}")
                
            batch = Batch.objects.filter(batch_number=batch_barcode).first()
            if not batch:
                raise Exception(f"Batch with barcode {batch_barcode} not found")
                
            unassigned_instances = ItemInstance.objects.filter(
                batch=batch, status=ItemStatus.UNASSIGNED.value
            )
            
            if unassigned_instances.count() == 0:
                raise Exception(f"No unassigned items available in batch {batch_barcode}")
            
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
            
            damage_report = ItemDamageReport(
                item_instance=damaged_instance,
                batch=batch,
                reported_by=coordinator,
                damage_source=damage_source,
                notes=notes
            )
            
            for i, url in enumerate(media_urls):
                if i == 0:
                    damage_report.media_url_1 = url
                elif i == 1:
                    damage_report.media_url_2 = url
                elif i == 2:
                    damage_report.media_url_3 = url
            
            damage_report.save()
            
            response = {
                "success": True,
                "message": "Item marked as damaged and damage report created",
                "batch_info": {
                    "batch_number": batch.batch_number,
                    "item_name": batch.item.name,
                    "total_quantity": batch.quantity,
                    "available_quantity": batch.get_available_quantity(),
                },
                "damaged_item": {
                    "id": damaged_instance.id,
                    "serial_number": str(damaged_instance.serial_number),
                    "status": damaged_instance.status,
                    "marked_at": damaged_instance.updated_at
                },
                "damage_report": {
                    "id": damage_report.id,
                    "damage_source": damage_report.damage_source,
                    "notes": damage_report.notes,
                    "reported_by": f"{coordinator.first_name} {coordinator.last_name}",
                    "media_urls": damage_report.get_media_urls(),
                    "marked_damaged": damage_report.marked_damaged
                }
            }
            return Response(response, status=status.HTTP_200_OK)
            
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["delete"],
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
            
            damage_report = ItemDamageReport.objects.filter(
                item_instance=undamaged_instance,
                unmarked_damaged__isnull=True
            ).first()
            
            if damage_report:
                damage_report.unmarked_damaged = timezone.now()
                damage_report.save()
            
            response = {
                "success": True,
                "message": "Item unmarked as damaged",
                "batch_info": {
                    "batch_number": batch.batch_number,
                    "item_name": batch.item.name,
                    "total_quantity": batch.quantity,
                    "available_quantity": batch.get_available_quantity(),
                },
                "undamaged_item": {
                    "id": undamaged_instance.id,
                    "serial_number": str(undamaged_instance.serial_number),
                    "status": undamaged_instance.status,
                    "unmarked_at": undamaged_instance.updated_at
                },
                "damage_report": {
                    "id": damage_report.id if damage_report else None,
                    "marked_damaged": damage_report.marked_damaged if damage_report else None,
                    "unmarked_damaged": damage_report.unmarked_damaged if damage_report else None,
                    "unmarked_by": f"{coordinator.first_name} {coordinator.last_name}"
                } if damage_report else None
            }
            return Response(response, status=status.HTTP_200_OK)
            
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
            damage_reports = ItemDamageReport.objects.filter(
                unmarked_damaged__isnull=True
            ).select_related('item_instance__batch__item', 'reported_by')
            
            serializer = ItemDamageReportSerializer(damage_reports, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
            
        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
