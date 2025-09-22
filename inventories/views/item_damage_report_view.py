from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Q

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
from users.pagination import CustomPagination
from jobs.utils.request_utility import validate_request_keys


@require_module_access(Modules.INVENTORY)
class ItemDamageReportViewSet(viewsets.ModelViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]
    queryset = ItemDamageReport.objects.all()
    serializer_class = ItemDamageReportSerializer
    pagination_class = CustomPagination

    @action(
        detail=False,
        methods=["post"],
        url_path="mark-by-barcode",
    )
    def mark_damaged_by_barcode(self, request):
        try:
            validate_request_keys(
                request.data,
                required_keys=["batch_barcode", "damage_source"],
                optional_keys=["notes", "media_urls"],
            )

            batch_barcode = request.data.get("batch_barcode")
            damage_source = request.data.get("damage_source")
            notes = request.data.get("notes", "")
            media_urls = request.data.getlist("media_urls", [])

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

            damaged_instance = unassigned_instances.first()

            damage_report_data = {
                'item_instance': damaged_instance.id,
                'damage_source': damage_source,
                'notes': notes,
            }

            serializer = ItemDamageReportSerializer(
                data=damage_report_data, context=self.get_serializer_context()
            )
            if serializer.is_valid():
                with transaction.atomic():
                    try:
                        damaged_instance.status = ItemStatus.DAMAGED.value
                        damaged_instance.save()

                        batch.quantity -= 1
                        batch.save()

                        damage_report = serializer.save(
                            reported_by=getattr(request.user, 'coordinator', None),
                            status=DamageStatus.DAMAGED.value,
                        )

                        damage_report.save_with_user(user=request.user)

                        content_type = ContentType.objects.get_for_model(
                            ItemDamageReport
                        )
                        for media_url in media_urls:
                            Media.objects.create(
                                content_type=content_type,
                                object_id=damage_report.id,
                                oss_object_key=media_url,
                                upload_by=request.user,
                                metadata={"url": media_url, "type": "external_url"},
                            )

                        response_serializer = ItemDamageReportSerializer(
                            damage_report, context=self.get_serializer_context()
                        )
                        return Response(
                            response_serializer.data, status=status.HTTP_200_OK
                        )

                    except Exception as e:
                        transaction.set_rollback(True)
                        raise e
            else:
                raise Exception(format_serializer_errors(serializer=serializer))

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["patch"],
        url_path="unmark-by-barcode",
    )
    def unmark_damaged_by_barcode(self, request):
        try:
            validate_request_keys(
                request.data, required_keys=["batch_barcode"], optional_keys=[]
            )

            batch_barcode = request.data.get("batch_barcode")

            batch = Batch.objects.filter(batch_number=batch_barcode).first()
            if not batch:
                raise Exception(f"Batch with barcode {batch_barcode} not found")

            damaged_instances = ItemInstance.objects.filter(
                batch=batch, status=ItemStatus.DAMAGED.value
            )

            if damaged_instances.count() == 0:
                raise Exception(f"No damaged items found in batch {batch_barcode}")

            undamaged_instance = damaged_instances.first()

            unmark_data = {
                'status': DamageStatus.UNDAMAGED.value,
            }

            damage_report = (
                ItemDamageReport.objects.filter(
                    item_instance=undamaged_instance,
                    status=DamageStatus.DAMAGED.value,
                )
                .order_by('-created_at')
                .first()
            )

            if damage_report:
                serializer = ItemDamageReportSerializer(
                    damage_report,
                    data=unmark_data,
                    partial=True,
                    context=self.get_serializer_context(),
                )
                if serializer.is_valid():
                    with transaction.atomic():
                        try:
                            undamaged_instance.status = ItemStatus.UNASSIGNED.value
                            undamaged_instance.save()

                            batch.quantity += 1
                            batch.save()

                            updated_damage_report = serializer.save()
                            updated_damage_report.save_with_user(user=request.user)

                            response_serializer = ItemDamageReportSerializer(
                                updated_damage_report,
                                context=self.get_serializer_context(),
                            )
                            return Response(
                                response_serializer.data, status=status.HTTP_200_OK
                            )

                        except Exception as e:
                            transaction.set_rollback(True)
                            raise e
                else:
                    raise Exception(format_serializer_errors(serializer=serializer))
            else:
                return Response({}, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["get"],
        url_path="list",
    )
    def get_damaged_inventory_list(self, request):
        try:
            search_query = request.query_params.get('search', '').strip()
            damage_source_filter = request.query_params.get('damage_source', '').strip()

            damage_reports = (
                ItemDamageReport.objects.filter(status=DamageStatus.DAMAGED.value)
                .select_related('item_instance__batch__item', 'reported_by')
                .prefetch_related('media_attachments')
            )

            if search_query:
                damage_reports = damage_reports.filter(
                    Q(item_instance__batch__item__name__icontains=search_query)
                    | Q(item_instance__batch__batch_number__icontains=search_query)
                )

            if damage_source_filter:
                damage_reports = damage_reports.filter(damage_source=damage_source_filter)

            # Apply pagination
            page = self.paginate_queryset(damage_reports)
            if page is not None:
                serializer = ItemDamageReportSerializer(page, many=True, context=self.get_serializer_context())
                return self.get_paginated_response(serializer.data)

            serializer = ItemDamageReportSerializer(damage_reports, many=True, context=self.get_serializer_context())
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)

    @action(
        detail=False,
        methods=["patch"],
        url_path="update-report",
    )
    def update_damage_report(self, request):
        try:
            validate_request_keys(
                request.data,
                required_keys=["report_id"],
                optional_keys=["damage_source", "notes", "media_urls"],
            )

            report_id = request.data.get("report_id")
            damage_source = request.data.get("damage_source")
            notes = request.data.get("notes")
            media_urls = request.data.getlist("media_urls", [])

            try:
                damage_report = ItemDamageReport.objects.get(id=report_id)
            except ItemDamageReport.DoesNotExist:
                raise Exception(f"Damage report with ID {report_id} not found")

            if damage_report.status != DamageStatus.DAMAGED.value:
                raise Exception(
                    "Cannot update damage report. Only reports with 'DAMAGED' status can be edited"
                )

            if damage_source and damage_source not in DamageSource:
                valid_sources = [source.value for source in DamageSource]
                raise Exception(
                    f"Invalid damage source. Valid options: {valid_sources}"
                )

            if len(media_urls) > 3:
                raise Exception("You cannot have more than 3 media URLs")

            update_data = {}
            if damage_source:
                update_data['damage_source'] = damage_source
            if notes is not None:
                update_data['notes'] = notes

            serializer = ItemDamageReportSerializer(
                damage_report,
                data=update_data,
                partial=True,
                context=self.get_serializer_context(),
            )
            if serializer.is_valid():
                with transaction.atomic():
                    try:
                        updated_damage_report = serializer.save()

                        if media_urls:
                            content_type = ContentType.objects.get_for_model(
                                ItemDamageReport
                            )
                            Media.objects.filter(
                                content_type=content_type,
                                object_id=updated_damage_report.id,
                            ).delete()

                            for media_url in media_urls:
                                Media.objects.create(
                                    content_type=content_type,
                                    object_id=updated_damage_report.id,
                                    oss_object_key=media_url,
                                    upload_by=request.user,
                                    metadata={"url": media_url, "type": "external_url"},
                                )

                        updated_damage_report.save_with_user(user=request.user)

                        response_serializer = ItemDamageReportSerializer(
                            updated_damage_report, context=self.get_serializer_context()
                        )
                        return Response(
                            response_serializer.data, status=status.HTTP_200_OK
                        )

                    except Exception as e:
                        transaction.set_rollback(True)
                        raise e
            else:
                raise Exception(format_serializer_errors(serializer=serializer))

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
