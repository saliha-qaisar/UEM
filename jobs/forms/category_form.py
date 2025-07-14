from django import forms

from jobs.models import Category, CategoryType


class CatgeoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = "__all__"

    def clean(self):
        """
        Checks that all the words belong to the sentence's language.
        """
        if self.cleaned_data.get("category_type") in CategoryType.get_all_last_nodes():

            if not self.cleaned_data.get("price_per_unit").exists():
                raise forms.ValidationError("Prices are required for job-sub-category.")
            if not self.cleaned_data.get("skills").exists():
                raise forms.ValidationError("Skills are required for job-sub-category.")

        return self.cleaned_data
