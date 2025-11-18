from django.utils import timezone
from .models import CallRecord
from .views import is_admin


def reminders_processor(request):
    if not request.user.is_authenticated:
        return {}

    now = timezone.localtime()
    today = now.date()

    qs = CallRecord.objects.filter(
        follow_up_date=today,
        follow_up_done=False,
    ).select_related("donor", "created_by")

    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)

    reminder_message = ""
    if qs.exists():
        first = qs.first()
        donor_name = first.donor.name if first.donor else "متبرع"
        reminder_message = f"تذكير اليوم: تواصل مع {donor_name} بخصوص المتابعة."

    return {
        "reminder_message": reminder_message,
        "has_reminders": qs.exists(),
    }