import json
from collections import defaultdict

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.forms import ValidationError

from jobs.enums.categories_type import CategoryTypes
from jobs.models import Media, SegregationType
from jobs.utils.job_utility import get_jobs_against_sub_category, get_jobs_by_type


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


def save_attachments(media_by_child, category_lookup, user):
    content_type = ContentType.objects.get(model="category")  # Make sure it's lowercase

    media_instances = []
    for child_index, oss_urls in media_by_child.items():
        sub_category = category_lookup.get(child_index)
        if sub_category:
            for media_info in oss_urls:
                media_instances.append(
                    Media(
                        content_type=content_type,
                        object_id=sub_category.id,
                        oss_object_key=media_info,
                        # metadata=media_info.get("metadata", {}),
                        upload_by=user,
                    )
                )
    if media_instances:
        Media.objects.bulk_create(media_instances)


def delete_attachments(subcategory):
    try:
        content_type = ContentType.objects.get_for_model(subcategory)
        media_files = Media.objects.filter(
            content_type=content_type, object_id=subcategory.id
        )

        if media_files.exists():
            media_files.delete()
    except Exception as e:
        raise Exception(
            f"Error occurred while deleting media for subcategory {subcategory}: {e}"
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


def delete_sub_category(sub_category):
    """
    Function  To delete sub category or its parent if the subcategory is the last node.
    """
    try:
        sub_category_job_counts = get_jobs_against_sub_category(
            sub_category.id, active=False
        ).count()

        if sub_category_job_counts > 0:
            raise Exception(
                "This Sub Category cannot be deleted as there are {sub_category_job_counts} jobs associated with it."
            )

        if sub_category.is_only_in_hierarchy():
            sub_category.parent_category.delete()
        else:
            sub_category.delete()
    except Exception as e:
        raise e


def delete_type(type):
    """
    Function To delete TYPE/SEGREGATION TYPE  or its parent if the TYPE/SEGREGATION TYPE is the last node.
    """
    try:
        type_job_counts = get_jobs_by_type(type.id).count()
        if type_job_counts > 0:
            raise Exception(
                "This type cannot be deleted as there are {type_job_counts} jobs associated with it."
            )
        if type.is_only_in_hierarchy():
            delete_sub_category(type.category)
        else:
            type.delete()
    except Exception as e:
        raise e


def toggle_children_and_segregations(category, new_status):
    """
    Recursively enable or disable all child categories and their segregation types.

    Args:
        category: The root category instance.
        new_status: Boolean value to set for `is_active`.
    """
    visited = set()

    @transaction.atomic
    def _toggle_recursive(cat):
        if cat.id in visited:
            return
        visited.add(cat.id)

        if cat.is_active != new_status:
            cat.is_active = new_status
            cat.save(update_fields=["is_active"])

        SegregationType.objects.filter(category=cat).exclude(
            is_active=new_status
        ).update(is_active=new_status)

        for child in cat.children.all():
            _toggle_recursive(child)

    _toggle_recursive(category)


def toggle_sub_category_status(category, status=None):
    """
    Toggle a sub-category's is_active status or optionally set it to whatever status is provided, handle its segregation types,
    and optionally disable its parent if it's the last active child.

    Raises:
        Exception: If trying to enable while parent is inactive.
    Returns:
        bool: New is_active status.
    """

    new_status = status

    if (
        new_status is True
        and category.parent_category
        and not category.parent_category.is_active
    ):
        raise Exception(
            "Parent Category is not active. You cannot activate the sub category."
        )

    with transaction.atomic():

        category.is_active = new_status
        category.save(update_fields=["is_active"])

        SegregationType.objects.filter(category=category).exclude(
            is_active=new_status
        ).update(is_active=new_status)

        if category.parent_category:
            if category.is_only_in_hierarchy(active=True):
                category.parent_category.is_active = new_status
                category.parent_category.save(update_fields=["is_active"])

    return new_status
