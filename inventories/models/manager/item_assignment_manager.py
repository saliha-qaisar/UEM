from django.db import models


class ItemAssignmentManager(models.Manager):
    """
    Manager to handle queries related to ItemAssignment.
    """

    def latest_assignment(self, item_instance):
        """
        Retrieves the latest assignment for the given item instance.
        """
        return self.filter(item_instance=item_instance).order_by("-assigned_on").first()

    def all_assignments(self, item_instance):
        """
        Retrieves all assignments for the given item instance in chronological order.
        """
        return self.filter(item_instance=item_instance).order_by("assigned_on")
