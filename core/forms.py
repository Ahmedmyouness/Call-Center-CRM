# core/forms.py
from django import forms
from .models import CallRecord


class CallRecordForm(forms.ModelForm):
    class Meta:
        model = CallRecord
        fields = [
            "donor",
            "date",
            "amount",
            "is_donation",
            "donation_type",
            "notes",
            "receipt_number",
            # ✅ حقول التذكير:
            "follow_up_date",
            "follow_up_time",
            "follow_up_note",
            "follow_up_done",
        ]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "amount": forms.NumberInput(attrs={"class": "form-control"}),
            "donation_type": forms.Select(attrs={"class": "form-select"}),
            "notes": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
            "receipt_number": forms.TextInput(attrs={"class": "form-control"}),

            # ✅ Widgets التذكير:
            "follow_up_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "follow_up_time": forms.TimeInput(
                attrs={"type": "time", "class": "form-control"}
            ),
            "follow_up_note": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "follow_up_done": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
        }