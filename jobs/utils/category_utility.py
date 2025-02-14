from collections import defaultdict
import json

from django.forms import ValidationError

from jobs.models.attachment import Attachment


def extract_images(files):
    images_dict = defaultdict(list)

    for key, file_list in files.lists():  # Get lists of files
        if "children" in key and "images" in key:
            keys = key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
            child_index = keys[1]  # Extract the child index
            images_dict[child_index].extend(file_list)  # Store files under child index

    return images_dict  # Returns a dict of {child_index: [file1, file2, ...]}


def save_attachments(images_by_child, category_lookup, user):
    """
    Function to save attachments for a job.
    This can be reused across create, update, and partial_update methods.
    """
    try:

        attachments = []
        for child_index, files in images_by_child.items():
            sub_category = category_lookup.get(child_index)  # Get subcategory instance
            if sub_category:
                for file in files:
                    attachments.append(
                        Attachment(category=sub_category, media=file, upload_by=user)
                    )

        # Bulk insert all attachments
        if attachments:
            Attachment.objects.bulk_create(attachments)
    except Exception as e:
        return ValidationError(
            f"Error Occured while trying to save attachment for {sub_category.name}"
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
            f"Error occured while deleting the attachments for subcategory{subcategory}"
        )


def convert_dict_to_list(d):
    """Recursively converts dicts with integer keys to lists"""
    if isinstance(d, dict):
        try:
            keys = list(d.keys())
            if all(k.isdigit() for k in keys):
                return [convert_dict_to_list(d[k]) for k in sorted(keys, key=int)]
            else:
                return {k: convert_dict_to_list(v) for k, v in d.items()}
        except AttributeError:
            return d
    elif isinstance(d, list):
        return [convert_dict_to_list(i) for i in d]
    else:
        return d


def parse_nested_querydict(querydict):
    """Convert QueryDict into a proper nested dictionary, handling files correctly"""
    data = defaultdict(dict)

    for key, value in querydict.lists():
        if isinstance(value[0], str):
            keys = key.replace("][", ".").replace("[", ".").replace("]", "").split(".")
            temp = data
            for k in keys[:-1]:
                temp = temp.setdefault(k, {})

            try:
                parsed_value = json.loads(value[0])  # Convert "[1,4]" to [1,4]
                temp[keys[-1]] = parsed_value
            except (json.JSONDecodeError, TypeError):
                temp[keys[-1]] = value[0]

    return convert_dict_to_list(data)


def extract_deleted_ids(current, parent):
    request_category_ids = set(item["id"] for item in current if "id" in item)
    existing_children_ids = set(child.id for child in parent)
    ids_to_remove = existing_children_ids - request_category_ids
    return ids_to_remove
