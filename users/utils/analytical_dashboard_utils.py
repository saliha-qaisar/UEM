from datetime import date, datetime, timedelta
from math import radians, cos, sin, asin, sqrt, ceil
from django.utils import timezone

from django.db.models import (
    Exists,
    OuterRef,
    F,
    Count,
    Sum,
    Case,
    When,
    IntegerField,
    Q,
    Func,
    Value,
    ExpressionWrapper,
    DateTimeField,
    CharField,
)
from django.db.models.functions import TruncHour, Cast, Concat
from django.db.models.functions import (
    Coalesce,
    TruncHour,
    TruncDate,
    TruncWeek,
    TruncMonth,
    ExtractMinute,
    Floor,
)
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.db.models import PointField
from django.contrib.gis.measure import D
from django.contrib.gis.geos import Point
from django.utils.timezone import now

from inventories.enums.item_assignment_status import ItemAssignmentStatus
from jobs.enums.invoices_status import InvoiceStatus
from users.constants import DATE_RANGES
from users.enums.availed_leaves_status import AvailedLeavesStatus
from users.models import ServiceLocation, Employee, AvailedLeave

from jobs.models import Job, Package, JobEmployee, Dispute, Invoice
from jobs.enums import JobStatus, PackageStatus, DisputeStatus

from inventories.models import ItemAssignment


class MakePoint(Func):
    function = "ST_MakePoint"
    output_field = PointField()


def haversine(lat1, lon1, lat2, lon2):
    """
    Returns distance (in kilometers) between two lat/lon points.
    """

    R = 6371  # Earth radius in km
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    return 2 * R * asin(sqrt(a))


def resolve_date_range(range_key):
    getter = DATE_RANGES.get(range_key or "today") or DATE_RANGES["today"]
    return getter()


from datetime import datetime, timedelta
from math import ceil
from django.db.models import F, ExpressionWrapper, DateTimeField
from django.db.models.functions import (
    TruncMinute,
    TruncDate,
    TruncWeek,
    TruncMonth,
    Cast,
)

# class TruncQuarterHour(ExpressionWrapper):
#     """
#     Custom truncation that rounds a datetime down to the nearest 15-minute block.
#     Works safely in Django ORM for PostgreSQL.
#     """
#     def __init__(self, expression):
#         quarter_expr = ExpressionWrapper(
#             TruncHour(expression)
#             + (Floor(ExtractMinute(expression) / 15) * 15) * timedelta(minutes=1),
#             output_field=DateTimeField(),
#         )
#         super().__init__(quarter_expr, output_field=DateTimeField())


def get_jobs_within_service_location(jobs, location_id):
    service_location = ServiceLocation.objects.get(id=location_id)

    filtered_jobs = []
    for job in jobs:
        distance = haversine(
            service_location.location.x,
            service_location.location.y,
            job.latitude,
            job.longitude,
        )
        if distance <= service_location.radius_km:
            filtered_jobs.append(job)

    return filtered_jobs


def restrict_by_service_location(qs, service_location_id: int | None):
    """
    Restrict Jobs to those within the selected ServiceLocation radius.
    Uses GIS distance calculation between Job (longitude, latitude)
    and ServiceLocation center point.
    """
    if not service_location_id:
        return qs

    service_location = ServiceLocation.objects.filter(
        id=service_location_id, is_active=True
    ).first()

    if not service_location:
        return qs

    sl_qs = (
        Job.objects.annotate(
            distance=Distance(
                MakePoint(F("longitude"), F("latitude")),
                service_location.location,
            )
        )
        .filter(distance__lte=service_location.radius_km * 1000)
        .filter(pk=OuterRef("pk"))
    )

    return qs.filter(Exists(sl_qs))


def get_jobs_metrics(range_key, location_id=None, service_id=None):

    start, end = resolve_date_range(range_key)

    qs = Job.objects.select_related("segregation_type").filter(
        Q(booking__date__range=(start, end)) | Q(booking__date__gt=now().date())
    )

    if service_id:
        qs = qs.filter(segregation_type_id=service_id)
    if location_id:

        qs = restrict_by_service_location(qs, location_id)

    agg = qs.aggregate(
        total=Coalesce(Count("id", distinct=True), Value(0)),
        pending_scheduling=Coalesce(
            Sum(
                Case(
                    When(
                        status__in=[
                            JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value,
                            JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                            JobStatus.PENDING_SCHEDULING.value,
                            JobStatus.ESCALATED_TO_COORDINATOR.value,
                        ],
                        then=1,
                    ),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),
        ),
        scheduled=Coalesce(
            Sum(
                Case(
                    When(
                        status__in=[
                            JobStatus.EMPLOYEE_ACCEPTED.value,
                            JobStatus.EMPLOYEE_ARRIVING.value,
                        ],
                        then=1,
                    ),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),
        ),
        in_progress=Coalesce(
            Sum(
                Case(
                    When(status=JobStatus.IN_PROGRESS.value, then=1),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),
        ),
        completed=Coalesce(
            Sum(
                Case(
                    When(status=JobStatus.COMPLETED.value, then=1),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),
        ),
        cancelled=Coalesce(
            Sum(
                Case(
                    When(status=JobStatus.CANCELLED.value, then=1),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),
        ),
        pending_payment=Coalesce(
            Sum(
                Case(
                    When(
                        status__in=[
                            JobStatus.PENDING_PAYMENT.value,
                            JobStatus.FAILED.value,
                        ],
                        then=1,
                    ),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),
        ),
        post_completion=Coalesce(
            Sum(
                Case(
                    When(
                        status__in=[
                            JobStatus.PENDING_RESCHEDULING.value,
                            JobStatus.DISPUTED.value,
                            JobStatus.PENDING_FEEDBACK.value,
                        ],
                        then=1,
                    ),
                    default=0,
                    output_field=IntegerField(),
                )
            ),
            Value(0),  ### So it doesn't return Null if no job exists in aggregation.
        ),
    )

    return agg


def get_subscriptions_metrics(
    range_key,
    location_id=None,
    service_id=None,
):
    start, end = resolve_date_range(range_key)

    qs = Package.objects.filter(created_at__date__gte=start, created_at__date__lte=end)

    if service_id:

        qs = qs.filter(services__id=service_id)
    if location_id:
        jobs_qs = Job.objects.filter(subscription__package__in=qs).distinct()
        filtered_jobs = restrict_by_service_location(jobs_qs, location_id)
        filtered_subscription_ids = filtered_jobs.values_list(
            "subscription_id", flat=True
        )
        qs = Package.objects.filter(
            subscription__id__in=filtered_subscription_ids
        ).distinct()

    agg = qs.aggregate(
        total=Count("id", distinct=True),
        active=Sum(
            Case(
                When(status=PackageStatus.ACTIVE.value, then=1),
                default=0,
                output_field=IntegerField(),
            )
        ),
        draft=Sum(
            Case(
                When(status=PackageStatus.DRAFT.value, then=1),
                default=0,
                output_field=IntegerField(),
            )
        ),
        inactive=Sum(
            Case(
                When(status=PackageStatus.INACTIVE.value, then=1),
                default=0,
                output_field=IntegerField(),
            )
        ),
    )

    return agg


def get_active_workers_today_metrics(location_id=None, service_id=None):
    """
    Returns:
      {
        "total": int,
        "available": int | None,
        "on_leave": int | None,
        "assigned": int
      }
    """
    today = date.today()

    # -------------------------------------- This metrics for today Only  -------------------------------------
    jobs_today = Job.objects.filter(booking__date=today)
    if service_id:
        jobs_today = jobs_today.filter(segregation_type_id=service_id)
    jobs_today = restrict_by_service_location(jobs_today, location_id)

    # --------------------------------------- Assigned -----------------------------------------------
    assigned = 0
    assigned_ids = set()
    if JobEmployee is not None:
        assigned_qs = (
            JobEmployee.objects.filter(job_id__in=jobs_today.values("id"))
            .values_list("employee_id", flat=True)
            .distinct()
        )
        assigned_ids = set(assigned_qs)
        assigned = len(assigned_ids)
    # --------------------------------------- On Leave ------------------------------------------------

    on_leave = None
    on_leave_ids = set()
    leave_qs = (
        AvailedLeave.objects.filter(
            start_date__lte=today,
            end_date__gte=today,
            status=AvailedLeavesStatus.APPROVED.value,
        )
        .values_list("assigned_leave__employee_id", flat=True)
        .distinct()
    )
    on_leave_ids = set(leave_qs)
    on_leave = len(on_leave_ids)

    # --------------------------------------- Avaialble -----------------------------------------------
    available = None
    if Employee is not None:
        base_emps = Employee.objects.filter(is_active=True).values_list("id", flat=True)

        available = len(set(base_emps) - on_leave_ids)

    total = (available or 0) + (on_leave or 0) + assigned
    return {
        "total": total,
        "available": available,
        "on_leave": on_leave,
        "assigned": assigned,
    }


def get_assigned_workers_metrics(range_key, location_id=None, service_id=None):
    """
    Returns:
      {
        "total": int,
        "vs_previous_pct": float | None
      }
    """
    start, end = resolve_date_range(range_key)

    if JobEmployee is None:
        return {"total": 0, "vs_previous_pct": None}

    jobs = Job.objects.filter(
        Q(booking__date__range=(start, end)) | Q(booking__date__gt=now().date())
    )
    if service_id:
        jobs = jobs.filter(segregation_type_id=service_id)
    jobs = restrict_by_service_location(jobs, location_id)

    current = (
        JobEmployee.objects.filter(job_id__in=jobs.values("id"))
        .values("employee_id")
        .distinct()
        .count()
    )

    days = (end - start).days or 1
    prev_start = start - timedelta(days=days)
    prev_end = start - timedelta(days=1)

    prev_jobs = Job.objects.filter(booking__date__range=(prev_start, prev_end))
    if service_id:
        prev_jobs = prev_jobs.filter(segregation_type_id=service_id)
    prev_jobs = restrict_by_service_location(prev_jobs, location_id)

    prev = (
        JobEmployee.objects.filter(job_id__in=prev_jobs.values("id"))
        .values("employee_id")
        .distinct()
        .count()
    )
    vs_previous_pct = ((current - prev) / prev * 100.0) if prev else None

    return {"total": current, "vs_previous_pct": vs_previous_pct}


def get_inventory_assigned_metrics(range_key, location_id=None, service_id=None):
    """
    Returns:
      {"total": int, "vs_previous_pct": float | None}
    """

    start, end = resolve_date_range(range_key)

    qs = ItemAssignment.objects.filter(
        assigned_at__date__range=(start, end),
        status__in=[
            ItemAssignmentStatus.ASSIGNED.value,
            ItemAssignmentStatus.USED.value,
            ItemAssignmentStatus.UNUSED.value,
        ],
    )
    if qs and service_id:
        qs = qs.filter(inventory_request__job__segregation_type_id=service_id)

    if qs and location_id:

        qs = qs.filter(inventory_request__job__isnull=False).select_related(
            "inventory_request"
        )
        jobs = [assignment.inventory_request.job for assignment in qs]
        filtered_jobs = get_jobs_within_service_location(jobs, location_id)
        filtered_job_ids = [job.id for job in filtered_jobs]
        qs = ItemAssignment.objects.filter(
            id__in=[
                assignment.id
                for assignment in qs
                if assignment.inventory_request.job.id in filtered_job_ids
            ]
        )

    total = qs.count()
    assigned = qs.filter(status=ItemAssignmentStatus.ASSIGNED.value).count()
    used = qs.filter(status=ItemAssignmentStatus.USED.value).count()
    unused = qs.filter(status=ItemAssignmentStatus.UNUSED.value).count()

    return {"total": total, "assigned": assigned, "used": used, "unused": unused}


def get_leaves_metrics(range_key, location_id=None, service_id=None):
    """
    Leaves cannot be filtered based on locations or services IDs.

    Returns:
      {"total": int, "approved": int, "pending": int, "rejected": int}
    """
    start, end = resolve_date_range(range_key)

    # Include leaves that overlap with the date range
    qs = AvailedLeave.objects.filter(Q(start_date__lte=end) & Q(end_date__gte=start))

    total = qs.count()
    approved = qs.filter(status=AvailedLeavesStatus.APPROVED).count()
    pending = qs.filter(status=AvailedLeavesStatus.PENDING).count()
    rejected = qs.filter(status=AvailedLeavesStatus.REJECTED).count()

    return {
        "total": total,
        "approved": approved,
        "pending": pending,
        "rejected": rejected,
    }


def get_disputes_metrics(range_key, location_id=None, service_id=None):
    """


    Returns:
      {"total": int, "approved": int, "pending": int, "rejected": int}
    """
    start, end = resolve_date_range(range_key)

    qs = Dispute.objects.filter(created_at__date__gte=start, created_at__date__lte=end)

    if location_id:
        qs = qs.filter(job__isnull=False).select_related("job")
        jobs = [dispute.job for dispute in qs]
        filtered_jobs = get_jobs_within_service_location(jobs, location_id)
        filtered_job_ids = [job.id for job in filtered_jobs]
        qs = Dispute.objects.filter(
            id__in=[dispute.id for dispute in qs if dispute.job.id in filtered_job_ids]
        )
    if service_id:
        qs = qs.filter(
            Q(job__segregation_type_id=service_id)
            | Q(job_adds_on_request__job__segregation_type_id=service_id)
        )

    total = qs.count()
    under_review = qs.filter(status=DisputeStatus.IN_REVIEW).count()
    pending = qs.filter(status=DisputeStatus.ACTIVE.value).count()
    resolved = qs.filter(status=DisputeStatus.RESOLVED).count()

    return {
        "total": total,
        "pending": pending,
        "under_review": under_review,
        "resolved": resolved,
    }


def get_payment_metrics(range_key, location_id=None, service_id=None):
    start, end = resolve_date_range(range_key)

    invoices = Invoice.objects.filter(
        Q(invoice_date__range=(start, end)) | Q(invoice_date__gt=now().date())
    )

    if service_id:
        invoices = invoices.filter(
            Q(subscription__package__services__id=service_id)
            | Q(subscription__service_id=service_id)
            | Q(add_on_request__job__segregation_type_id=service_id)
            | Q(inventory_request__job__segregation_type_id=service_id)
        )

    #
    if location_id:
        # JOB invoices
        job_jobs = Job.objects.filter(invoices__in=invoices).distinct()
        job_jobs = restrict_by_service_location(job_jobs, location_id)

        # SUBSCRIPTION invoices → jobs through subscription
        subscription_jobs = Job.objects.filter(
            subscription__subscription_invoice__in=invoices
        ).distinct()
        subscription_jobs = restrict_by_service_location(subscription_jobs, location_id)

        # ADD-ON invoices → jobs through add_on_request
        addon_jobs = Job.objects.filter(
            add_on_services__add_on_invoice__in=invoices
        ).distinct()
        addon_jobs = restrict_by_service_location(addon_jobs, location_id)

        # INVENTORY invoices → jobs through inventory_request
        inventory_jobs = Job.objects.filter(
            inventory_requests__inventory_invoice__in=invoices
        ).distinct()
        inventory_jobs = restrict_by_service_location(inventory_jobs, location_id)

        # --- STEP 3: Combine filtered invoices per job set ---
        job_invoices = invoices.filter(job__in=job_jobs)
        subscription_invoices = invoices.filter(
            subscription__jobs__in=subscription_jobs
        )
        addon_invoices = invoices.filter(add_on_request__job__in=addon_jobs)
        inventory_invoices = invoices.filter(inventory_request__job__in=inventory_jobs)

        # --- STEP 4: Merge them back together safely ---
        invoices = (
            job_invoices | subscription_invoices | addon_invoices | inventory_invoices
        ).distinct()
    # ---- Aggregations ----
    invoiced_total = invoices.aggregate(total=Sum("total_amount"))["total"] or 0
    received_total = (
        invoices.filter(status=InvoiceStatus.PAID).aggregate(total=Sum("total_amount"))[
            "total"
        ]
        or 0
    ) + (
        invoices.filter(status=InvoiceStatus.REFUNDED).aggregate(
            total=Sum("total_amount")
        )["total"]
        or 0
    )
    refund_total = (
        invoices.filter(status=InvoiceStatus.REFUNDED).aggregate(
            total=Sum("refund_amount")
        )["total"]
        or 0
    )
    outstanding_total = (
        invoices.filter(status=InvoiceStatus.PENDING).aggregate(
            total=Sum("total_amount")
        )["total"]
        or 0
    )
    to_float = lambda v: round(float(v or 0), 4)

    return {
        "invoiced": to_float(invoiced_total),
        "received": to_float(received_total),
        "refunds": to_float(refund_total),
        "outstanding": to_float(outstanding_total),
    }


def get_subscriptions_donut_chart_metrics(
    range_key,
    location_id=None,
    service_id=None,
):
    agg = get_subscriptions_metrics(range_key, location_id, service_id)

    total = agg["total"] or 0
    statuses = ["active", "draft", "inactive"]

    donutchart = {}
    for status in statuses:
        count = agg[status] or 0
        donutchart[status] = round((count / total) * 100, 2) if total > 0 else 0.0

    return donutchart


class TruncQuarterHour(Func):
    """
    Truncate a datetime to the nearest 15-minute block (00, 15, 30, 45).
    Compatible with PostgreSQL and Django ORM.
    """

    template = (
        "DATE_TRUNC('hour', %(expressions)s) "
        "+ MAKE_INTERVAL(mins => FLOOR(EXTRACT(MINUTE FROM %(expressions)s) / 15) * 15)"
    )
    output_field = DateTimeField()


def get_bucket_config(start, end, target_points=15):
    """
    Decide bucket size dynamically so we always get ~15 points.
    Returns (bucket_func, bucket_delta, bucket_format)
    """

    total_seconds = (end - start).total_seconds()
    total_days = max(1, (end - start).days)
    total_hours = max(1, total_seconds / 3600)

    print(
        f"🕒 start={start}, end={end}, total_days={total_days}, total_hours={total_hours}"
    )

    # 1. Safely get the timezone name as a string (UTC+3:00)
    # 1. Safely get the current timezone name as a string (e.g., 'Asia/Riyadh')
    local_tz_str = str(timezone.get_current_timezone())

    # 2. Build a single, explicit, timezone-aware string: 'date time Asia/Riyadh'
    #    This uses Concat to create ONE expression string.
    timezone_aware_dt_string = Concat(
        F("booking__date"),
        Value(" "),
        Coalesce(F("booking__start_time"), F("booking__scheduled_time")),
        Value(" "),
        Value(local_tz_str),  # Append the timezone name
        output_field=CharField(),
    )

    # 3. Cast the complete string to a timezone-aware timestamp (TIMESTAMP WITH TIME ZONE).
    #    This Func only accepts ONE argument (the string above), eliminating the indexing error.
    combined_datetime = ExpressionWrapper(
        Func(
            timezone_aware_dt_string,
            function="CAST",
            # This template is simple and standard for a single CAST expression.
            template="(%(function)s(%(expressions)s AS timestamp with time zone))",
            output_field=DateTimeField(),
        ),
        output_field=DateTimeField(),
    )
    if total_days <= 1:
        delta = timedelta(minutes=15)
        print("⏱ 15-minute buckets:", delta)
        return combined_datetime, delta, "%-I:%M %p"

    elif total_days <= 30:
        delta = timedelta(days=1)
        print("📅 Daily buckets (≤30d):", delta)
        return TruncDate(combined_datetime), delta, "%b %-d"

    # For <=90 days → daily buckets (too)
    elif total_days <= 90:
        delta = timedelta(days=1)
        print("📅 Daily buckets (≤90d):", delta)
        return TruncDate(combined_datetime), delta, "%b %-d"

    # For <=270 days → weekly buckets
    elif total_days <= 270:
        delta = timedelta(weeks=1)
        print("🗓 Weekly buckets (≤270d):", delta)
        return TruncWeek(combined_datetime), delta, "Week of %b %-d"

    # For >270 days → monthly buckets
    else:
        delta = timedelta(days=30)
        print("📆 Monthly buckets (>270d):", delta)
        return TruncMonth(combined_datetime), delta, "%b %Y"


def get_jobs_area_chart_metrics(range_key, location_id=None, service_id=None):

    start, end = resolve_date_range(range_key)

    if not isinstance(start, datetime):
        start = datetime.combine(start, datetime.min.time())
    if not isinstance(end, datetime):
        end = datetime.combine(end, datetime.max.time())

    if start == end:
        end = end + timedelta(days=1)
    bucket_func, bucket_delta, bucket_format = get_bucket_config(start, end)

    qs = Job.objects.select_related("segregation_type").filter(
        Q(booking__date__range=(start, end)) | Q(booking__date__gt=now().date())
    )

    if service_id:
        qs = qs.filter(segregation_type_id=service_id)
    if location_id:
        qs = restrict_by_service_location(qs, location_id)

    qs = (
        qs.annotate(period=bucket_func)
        .values("period")
        .annotate(
            pending_scheduling=Coalesce(
                Sum(
                    Case(
                        When(
                            status__in=[
                                JobStatus.PENDING_EMPLOYEE_ASSIGNMENT.value,
                                JobStatus.PENDING_EMPLOYEE_ACCEPTANCE.value,
                                JobStatus.PENDING_SCHEDULING.value,
                                JobStatus.ESCALATED_TO_COORDINATOR.value,
                            ],
                            then=1,
                        ),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
            scheduled=Coalesce(
                Sum(
                    Case(
                        When(
                            status__in=[
                                JobStatus.EMPLOYEE_ACCEPTED.value,
                                JobStatus.EMPLOYEE_ARRIVING.value,
                            ],
                            then=1,
                        ),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
            in_progress=Coalesce(
                Sum(
                    Case(
                        When(status=JobStatus.IN_PROGRESS.value, then=1),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
            completed=Coalesce(
                Sum(
                    Case(
                        When(status=JobStatus.COMPLETED.value, then=1),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
            cancelled=Coalesce(
                Sum(
                    Case(
                        When(status=JobStatus.CANCELLED.value, then=1),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
            pending_payment=Coalesce(
                Sum(
                    Case(
                        When(
                            status__in=[
                                JobStatus.PENDING_PAYMENT.value,
                                JobStatus.FAILED.value,
                            ],
                            then=1,
                        ),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
            post_completion=Coalesce(
                Sum(
                    Case(
                        When(
                            status__in=[
                                JobStatus.PENDING_RESCHEDULING.value,
                                JobStatus.DISPUTED.value,
                                JobStatus.PENDING_FEEDBACK.value,
                            ],
                            then=1,
                        ),
                        default=0,
                        output_field=IntegerField(),
                    )
                ),
                Value(0),
            ),
        )
        .order_by("period")
    )

    stats_by_period = {}
    for item in qs:
        period_aware_utc = item["period"]
        local_tz = timezone.get_current_timezone()

        # Convert the UTC time to the local timezone (Asia/Riyadh)
        period_localized = period_aware_utc.astimezone(local_tz)

        # Format the localized time to create the key
        key = period_localized.strftime(bucket_format)

        stats_by_period[key] = item

    areachart = []
    current = start

    while current <= end:
        key = current.strftime(bucket_format)
        item = stats_by_period.get(key, {})
        areachart.append(
            {
                "date": key,
                "completed": item.get("completed", 0),
                "in_progress": item.get("in_progress", 0),
                "scheduled": item.get("scheduled", 0),
                "cancelled": item.get("cancelled", 0),
                "pending_payment": item.get("pending_payment", 0),
                "pending_scheduling": item.get("pending_scheduling", 0),
                "post_completion": item.get("post_completion", 0),
            }
        )
        current += bucket_delta

    return areachart


def get_payment_metrics_chart_metrics(range_key, location_id=None, service_id=None):
    start, end = resolve_date_range(range_key)
    if not isinstance(start, datetime):
        start = datetime.combine(start, datetime.min.time())
    if not isinstance(end, datetime):
        end = datetime.combine(end, datetime.max.time())

    # Handle identical start/end → bump end by 1 day
    if start == end:
        end = end + timedelta(days=1)
    bucket_func, bucket_delta, bucket_format = get_bucket_config(start, end)

    # Base invoice queryset — include both range and future
    base_invoices = Invoice.objects.filter(
        Q(invoice_date__range=(start, end)) | Q(invoice_date__gt=now().date())
    )

    # Apply filters
    if service_id:
        base_invoices = base_invoices.filter(
            Q(subscription__package__services__id=service_id)
            | Q(subscription__service_id=service_id)
            | Q(add_on_request__job__segregation_type_id=service_id)
            | Q(inventory_request__job__segregation_type_id=service_id)
        )

    if location_id:
        # Restrict by service location (same logic as your main function)
        job_jobs = restrict_by_service_location(
            Job.objects.filter(invoices__in=base_invoices).distinct(), location_id
        )
        subscription_jobs = restrict_by_service_location(
            Job.objects.filter(
                subscription__subscription_invoice__in=base_invoices
            ).distinct(),
            location_id,
        )
        addon_jobs = restrict_by_service_location(
            Job.objects.filter(
                add_on_services__add_on_invoice__in=base_invoices
            ).distinct(),
            location_id,
        )
        inventory_jobs = restrict_by_service_location(
            Job.objects.filter(
                inventory_requests__inventory_invoice__in=base_invoices
            ).distinct(),
            location_id,
        )

        job_invoices = base_invoices.filter(job__in=job_jobs)
        subscription_invoices = base_invoices.filter(
            subscription__jobs__in=subscription_jobs
        )
        addon_invoices = base_invoices.filter(add_on_request__job__in=addon_jobs)
        inventory_invoices = base_invoices.filter(
            inventory_request__job__in=inventory_jobs
        )

        base_invoices = (
            job_invoices | subscription_invoices | addon_invoices | inventory_invoices
        ).distinct()

    # --- Helper to calculate totals ---
    def calc_totals(invoices):
        invoiced_total = invoices.aggregate(total=Sum("total_amount"))["total"] or 0
        received_total = (
            invoices.filter(status=InvoiceStatus.PAID).aggregate(
                total=Sum("total_amount")
            )["total"]
            or 0
        ) + (
            invoices.filter(status=InvoiceStatus.REFUNDED).aggregate(
                total=Sum("total_amount")
            )["total"]
            or 0
        )
        refund_total = (
            invoices.filter(status=InvoiceStatus.REFUNDED).aggregate(
                total=Sum("refund_amount")
            )["total"]
            or 0
        )
        outstanding_total = (
            invoices.filter(status=InvoiceStatus.PENDING).aggregate(
                total=Sum("total_amount")
            )["total"]
            or 0
        )
        to_float = lambda v: round(float(v or 0), 4)
        return {
            "invoiced": to_float(invoiced_total),
            "received": to_float(received_total),
            "refunds": to_float(refund_total),
            "outstanding": to_float(outstanding_total),
        }

    # --- Aggregate data into buckets ---
    chart_data = []
    current = start

    while current <= end:
        next_point = current + bucket_delta
        bucket_qs = bucket_qs = base_invoices.filter(
            invoice_date__gte=current, invoice_date__lt=next_point
        )
        totals = calc_totals(bucket_qs)
        chart_data.append({"date": current.strftime(bucket_format), **totals})
        current = next_point  # ✅ safe increment

    return chart_data
