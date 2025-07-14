from django.db import models

from users.models.vendor import Vendor


class VendorDocument(models.Model):
    """
    Separate table for storing multiple attachments for each vendor.
    """

    vendor = models.ForeignKey(
        Vendor, on_delete=models.CASCADE, related_name="documents"
    )
    document = models.CharField(max_length=1000, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Document for {self.vendor.company_name} - {self.document.name}"
