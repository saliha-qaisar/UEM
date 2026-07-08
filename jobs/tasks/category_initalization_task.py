import os
import pandas as pd

from celery import shared_task
from django.core.exceptions import ValidationError
from django.db.models.functions import Lower, Trim
from jobs.constants import BATCH_SIZE
from jobs.models import Category, CategoryType, SegregationType, CategoryUnitPrice
from jobs.enums import JobType
from users.utils.csv_utility import get_or_create_skills
from jobs.utils.csv_utility import (
    _parse_execution_time,
    _pick_child_category_type,
    batch_slot,
)


@shared_task(queue="default", routing_key="task.process_category_csv")
def process_category_csv(file_path: str):
    try:
        created_segregations: list[int] = []
        file_extension = os.path.splitext(file_path)[1].lower()
        try:
            if file_extension in [".xlsx", ".xls"]:
                df = pd.read_excel(file_path, sheet_name="Job Category New", dtype=str)
            else:
                df = pd.read_csv(file_path, dtype=str)
        except Exception as e:
            return {"error": f"Failed to read file: {str(e)}"}

        # Normalize columns
        df.columns = df.columns.str.strip()
        if df.empty:
            return {"error": "File is empty"}

        # Forward-fill Category and SubCategory to handle merged cells
        df["Category"] = df["Category"].ffill()
        df["SubCategory"] = df["SubCategory"].ffill()

        # Case-insensitive mapping
        col_map = {c.lower(): c for c in df.columns}

        def get(row, name, default=""):
            return row.get(col_map.get(name.lower()), default)

        successful_count = 0
        errors: list[str] = []

        for index, row in df.iterrows():
            row_number = index + 2
            top_level_category_name = None
            subcategory_name = None

            try:
                top_level_category_name = str(get(row, "Category", "")).strip()
                subcategory_name = str(get(row, "SubCategory", "")).strip()
                segregation_type_name = str(get(row, "Types", "")).strip()
                description = str(
                    get(
                        row,
                        "Description, Inclusions, and Tools/Product used (Summarized)",
                        "",
                    )
                ).strip()
                hourly_or_fixed_text = str(get(row, "Hourly/Fixed", "")).strip()
                rate_sar_text = str(get(row, "Rate (SAR)", "")).strip()
                min_workers_text = str(
                    get(row, "Minimum No. of Workers (Est.)", "")
                ).strip()
                approx_execution_time_text = str(
                    get(row, "Approx. Execution time", "")
                ).strip()
                skillset_text = str(get(row, "Skillset required", "")).strip()

                if not top_level_category_name:
                    errors.append(f"Row {row_number}: Category is required.")
                    continue

                # Get CategoryType for top-level categories
                top_level_category_type = CategoryType.objects.filter(
                    name="Job Category"
                ).first()
                if not top_level_category_type:
                    last_nodes = CategoryType.get_all_last_nodes()
                    top_level_category_type = CategoryType.objects.exclude(
                        id__in=[node.id for node in last_nodes]
                    ).first()

                if not top_level_category_type:
                    errors.append(
                        "No valid CategoryType found for top-level categories."
                    )
                    break

                # CHANGE 2: Fixed top-level category creation with proper name normalization
                # Get/Create top-level category
                try:
                    # Normalize the name for comparison (remove extra spaces, lowercase)
                    normalized_name = " ".join(top_level_category_name.split()).lower()

                    # Search for existing category with normalized name comparison
                    category = (
                        Category.objects.filter(parent_category=None)
                        .annotate(normalized_name=Lower(Trim("name")))
                        .filter(normalized_name=normalized_name)
                        .first()
                    )

                    # If not found, create new category
                    if not category:
                        category = Category.objects.create(
                            name=top_level_category_name,
                            description="",
                            category_type=top_level_category_type,
                            is_active=True,
                        )
                except Exception as e:
                    errors.append(
                        f"Row {row_number}: Failed to create category - {str(e)}"
                    )
                    continue

                # Get child category type for subcategories
                child_category_type = _pick_child_category_type(category.category_type)
                if not child_category_type:
                    child_category_type = category.category_type

                # CHANGE 3: Fixed subcategory creation with proper name normalization
                # Create subcategory if provided
                subcategory = None
                if subcategory_name:
                    try:
                        # Normalize the subcategory name for comparison
                        normalized_subcat_name = " ".join(
                            subcategory_name.split()
                        ).lower()

                        # Search for existing subcategory with normalized name comparison
                        subcategory = (
                            Category.objects.filter(parent_category=category)
                            .annotate(normalized_name=Lower(Trim("name")))
                            .filter(normalized_name=normalized_subcat_name)
                            .first()
                        )

                        # If not found, create new subcategory
                        if not subcategory:
                            subcategory = Category.objects.create(
                                name=subcategory_name,
                                description=description,
                                category_type=child_category_type,
                                is_active=True,
                                parent_category=category,
                            )
                    except Exception as e:
                        errors.append(
                            f"Row {row_number}: Failed to create subcategory - {str(e)}"
                        )
                        continue

                # Skip if no Types specified
                if not segregation_type_name or not subcategory:
                    continue

                # Determine job type
                job_type_value = None
                if hourly_or_fixed_text:
                    if hourly_or_fixed_text.lower().startswith("hour"):
                        job_type_value = JobType.HOURLY.value
                    elif hourly_or_fixed_text.lower().startswith("fix"):
                        job_type_value = JobType.FIXED.value

                # Validate rate
                try:
                    rate_sar = float(rate_sar_text) if rate_sar_text else 0.0
                except ValueError:
                    rate_sar = 0.0
                if rate_sar <= 0.0:
                    errors.append(
                        f"Row {row_number}: Rate (SAR) must be greater than 0."
                    )
                    continue

                # Validate minimum workers
                try:
                    min_workers_est = (
                        int(float(min_workers_text)) if min_workers_text else 0
                    )
                except ValueError:
                    min_workers_est = 0
                if min_workers_est <= 0:
                    errors.append(
                        f"Row {row_number}: Minimum No. of Workers must be greater than 0."
                    )
                    continue

                # Parse execution time
                exec_value, exec_unit = _parse_execution_time(
                    approx_execution_time_text
                )

                # Determine title based on segregation type name
                title = segregation_type_name

                # CHANGE 4: Fixed SegregationType creation with proper name normalization
                # Create or get SegregationType
                try:
                    # Normalize the segregation type name for comparison
                    normalized_seg_name = " ".join(
                        segregation_type_name.split()
                    ).lower()

                    # Search for existing segregation type with normalized name comparison
                    seg = (
                        SegregationType.objects.filter(
                            category=subcategory, job_type=job_type_value
                        )
                        .annotate(normalized_name=Lower(Trim("name")))
                        .filter(normalized_name=normalized_seg_name)
                        .first()
                    )

                    was_created = False
                    # If not found, create new segregation type
                    if not seg:
                        seg = SegregationType.objects.create(
                            name=segregation_type_name,
                            category=subcategory,
                            job_type=job_type_value,
                            title=title,
                            no_of_hours=exec_value,
                            no_of_employees=min_workers_est,
                            is_active=True,
                        )
                        was_created = True

                    # Update fields if needed
                    updated = False
                    if seg.no_of_hours != exec_value:
                        seg.no_of_hours = exec_value
                        updated = True
                    if seg.no_of_employees != min_workers_est:
                        seg.no_of_employees = min_workers_est
                        updated = True
                    if description and not seg.title:
                        seg.title = description
                        updated = True
                    if updated:
                        seg.save()

                    # Add price per unit
                    cpu, _ = CategoryUnitPrice.objects.get_or_create(
                        unit=1, price=rate_sar
                    )
                    seg.price_per_unit.add(cpu)

                    # Add skills
                    if skillset_text:
                        from users.models import Skill

                        skills = get_or_create_skills(skillset_text, Skill)
                        if skills:
                            seg.skills.set(skills)

                    # Track segregation type id for batched slot creation later
                    created_segregations.append(seg.id)
                    successful_count += 1

                except Exception as e:
                    errors.append(
                        f"Row {row_number}: Failed to create SegregationType - {str(e)}"
                    )
                    continue

            except ValidationError as ve:
                error_msg = str(ve.message_dict if hasattr(ve, "message_dict") else ve)
                errors.append(
                    f"Row {row_number}: Validation error "
                    f"(Category: '{top_level_category_name}', SubCategory: '{subcategory_name}') - {error_msg}"
                )
            except Exception as e:
                import traceback

                trace = traceback.format_exc()
                errors.append(
                    f"Row {row_number}: Unexpected error "
                    f"(Category: '{top_level_category_name}', SubCategory: '{subcategory_name}') - {str(e)}\n{trace[:500]}"
                )

        return {
            "details": "Category import completed.",
            "data": {"created_or_updated": successful_count, "errors": errors},
        }

    except Exception as e:
        return {"error": f"File processing error: {str(e)}"}
    finally:
        try:
            if created_segregations:
                batch_slot(created_segregations, BATCH_SIZE)
        except Exception:
            errors.append(f"No segregations found to create slots")
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
