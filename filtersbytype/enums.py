from enum import Enum

class FilterType(str, Enum):

    CHECKBOX = "checkbox"
    RADIO = "radio"

    @classmethod
    def choices(cls):
        return [(status.value, status.name.replace('_', ' ').title()) for status in cls]