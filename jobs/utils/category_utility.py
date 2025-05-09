from collections import defaultdict
import json

from django.forms import ValidationError

from jobs.models.attachment import Attachment


def extract_images(files):
    """
    this function extracts images file from queryDict and convert them into simple dict with the indices.
    """
    images_dict = defaultdict(list)

    for key, file_list in files.lists():
        if "children" in key and "images" in key:
            keys = key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
            child_index = keys[1]
            images_dict[child_index].extend(file_list)

    return images_dict


def save_attachments(images_by_child, category_lookup, user):
    """
    Function to save attachments for a job Category.
    This can be reused across create, update, and partial_update methods.
    """
    try:

        attachments = []
        for child_index, files in images_by_child.items():
            sub_category = category_lookup.get(child_index)
            if sub_category:
                for file in files:
                    attachments.append(
                        Attachment(category=sub_category, media=file, upload_by=user)
                    )

        if attachments:
            Attachment.objects.bulk_create(attachments)
    except Exception as e:
        return ValidationError(
            f"Error Occured while trying to save attachments while Adding Attachments"
        )


def delete_attachments(subcategory):
    """
    Function to delete attachments for a job category.
    This can be reused across create, update, and partial_update methods.
    """
    try:

        attachments = Attachment.objects.filter(category=subcategory).all()
        for attachment in attachments:
            attachment.delete()

    except Exception as e:
        return Exception(
            f"Error occured while deleting the attachments for subcategory {subcategory}"
        )


def convert_dict_to_list(dict_data):
    """Recursively converts dicts with integer keys to lists"""
    if isinstance(dict_data, dict):
        try:
            keys = list(dict_data.keys())
            if all(k.isdigit() for k in keys):
                return [
                    convert_dict_to_list(dict_data[k]) for k in sorted(keys, key=int)
                ]
            else:
                return {k: convert_dict_to_list(v) for k, v in dict_data.items()}
        except AttributeError:
            return dict_data
    elif isinstance(dict_data, list):
        return [convert_dict_to_list(i) for i in dict_data]
    else:
        return dict_data


def is_valid_structure(data):
    if "name" not in data or data["name"] == "":
        raise Exception(
            f"Please provide name for Category '{data.get('name', 'Unknown')}'."
        )
    if (
        "children" not in data
        or not isinstance(data["children"], list)
        or not data["children"]
    ):
        raise Exception(
            f"Please add at least one Sub Category under the main category.{data.get('name', 'Unknown')}"
        )

    for child in data["children"]:
        if child["name"] == "":
            raise Exception(
                f"Please provide name for Sub Category '{child.get('name', 'Unknown')}'."
            )
        if (
            "type" not in child
            or not isinstance(child["type"], list)
            or not child["type"]
        ):
            raise Exception(
                f"Please add at least one Job Type under the Sub Category '{child.get('name', 'Unknown')}'."
            )
        for job_type in child["type"]:

            required_fields = [
                "job_type",
                "name",
                "no_of_employees",
                "number_of_hours",
                "price",
                "skills",
            ]
            for field in required_fields:
                if field not in job_type:
                    raise Exception(
                        f"Missing '{field}' in job type under Sub Category '{child.get('name', 'Unknown')}'."
                    )
            if (
                not isinstance(job_type["job_type"], str)
                or not job_type["job_type"].strip()
            ):
                raise Exception("Please provide a valid job_type.")

            if not isinstance(job_type["name"], str) or not job_type["name"].strip():
                raise Exception("Please provide a valid name in job type.")

            if not isinstance(job_type["no_of_employees"], (str, int)):
                raise Exception(
                    "Invalid 'no_of_employees', should be string or integer."
                )

            if not isinstance(job_type["number_of_hours"], (str, int)):
                raise Exception(
                    "Invalid 'number_of_hours', should be string or integer."
                )

            if not isinstance(job_type["price"], (int, float)):
                raise Exception("Invalid 'price', should be a number.")
            if job_type["price"] <= 0:
                raise Exception("Invalid 'price', should be a positive number.")

            if not isinstance(job_type["skills"], list):
                raise Exception("Invalid 'skills', should be a list.")

    return True


def parse_nested_querydict(querydict):
    """Convert QueryDict into a proper nested dictionary, handling files correctly"""
    try:
        data = defaultdict(dict)

        for key, value in querydict.lists():
            if isinstance(value[0], str):
                keys = (
                    key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
                )
                temp = data
                for k in keys[:-1]:
                    temp = temp.setdefault(k, {})

                try:
                    parsed_value = json.loads(value[0])
                    temp[keys[-1]] = parsed_value
                except (json.JSONDecodeError, TypeError):
                    temp[keys[-1]] = value[0]

        return convert_dict_to_list(data)
    except Exception:
        return Exception("Please provide valid data structure")


def extract_deleted_ids(current, parent):
    """
    Function to compare previous and current instance and extract the ids that have been deleted by user while updating the category.
    """
    request_category_ids = set(item["id"] for item in current if "id" in item)
    existing_children_ids = set(child.id for child in parent)
    ids_to_remove = existing_children_ids - request_category_ids
    return ids_to_remove
