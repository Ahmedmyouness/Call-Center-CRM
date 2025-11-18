from django.contrib import admin
from .models import UserProfile, Donor, CallRecord


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")
    list_filter = ("role",)
    search_fields = ("user__username", "user__email")


@admin.register(Donor)
class DonorAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "address")
    search_fields = ("name", "phone")


@admin.register(CallRecord)
class CallRecordAdmin(admin.ModelAdmin):
    list_display = (
        "donor",
        "date",
        "amount",
        "is_donation",
        "donation_type",
        "created_by",
    )
    list_filter = ("is_donation", "donation_type", "date")
    search_fields = ("donor__name", "donor__phone", "receipt_number")
