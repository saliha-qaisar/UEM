import os
import pandas as pd
import datetime
from celery import shared_task
from jobs.models import Calendar, Shift
from users.models import Employee, Skill, Designation, Coordinator


@shared_task
def process_csv_worker(file_path):
    try:
        df = pd.read_csv(file_path, dtype=str)

        workers = []
        calendars = []
        shifts = []
        errors = []
        row_number = 1

        for _, row in df.iterrows():
            row_number += 1
            try:
                if pd.isna(row['first_name']) or pd.isna(row['last_name']):
                    errors.append(f"Row {row_number}: Name is required.")
                    continue

                if not str(row['phone_number']).startswith('+'):
                    errors.append(
                        f"Row {row_number}: Phone number must start with '+'."
                    )
                    continue

                try:
                    effective_date = datetime.datetime.strptime(
                        row['effective_date'], '%Y-%m-%d'
                    ).date()
                    year, month, week = (
                        effective_date.year,
                        effective_date.month,
                        (effective_date.day // 7) + 1,
                    )
                except ValueError:
                    errors.append(
                        f"Row {row_number}: Invalid date format. Use YYYY-MM-DD."
                    )
                    continue

                skills = []
                if pd.notna(row['skill']):
                    skill_names = [
                        skill.strip()
                        for skill in row['skill'].split(',')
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

                designation = None
                if pd.notna(row['designation']):
                    designation = Designation.objects.get(name=row['designation'])
                    if not designation:
                        errors.append(
                            f"Row {row_number}: Designation {row['designation']} does not exist."
                        )
                        continue
                iqama_number = None
                if pd.notna(row['iqama_number']):
                    iqama_number = row['iqama_number']

                iqama_expiry_date = None
                if pd.notna(row['iqama_expiry_date']):
                    iqama_expiry_date = datetime.datetime.strptime(
                        row['iqama_expiry_date'], '%d-%m-%Y'
                    ).date()
                reporting_to = None
                if (
                    pd.notna(row['reporting_to_first_name'])
                    and pd.notna(row['reporting_to_last_name'])
                    and pd.notna(row['reporting_to_phone_number'])
                ):
                    reporting_to = Employee.objects.filter(
                        first_name=row['reporting_to_first_name'],
                        last_name=row['reporting_to_last_name'],
                        phone_number=row['reporting_to_phone_number'],
                    ).first()

                    if not reporting_to:
                        errors.append(
                            f"Row {row_number}: Reporting to {row['reporting_to_first_name']} {row['reporting_to_last_name']} does not exist."
                        )
                        continue

                employee = Employee(
                    first_name=row['first_name'],
                    last_name=row['last_name'],
                    gender=row['gender'],
                    phone_number=row['phone_number'],
                    base_salary=float(row['base_salary']),
                    status=row['status'],
                    effective_date=effective_date,
                    designation=designation,
                    reporting_to=reporting_to,
                    type=row['type'],
                    username=row['phone_number'],
                    per_job_pay=float(row['per_job_pay']),
                    per_hour_pay=float(row['per_hour_pay']),
                    iqama_number=iqama_number,
                    iqama_expiry_date=iqama_expiry_date,
                )
                employee.save()

                if skills:
                    employee.skills.add(*skills)

                calendar = Calendar(
                    employee=employee, year=year, month=month, week=week
                )
                calendars.append(calendar)

                shift = Shift(
                    calendar=calendar,
                    monday=(
                        str(row['monday']).split(';') if pd.notna(row['monday']) else []
                    ),
                    tuesday=(
                        str(row['tuesday']).split(';')
                        if pd.notna(row['tuesday'])
                        else []
                    ),
                    wednesday=(
                        str(row['wednesday']).split(';')
                        if pd.notna(row['wednesday'])
                        else []
                    ),
                    thursday=(
                        str(row['thursday']).split(';')
                        if pd.notna(row['thursday'])
                        else []
                    ),
                    friday=(
                        str(row['friday']).split(';') if pd.notna(row['friday']) else []
                    ),
                    saturday=(
                        str(row['saturday']).split(';')
                        if pd.notna(row['saturday'])
                        else []
                    ),
                    sunday=(
                        str(row['sunday']).split(';') if pd.notna(row['sunday']) else []
                    ),
                )
                shifts.append(shift)

                workers.append(employee)

            except Exception as e:
                errors.append(f"Row {row_number}: {str(e)}")

        if calendars:
            Calendar.objects.bulk_create(calendars, batch_size=1000)
        if shifts:
            Shift.objects.bulk_create(shifts, batch_size=1000)

        return {
            "details": "Bulk employee creation completed.",
            "data": {"uploaded_count": len(workers), "errors": errors},
        }

    except Exception as e:
        return {"error": str(e)}

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
