# core/models.py
from django.db import models
from django.contrib.auth.models import User


class Donor(models.Model):
    name = models.CharField("اسم المتبرع", max_length=200)
    phone = models.CharField("رقم التليفون", max_length=20, db_index=True)
    address = models.CharField("العنوان", max_length=255, blank=True)

    def __str__(self):
        return f"{self.name} - {self.phone}"


class CallRecord(models.Model):
    DONATION_TYPE_CHOICES = (
        ("CASH", "نقدي"),
        ("IN_KIND", "عيني"),
    )

    donor = models.ForeignKey(Donor, on_delete=models.CASCADE, related_name="calls")
    date = models.DateField("تاريخ الاتصال")
    amount = models.DecimalField("قيمة التبرع", max_digits=12, decimal_places=2, default=0)
    is_donation = models.BooleanField("تبرع تم؟", default=False)
    donation_type = models.CharField(
        "نوع التبرع", max_length=10, choices=DONATION_TYPE_CHOICES, blank=True
    )
    notes = models.TextField("ملاحظات", blank=True)
    receipt_number = models.CharField("رقم الإيصال", max_length=50, blank=True)

    # ✅ معلومات التذكير (المتابعة)
    follow_up_date = models.DateField(
        "تاريخ المتابعة", null=True, blank=True, help_text="مثال: 2025-11-20"
    )
    follow_up_time = models.TimeField(
        "وقت المتابعة", null=True, blank=True, help_text="مثال: 14:30"
    )
    follow_up_note = models.CharField(
        "ملاحظة التذكير", max_length=255, blank=True, help_text="مثلاً: يتصل بعد المرتب"
    )
    follow_up_done = models.BooleanField(
        "تمت المتابعة؟", default=False
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="calls_created",
        verbose_name="المستخدم",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor} - {self.date} - {self.amount}"


class UserProfile(models.Model):
    ROLE_CHOICES = (
        ("ADMIN", "حساب رئيسي"),
        ("AGENT", "حساب فرعي"),
    )

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="المستخدم",
    )
    role = models.CharField(
        "الصلاحية",
        max_length=10,
        choices=ROLE_CHOICES,
        default="AGENT",
    )

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"