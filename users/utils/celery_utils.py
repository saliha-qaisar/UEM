import os
import re
import pandas as pd
from datetime import datetime, timedelta
from django.utils.timezone import now
from typing import Dict
from celery import shared_task
from users.models import Employee, ServiceProvider, Skill
from django.core.exceptions import ValidationError
from jobs.utils.media_utility import upload_media
from jobs.enums.media_type import MediaType
from users.enums import GENDER_TYPE_CHOICES
from users.utils.user_utility import save_media_for_employee
from .csv_utility import (
    validate_phone_number,
    validate_contact_person_name,
    validate_payment_details,
    validate_date_format,
    validate_date_range,
    parse_shifts,
    get_or_create_skills,
    _validate_media_value,
)


@shared_task(queue="default", routing_key="task.process_csv_worker")
def process_csv_worker(file_path):
    try:
        file_extension = os.path.splitext(file_path)[1].lower()
        try:
            if file_extension in [".xlsx", ".xls"]:
                df = pd.read_excel(file_path, sheet_name="Workers Data", dtype=str)
            else:
                df = pd.read_csv(file_path, dtype=str)
        except Exception as e:
            return {"error": f"Failed to read file: {str(e)}"}

        df.columns = df.columns.str.strip()

        if df.empty:
            return {"error": "File is empty"}

        successful_count = 0
        errors = []

        for index, row in df.iterrows():
            row_number = index + 2
            try:
                if pd.isna(row.get("First Name")) or pd.isna(row.get("Last Name")):
                    errors.append(f"Row {row_number}: Name is required.")
                    continue
                else:
                    first_name = str(row["First Name"]).strip()
                    last_name = str(row["Last Name"]).strip()

                # Validate Phone
                phone_number = str(row.get("Phone", "")).strip()
                phone_error = validate_phone_number(
                    phone_number, row_number, kind="employee"
                )
                if phone_error:
                    errors.append(phone_error)
                    continue

                # Not Required
                gender = row.get("Gender")
                if pd.notna(gender) and str(gender).strip():
                    gender = str(gender).strip()
                    allowed_genders = [c[0] for c in GENDER_TYPE_CHOICES]
                    if gender not in allowed_genders:
                        errors.append(
                            f"Row {row_number}: Gender must be one of: {', '.join(allowed_genders)}."
                        )
                        continue
                else:
                    gender = None

                nationality = row.get("Nationality")
                if pd.notna(nationality) and str(nationality).strip():
                    nationality = str(nationality).strip()
                    if not re.match(r"^[A-Za-z ]+$", nationality):
                        errors.append(
                            f"Row {row_number}: Nationality must contain only alphabets."
                        )
                        continue
                else:
                    nationality = None

                if pd.notna(row.get("Date of Joining")):
                    joining_date = row["Date of Joining"]
                    if not validate_date_format(joining_date):
                        errors.append(
                            f"Row {row_number}: Invalid Joining Date format. Use DD-MM-YYYY."
                        )
                        continue
                    joining_date = datetime.strptime(joining_date, "%d-%m-%Y").date()

                emergency_phone_number = str(row.get("Emergency Contact", "")).strip()
                emergency_phone_number_error = validate_phone_number(
                    emergency_phone_number, row_number, kind="emergency"
                )
                if emergency_phone_number_error:
                    errors.append(emergency_phone_number_error)
                    continue

                # only png
                profile_picture = _validate_media_value(
                    row.get("Profile Picture"), [".png", ".jpg"]
                )
                # can be png and pdf
                iqama_documents = _validate_media_value(
                    row.get("IQAMA (PNG, PDF)"), [".png", ".jpg", ".pdf"]
                )
                passport_documents = _validate_media_value(
                    row.get("Passport (PNG, PDF)"), [".png", ".jpg", ".pdf"]
                )

                # Validate Iqama
                iqama_number = str(row.get("IQAMA NO.", "")).strip()
                if (
                    not iqama_number
                    or len(iqama_number) < 10
                    or not any(c.isdigit() for c in iqama_number)
                ):
                    errors.append(
                        f"Row {row_number}: Iqama Number must be 10 characters long and contain numbers only."
                    )
                    continue

                iqama_issue_date = None
                iqama_expiry_date = None

                if pd.notna(row.get("IQAMA Issue Date")):
                    issuance_str = row["IQAMA Issue Date"]
                    if not validate_date_format(issuance_str):
                        errors.append(
                            f"Row {row_number}: Invalid iqama_issuance_date format. Use DD-MM-YYYY."
                        )
                        continue
                    iqama_issue_date = datetime.strptime(
                        issuance_str, "%d-%m-%Y"
                    ).date()

                if pd.notna(row.get("IQAMA Exiry Date")):
                    expiry_str = row["IQAMA Exiry Date"]
                    if not validate_date_format(expiry_str):
                        errors.append(
                            f"Row {row_number}: Invalid iqama_expiry_date format. Use DD-MM-YYYY."
                        )
                        continue
                    iqama_expiry_date = datetime.strptime(expiry_str, "%d-%m-%Y").date()

                if (
                    iqama_issue_date
                    and iqama_expiry_date
                    and not validate_date_range(issuance_str, expiry_str)
                ):
                    errors.append(
                        f"Row {row_number}: Iqama issuance date must be earlier than expiry date."
                    )
                    continue

                # Validate Passport
                passport_number = str(row.get("Passport Number", "")).strip()
                if not passport_number:
                    errors.append(f"Row {row_number}: Passport Number is required.")
                    continue

                passport_issue_date = None
                passport_expiry_date = None

                if pd.notna(row.get("Passport Issue Date")):
                    issuance_str = row["Passport Issue Date"]
                    if not validate_date_format(issuance_str):
                        errors.append(
                            f"Row {row_number}: Invalid Passport Issuance Date format. Use DD-MM-YYYY."
                        )
                        continue
                    passport_issue_date = datetime.strptime(
                        issuance_str, "%d-%m-%Y"
                    ).date()

                if pd.notna(row.get("Passport Expiry Date")):
                    expiry_str = row["Passport Expiry Date"]
                    if not validate_date_format(expiry_str):
                        errors.append(
                            f"Row {row_number}: Invalid Passport Expiry Date format. Use DD-MM-YYYY."
                        )
                        continue
                    passport_expiry_date = datetime.strptime(
                        expiry_str, "%d-%m-%Y"
                    ).date()

                if (
                    passport_issue_date
                    and passport_expiry_date
                    and not validate_date_range(issuance_str, expiry_str)
                ):
                    errors.append(
                        f"Row {row_number}: Passport Issuance Date must be earlier than expiry date."
                    )
                    continue

                effective_date = now().date()

                employee_code = row.get("Employee Code")

                if not employee_code:
                    errors.append(f"Row {row_number}: Employee Code is required.")
                    continue

                # Process skills
                skills = get_or_create_skills(row.get("Skill set", ""), Skill)

                # Process shifts
                shifts = parse_shifts(
                    row.get("Service Days", ""), row.get("Service Time", "")
                )

                # Validate payment details
                payment_type, commission, base_salary, payment_error = (
                    validate_payment_details(
                        row.get("Payment Type", ""),
                        row.get("Commission %age", ""),
                        row.get("Base Salary", ""),
                        row_number,
                    )
                )

                employee = Employee(
                    first_name=first_name,
                    last_name=last_name,
                    gender=gender,
                    phone_number=phone_number,
                    base_salary=base_salary,
                    effective_date=effective_date,
                    username=phone_number,
                    iqama_number=iqama_number,
                    emergency_phone_number=emergency_phone_number,
                    passport_number=passport_number,
                    iqama_issue_date=iqama_issue_date,
                    passport_issue_date=passport_issue_date,
                    iqama_expiry_date=iqama_expiry_date,
                    passport_expiry_date=passport_expiry_date,
                    payment_type=payment_type,
                    payment_type_additional_pay=commission,
                    shifts=shifts,
                    joining_date=joining_date,
                    nationality=nationality,
                    employee_code=employee_code,
                    profile_picture=profile_picture,
                    status="Onboarded",
                )
                employee.set_unusable_password()
                employee.save()

                # Save Profile Picture, IQAMA and Passport documents into jobs.Media
                if profile_picture:
                    save_media_for_employee(
                        media_urls_json=[profile_picture],
                        obj=employee,
                        user=None,
                        media_type=MediaType.DEFAULT.value,
                    )

                if iqama_documents:
                    save_media_for_employee(
                        media_urls_json=[iqama_documents],
                        obj=employee,
                        user=None,
                        media_type=MediaType.IQAMA.value,
                    )

                if passport_documents:
                    save_media_for_employee(
                        media_urls_json=[passport_documents],
                        obj=employee,
                        user=None,
                        media_type=MediaType.PASSPORT.value,
                    )

                if skills:
                    employee.skills.add(*skills)

                successful_count += 1

            except Exception as e:
                errors.append(f"Row {row_number}: Unexpected error - {str(e)}")

        return {
            "details": "Bulk employee creation completed.",
            "data": {"uploaded_count": successful_count, "errors": errors},
        }

    except Exception as e:
        return {"error": f"File processing error: {str(e)}"}

    finally:
        if os.path.exists(file_path):
            os.remove(file_path)


@shared_task(queue="default", routing_key="task.process_service_provider_csv_worker")
def process_service_provider_csv_worker(file_path: str) -> Dict:
    """Process CSV/Excel file containing service provider data."""
    try:
        file_extension = os.path.splitext(file_path)[1].lower()
        try:
            if file_extension in [".xlsx", ".xls"]:
                df = pd.read_excel(
                    file_path, sheet_name="Service Providers Data", dtype=str
                )
            else:
                df = pd.read_csv(file_path, dtype=str)
        except Exception as e:
            return {"error": f"Failed to read file: {str(e)}"}

        # Clean column names
        df.columns = df.columns.str.strip()

        if df.empty:
            return {"error": "File is empty"}

        successful_count = 0
        errors = []

        for index, row in df.iterrows():
            row_number = index + 2
            try:
                # Validate Contact Person Name
                contact_person_name = str(row.get("Contact Person Name", "")).strip()
                first_name, last_name, name_error = validate_contact_person_name(
                    contact_person_name, row_number
                )
                if name_error:
                    errors.append(name_error)
                    continue

                # Validate Company Name
                company_name = str(row.get("Company Name", "")).strip()
                if not company_name:
                    errors.append(f"Row {row_number}: Company Name is required.")
                    continue

                # Validate Phone
                phone_number = str(row.get("Phone", "")).strip()
                phone_error = validate_phone_number(
                    phone_number, row_number, kind="service_provider"
                )
                if phone_error:
                    errors.append(phone_error)
                    continue

                profile_picture = _validate_media_value(
                    row.get("Images"), [".png", ".jpg"]
                )

                # Validate CRN
                crn = str(row.get("CRN", "")).strip()
                if not crn or not any(c.isdigit() for c in crn):
                    errors.append(f"Row {row_number}: CRN must contain numbers.")
                    continue

                # Validate VAT Number
                vat_number = str(row.get("VAT Number", "")).strip()
                if not vat_number or not any(c.isdigit() for c in vat_number):
                    errors.append(f"Row {row_number}: VAT Number must contain numbers.")
                    continue

                # Validate IBAN Number
                iban_number = str(row.get("IBAN Number", "")).strip()
                if not iban_number or not re.match(
                    r"^[A-Z]{2}[0-9A-Z]+$", iban_number.replace(" ", "")
                ):
                    errors.append(f"Row {row_number}: IBAN Number format is invalid.")
                    continue

                # Validate Address
                address = str(row.get("Address", "")).strip()
                if not address:
                    errors.append(f"Row {row_number}: Address is required.")
                    continue

                # Validate Jobs at a time
                jobs_at_time = str(row.get("Jobs at a time", "")).strip()
                try:
                    workload_limit = int(float(jobs_at_time))
                    if workload_limit < 1:
                        errors.append(
                            f"Row {row_number}: Jobs at a time must be at least 1."
                        )
                        continue
                except (ValueError, TypeError):
                    errors.append(
                        f"Row {row_number}: Jobs at a time must be a valid number."
                    )
                    continue

                effective_date = now().date()

                # Validate payment details
                payment_type, commission, base_salary, payment_error = (
                    validate_payment_details(
                        row.get("Payment Type", ""),
                        row.get("Commission %age", ""),
                        row.get("Base Salary", ""),
                        row_number,
                    )
                )
                if payment_error:
                    errors.append(payment_error)
                    continue

                # Process shifts
                shifts = parse_shifts(
                    row.get("Service Days", ""), row.get("Service Time", "")
                )

                # Process skills
                skills = get_or_create_skills(row.get("Skillset", ""), Skill)

                # Create ServiceProvider instance
                service_provider = ServiceProvider(
                    first_name=first_name,
                    last_name=last_name,
                    phone_number=phone_number,
                    username=phone_number,
                    company_name=company_name,
                    company_registration_number=crn,
                    vat_number=vat_number,
                    iban_number=iban_number,
                    workload_limit=workload_limit,
                    address=address,
                    payment_type=payment_type,
                    payment_type_additional_pay=commission,
                    base_salary=base_salary,
                    shifts=shifts,
                    effective_date=effective_date,
                    profile_picture=profile_picture,
                    status="Onboarded",
                )
                service_provider.set_unusable_password()
                service_provider.save()

                if profile_picture:
                    save_media_for_employee(
                        media_urls_json=[profile_picture],
                        obj=service_provider,
                        user=None,
                        media_type=MediaType.DEFAULT.value,
                    )

                if skills:
                    service_provider.skills.add(*skills)

                successful_count += 1

            except ValidationError as e:
                errors.append(str(e))
            except Exception as e:
                errors.append(f"Row {row_number}: Unexpected error - {str(e)}")

        return {
            "details": "Service provider creation completed.",
            "data": {"uploaded_count": successful_count, "errors": errors},
        }

    except Exception as e:
        return {"error": f"File processing error: {str(e)}"}

    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
