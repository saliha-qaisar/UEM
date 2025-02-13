from django.db import models
from django.core.exceptions import ValidationError
from users.models.timestamp import Timestamp


class CategoryType(Timestamp):
    """
    Model to represent Types of job categories
    Like Tier 1 and Teir 2.
    """

    name = models.CharField(max_length=250, unique=True)
    allowed_parent_types = models.ManyToManyField(
        "self",
        symmetrical=False,
        blank=True,
        related_name="allowed_parents",
        through="AllowedParentType",
    )

    def __str__(self):
        """
        String representation of the Job Category Type object.
        """
        return self.name

    def add_parent(self, parent):
        """
        Add a parent category type to this instance.
        """
        if self == parent:
            raise ValidationError("A category cannot be its own parent.")
        AllowedParentType.objects.create(
            parent_entity_type=parent, child_entity_type=self
        )

    def add_child(self, child):
        """
        Add a child category type to this instance.
        """
        if self == child:
            raise ValidationError("A category cannot be its own child.")
        AllowedParentType.objects.create(
            parent_entity_type=self, child_entity_type=child
        )

    def _get_hierarchy(self):
        """
        Recursively fetch the hierarchy starting from this node.
        Returns a list of CategoryType objects in hierarchical order.
        """
        hierarchy = [self]  # Start with the current node
        children = (
            self.allowed_types_as_parent.all()
        )  # Get all children of the current node

        for child in children:
            hierarchy.extend(
                child.child_entity_type._get_hierarchy()
            )  # Recursively fetch children's hierarchy

        return hierarchy

    def has_children(self):
        """
        Check if this CategoryType has any children.
        """
        return self.allowed_types_as_parent.exists()

    @classmethod
    def get_full_hierarchy(cls):
        """
        Fetch the full hierarchy starting from all top-level parents.
        Returns a list of CategoryType objects in hierarchical order.
        """
        top_level_parents = cls.objects.filter(
            allowed_types_as_child__isnull=True
        )  # Nodes with no parents
        hierarchy = []

        for parent in top_level_parents:
            hierarchy.extend(
                parent._get_hierarchy()
            )  # Fetch hierarchy for each top-level parent

        return hierarchy

    def _get_last_nodes(self):
        """
        Recursively fetch the last nodes (nodes with no children) starting from this node.
        Returns a list of CategoryType objects that are last nodes.
        """
        last_nodes = []
        if not self.has_children():
            # If this node has no children, it's a last node
            last_nodes.append(self)
        else:
            # Recursively check children
            for child in self.allowed_types_as_parent.all():
                last_nodes.extend(child.child_entity_type._get_last_nodes())
        return last_nodes

    @classmethod
    def get_all_last_nodes(cls):
        """
        Fetch all last nodes (nodes with no children) in the hierarchy.
        Returns a list of CategoryType objects that are last nodes.
        """
        top_level_parents = cls.objects.filter(allowed_types_as_child__isnull=True)
        last_nodes = []

        for parent in top_level_parents:
            last_nodes.extend(parent._get_last_nodes())

        return last_nodes


class AllowedParentType(models.Model):
    """
    Model to represent Allowed Parent Types.
    """

    parent_entity_type = models.ForeignKey(
        CategoryType, on_delete=models.CASCADE, related_name="allowed_types_as_parent"
    )
    child_entity_type = models.ForeignKey(
        CategoryType, on_delete=models.CASCADE, related_name="allowed_types_as_child"
    )

    def is_circular(self):
        """
        Check for circular relationships by traversing the parent-child hierarchy.
        """
        parent = self.parent_entity_type
        child = self.child_entity_type

        while parent:
            if parent == child:
                return True

            if not parent.pk:
                return False

            parent_relation = AllowedParentType.objects.filter(
                child_entity_type=parent
            ).first()
            parent = parent_relation.parent_entity_type if parent_relation else None

        return False

    def clean(self):
        """
        Validate that:
        1. A child cannot have multiple parents.
        2. A parent cannot have multiple children.
        3. A category cannot be its own parent.
        4. No circular relationships exist.
        """
        # A category cannot be its own parent
        if self.parent_entity_type == self.child_entity_type:
            raise ValidationError("A category cannot be its own parent.")

        # A child cannot have multiple parents
        if AllowedParentType.objects.filter(
            child_entity_type=self.child_entity_type
        ).exists():
            raise ValidationError("A child cannot have multiple parents.")

        # A parent cannot have multiple children
        if AllowedParentType.objects.filter(
            parent_entity_type=self.parent_entity_type
        ).exists():
            raise ValidationError("A parent cannot have multiple children.")

        # Check for circular relationships
        if self.is_circular():
            raise ValidationError("Circular relationship detected.")

        super().clean()

    def save(self, *args, **kwargs):
        """
        Override the save method to ensure that category is only saved if valid.
        """
        self.full_clean()

        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                name="%(app_label)s_%(class)s_unique_relationships",
                fields=["parent_entity_type", "child_entity_type"],
            ),
        ]
