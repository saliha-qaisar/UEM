from rest_framework import status
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from users.authentications.logged_in_authentication import UserLoggedInAuthentication
from users.decorators.module_access_decorators import require_module_access
from users.permissions.user_permission import Modules
from users.utils.analytical_dashboard_utils import (
    get_jobs_metrics,
    get_subscriptions_metrics,
    get_active_workers_today_metrics,
    get_assigned_workers_metrics,
    get_inventory_assigned_metrics,
    get_leaves_metrics,
    get_disputes_metrics,
    get_jobs_area_chart_metrics,
    get_payment_metrics,
    get_payment_metrics_chart_metrics,
    get_subscriptions_donut_chart_metrics,
)
from users.utils.serializers_utility import clean_error_message


@require_module_access(Modules.ANANLYTICAL_DASHBOARD)
class DashboardViewSet(ViewSet):
    authentication_classes = [UserLoggedInAuthentication]
    permission_classes = [IsAuthenticated]

    def list(self, request):
        try:
            range_key = request.query_params.get("range", "today")
            location_id = request.query_params.get("location_id")
            service_id = request.query_params.get("service_id")

            location_id = int(location_id) if location_id else None
            service_id = int(service_id) if service_id else None
            jobs = get_jobs_metrics(range_key, location_id, service_id)
            subs = get_subscriptions_metrics(range_key, location_id, service_id)
            active_workers = get_active_workers_today_metrics(location_id, service_id)
            assigned_workers = get_assigned_workers_metrics(
                range_key, location_id, service_id
            )
            inventory_assigned = get_inventory_assigned_metrics(
                range_key, location_id, service_id
            )
            leaves = get_leaves_metrics(range_key, location_id, service_id)
            disputes = get_disputes_metrics(range_key, location_id, service_id)
            payment_metrics = get_payment_metrics(range_key, location_id, service_id)
            subscription_donut_chart_metrics = get_subscriptions_donut_chart_metrics(
                range_key, location_id, service_id
            )
            job_chart = get_jobs_area_chart_metrics(range_key, location_id, service_id)
            payment_charts = get_payment_metrics_chart_metrics(
                range_key, location_id, service_id
            )

            return Response(
                {
                    "details": "Successfully fetched Analytical dashboard data",
                    "data": {
                        "jobs": jobs,
                        "subscriptions": subs,
                        "active_workers": active_workers,
                        "assigned_workers": assigned_workers,
                        "leaves": leaves,
                        "jobs_area_chart": job_chart,
                        "inventory_assigned": inventory_assigned,
                        "disputes": disputes,
                        "payment_metrics": payment_metrics,
                        "payment_chart": payment_charts,
                        "subscription_donut_chart": subscription_donut_chart_metrics,
                    },
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            err_message = clean_error_message(str(e))
            return Response({"error": err_message}, status=status.HTTP_400_BAD_REQUEST)
