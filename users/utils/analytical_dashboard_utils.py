from datetime import date, timedelta
from math import radians, cos, sin, asin, sqrt, ceil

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
)
from django.db.models.functions import (
    Coalesce,
    TruncHour,
    TruncDate,
    TruncWeek,
    TruncMonth,
)
from django.contrib.gis.db.models.functions import Distance

from users.constants import DATE_RANGES
from users.enums.availed_leaves_status import AvailedLeavesStatus
from users.models import ServiceLocation, Employee, AvailedLeave

from jobs.models import Job, Package, JobEmployee, Dispute, Invoice
from jobs.enums import JobStatus, PackageStatus, DisputeStatus

from inventories.models import ItemAssignment


class MakePoint(Func):
    function = "ST_MakePoint"
    output_field = None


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


def get_jobs_within_service_location(jobs, location_id):
    service_location = ServiceLocation.objects.get(id=location_id)

    filtered_jobs = []
    for job in jobs:
        distance = haversine(
            service_location.latitude,
            service_location.longitude,
            job.latitude,
            job.longitude,
        )
        if distance <= service_location.radius_km:
            filtered_jobs.append(job)

    return filtered_jobs


def resolve_date_range(range_key):
    getter = DATE_RANGES.get(range_key or "today") or DATE_RANGES["today"]
    return getter()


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

    # Subquery: select jobs within service location radius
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
        booking__date__range=(start, end)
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


# ========================= Assigned Workers (range) with vs previous ===========================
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

    jobs = Job.objects.filter(booking__date__range=(start, end))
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

    qs = ItemAssignment.objects.filter(assigned_at__date__range=(start, end))
    if service_id:
        qs = qs.filter(job__segregation_type_id=service_id)

    if location_id:

        qs = qs.filter(job__isnull=False).select_related("job")
        jobs = [assignment.job for assignment in qs]
        filtered_jobs = get_jobs_within_service_location(jobs, location_id)
        filtered_job_ids = [job.id for job in filtered_jobs]
        qs = ItemAssignment.objects.filter(
            id__in=[
                assignment.id
                for assignment in qs
                if assignment.job.id in filtered_job_ids
            ]
        )

    total = qs.count()

    # Previous period query with same filters
    days = (end - start).days or 1
    prev_start = start - timedelta(days=days)
    prev_end = start - timedelta(days=1)

    prev_qs = ItemAssignment.objects.filter(
        assigned_at__date__range=(prev_start, prev_end)
    )
    if service_id:
        prev_qs = prev_qs.filter(job__segregation_type_id=service_id)

    if location_id:
        # Apply same location filter to previous period
        prev_qs = prev_qs.filter(job__isnull=False).select_related("job")
        prev_jobs = [assignment.job for assignment in prev_qs]
        prev_filtered_jobs = get_jobs_within_service_location(prev_jobs, location_id)
        prev_filtered_job_ids = [job.id for job in prev_filtered_jobs]
        prev_qs = ItemAssignment.objects.filter(
            id__in=[
                assignment.id
                for assignment in prev_qs
                if assignment.job.id in prev_filtered_job_ids
            ]
        )

    prev = prev_qs.count()
    vs_previous_pct = ((total - prev) / prev * 100.0) if prev else None

    return {"total": total, "vs_previous_pct": vs_previous_pct}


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

    # Base query: all invoices in the date range
    invoices = Invoice.objects.filter(invoice_date__range=(start, end))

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
            inventory_job__inventory_invoice__in=invoices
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
    invoiced_total = invoices.aggregate(total=Sum("amount"))["total"] or 0
    received_total = (
        invoices.filter(status="PAID").aggregate(total=Sum("amount"))["total"] or 0
    )
    refund_total = (
        invoices.filter(status="REFUNDED").aggregate(total=Sum("amount"))["total"] or 0
    )
    outstanding_total = (
        invoices.filter(status="OUTSTANDING").aggregate(total=Sum("amount"))["total"]
        or 0
    )

    return {
        "invoiced": invoiced_total,
        "received": received_total,
        "refunds": refund_total,
        "outstanding": outstanding_total,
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


def get_bucket_config(start, end, target_points=15):
    """
    Decide bucket size dynamically so we always get ~15 points.
    Returns (bucket_func, bucket_delta, bucket_format)
    """

    total_days = (end - start).days or 1
    total_hours = (end - start).total_seconds() / 3600

    if total_days <= 1:
        bucket_size_hours = ceil(total_hours / target_points)
        delta = timedelta(hours=bucket_size_hours)
        return TruncHour("booking__created_at"), delta, "%-I %p"

    elif total_days <= 90:
        bucket_size_days = ceil(total_days / target_points)
        delta = timedelta(days=bucket_size_days)
        return TruncDate("booking__created_at"), delta, "%b %-d"

    elif total_days <= 270:
        bucket_size_weeks = ceil(total_days / (7 * target_points))
        delta = timedelta(weeks=bucket_size_weeks)
        return TruncWeek("booking__created_at"), delta, "Week of %b %-d"

    else:
        bucket_size_months = ceil(total_days / 30 / target_points)
        delta = timedelta(days=bucket_size_months * 30)
        return TruncMonth("booking__created_at"), delta, "%b %Y"


def get_jobs_area_chart_metrics(range_key, location_id=None, service_id=None):
    start, end = resolve_date_range(range_key)
    bucket_func, bucket_delta, bucket_format = get_bucket_config(start, end)

    qs = Job.objects.select_related("segregation_type").filter(
        booking__date__range=(start, end)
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

    stats_by_period = {item["period"].strftime(bucket_format): item for item in qs}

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

    if len(areachart) > 15:
        step = ceil(len(areachart) / 15)
        areachart = areachart[::step][:15]

    return areachart
