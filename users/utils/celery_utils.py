import datetime
import os

import pandas as pd
from celery import shared_task
from django.core.exceptions import ValidationError

from users.models import Employee, Skill


@shared_task(queue="default", routing_key="task.process_csv_worker")
def process_csv_worker(file_path):
    try:
        df = pd.read_csv(file_path, dtype=str)
        if df.empty:
            return {"error": "CSV file is empty"}

        records = []
        errors = []

        for index, row in df.iterrows():
            row_number = index + 1
            try:
                if pd.isna(row.get("first_name")) or pd.isna(row.get("last_name")):
                    errors.append(f"Row {row_number}: Name is required.")
                    continue

                if not str(row.get("phone_number", "")).startswith("+"):
                    errors.append(
                        f"Row {row_number}: Phone number must start with '+'."
                    )
                    continue

                try:
                    effective_date = datetime.datetime.strptime(
                        row["effective_date"], "%Y-%m-%d"
                    ).date()
                    year, month, week = (
                        effective_date.year,
                        effective_date.month,
                        (effective_date.day // 7) + 1,
                    )
                except (ValueError, TypeError):
                    errors.append(
                        f"Row {row_number}: Invalid date format. Use YYYY-MM-DD."
                    )
                    continue

                iqama_expiry_date = None
                if pd.notna(row.get("iqama_expiry_date")):
                    try:
                        iqama_expiry_date = datetime.datetime.strptime(
                            row["iqama_expiry_date"], "%d-%m-%Y"
                        ).date()
                    except ValueError:
                        errors.append(
                            f"Row {row_number}: Invalid iqama_expiry_date format. Use DD-MM-YYYY."
                        )
                        continue

                skills = []
                if pd.notna(row.get("skill")):
                    skill_names = [
                        skill.strip()
                        for skill in row["skill"].split(",")
                        if skill.strip()
                    ]
                    skills = list(Skill.objects.filter(name__in=skill_names))
                    existing_skill_names = {s.name for s in skills}
                    missing_skills = set(skill_names) - existing_skill_names

                    if missing_skills:
                        errors.append(
                            f"Row {row_number}: Secondary skill names {missing_skills} do not exist."
                        )
                        continue
                shift_data = {}
                for day in [
                    "monday",
                    "tuesday",
                    "wednesday",
                    "thursday",
                    "friday",
                    "saturday",
                    "sunday",
                ]:
                    try:
                        if pd.notna(row.get(day)):
                            shift_entries = row.get(day).split(",")
                            shift_data[day] = [
                                s.strip() for s in shift_entries if s.strip()
                            ]
                        else:
                            shift_data[day] = []
                    except ValidationError as e:
                        errors.append(
                            f"Row {row_number}: Invalid shift format in {day} - {str(e)}"
                        )
                        shift_data[day] = []

                payment_type_additional_pay = (
                    float(row["payment_type_additional_pay"])
                    if row["payment_type"] == "Hourly"
                    and pd.notna(row.get("payment_type_additional_pay"))
                    else None
                )

                employee = Employee(
                    first_name=row["first_name"],
                    last_name=row["last_name"],
                    gender=row.get("gender"),
                    phone_number=row["phone_number"],
                    base_salary=float(row["base_salary"]),
                    status=row.get("status"),
                    effective_date=effective_date,
                    type=row.get("type"),
                    username=row["phone_number"],
                    iqama_number=row.get("iqama_number"),
                    iqama_expiry_date=iqama_expiry_date,
                    payment_type=row["payment_type"],
                    payment_type_additional_pay=payment_type_additional_pay,
                    shifts=shift_data,
                )
                employee.set_unusable_password()
                employee.save()
                records.append(employee)

                if skills:
                    employee.skills.add(*skills)

            except Exception as e:
                errors.append(f"Row {row_number}: Unexpected error - {str(e)}")

        return {
            "details": "Bulk employee creation completed.",
            "data": {"uploaded_count": len(records), "errors": errors},
        }

    except Exception as e:
        return {"error": f"File processing error: {str(e)}"}

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
