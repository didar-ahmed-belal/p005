from django.db import models
from users.models import BaseModel
from common.models import Category
from .enums import FilterType


class FilterByType(BaseModel):
    name = models.CharField(max_length=255, null=False) 
    filter_type = models.CharField(
        max_length=50,
        choices=FilterType.choices(),
        default=FilterType.CHECKBOX,
    )
    categories = models.ManyToManyField(
        Category,
        related_name='filters_by_type',
        blank=True,
        help_text="Categories associated with this filter type."
    )

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"])]
        verbose_name_plural = "filters by type"

    def __str__(self):
        return f"FilterByType: {self.name} ({self.filter_type})"


class FilterOption(BaseModel):
    filter_by_type = models.ForeignKey(
        FilterByType,
        on_delete=models.CASCADE,
        related_name='options'
    )
    value = models.CharField(max_length=255, null=False)

    class Meta:
        ordering = ["value"]
        indexes = [models.Index(fields=["value"])]
        verbose_name_plural = "filter options"
        unique_together = ('filter_by_type', 'value')

    def __str__(self):
        return f"FilterOption: {self.value} (Type: {self.filter_by_type.name})"
