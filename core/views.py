from datetime import date
import csv
import openpyxl
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from django.template.loader import get_template
from xhtml2pdf import pisa
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.db import models
from openpyxl import Workbook
from django.db.models import Q , Sum , Count
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.core.paginator import Paginator
from openpyxl.styles import Font
from .models import Donor, CallRecord
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os
from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from .models import Donor, CallRecord, UserProfile   # تأكد إن UserProfile متضاف هنا
from django.utils.dateparse import parse_date
from django.shortcuts import render
import arabic_reshaper
from django.template.loader import render_to_string
#from weasyprint import HTML
from bidi.algorithm import get_display
from django.contrib.auth.decorators import login_required, user_passes_test
from datetime import date
import csv
from django import forms

from .utils import is_admin  # لو عندك فنكشن is_admin جاهزة
from django.contrib import messages
from django.utils import timezone
from .forms import CallRecordForm
from .utils import is_admin
from openpyxl.drawing.image import Image as XLImage












def is_admin(user):
    return hasattr(user, "profile") and user.profile.role == "ADMIN"


@login_required
def dashboard(request):
    qs = CallRecord.objects.all()
    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)

    # إجمالي / نسبة التبرعات
    total_calls = qs.count()
    total_donations = qs.filter(is_donation=True).count()
    total_amount = qs.filter(is_donation=True).aggregate(total=Sum("amount"))["total"] or 0
    donation_rate = (total_donations / total_calls * 100) if total_calls > 0 else 0

    # إحصائيات آخر 7 أيام (للـ Chart)
    today = timezone.now().date()
    from_date = today - timezone.timedelta(days=6)

    last_days_qs = (
        qs.filter(date__gte=from_date, date__lte=today)
        .values("date")
        .annotate(
            calls_count=Count("id"),
            donations_count=Count("id", filter=models.Q(is_donation=True)),
        )
        .order_by("date")
    )

    labels, calls_data, donations_data = [], [], []
    for i in range(7):
        d = from_date + timezone.timedelta(days=i)
        labels.append(d.strftime("%d-%m"))
        day_record = next((r for r in last_days_qs if r["date"] == d), None)
        if day_record:
            calls_data.append(day_record["calls_count"])
            donations_data.append(day_record["donations_count"])
        else:
            calls_data.append(0)
            donations_data.append(0)

    # إحصائيات هذا الشهر
    month = today.month
    year = today.year
    month_qs = qs.filter(date__year=year, date__month=month)
    month_calls = month_qs.count()
    month_donations = month_qs.filter(is_donation=True).count()
    month_amount = month_qs.filter(is_donation=True).aggregate(total=Sum("amount"))["total"] or 0

    context = {
        "total_calls": total_calls,
        "total_donations": total_donations,
        "total_amount": total_amount,
        "donation_rate": round(donation_rate, 2),
        "chart_labels": labels,
        "chart_calls": calls_data,
        "chart_donations": donations_data,
        "month_calls": month_calls,
        "month_donations": month_donations,
        "month_amount": month_amount,
    }
    return render(request, "core/dashboard.html", context)


def is_admin(user):
    return hasattr(user, "profile") and user.profile.role == "ADMIN"


def admin_required(view_func):
    """Decorator بسيط يسمح بدخول الأدمن فقط."""
    return user_passes_test(is_admin)(view_func)



@login_required
def user_edit(request, pk):
    if not is_admin(request.user):
        return redirect("dashboard")

    user = get_object_or_404(User, pk=pk)

    class UserForm(forms.ModelForm):
        class Meta:
            model = User
            fields = ("username", "first_name", "last_name", "email")

    profile, _ = UserProfile.objects.get_or_create(user=user)

    if request.method == "POST":
        form = UserForm(request.POST, instance=user)
        role = request.POST.get("role", profile.role or "AGENT")

        if form.is_valid():
            form.save()
            profile.role = role
            profile.save()
            messages.success(request, "تم تحديث المستخدم بنجاح.")
            return redirect("user_list")
    else:
        form = UserForm(instance=user)
        role = profile.role or "AGENT"

    return render(
        request,
        "core/user_edit.html",
        {"form": form, "user_obj": user, "role": role},
    )





@login_required
def donor_detail(request, pk):
    donor = get_object_or_404(Donor, pk=pk)

    calls_qs = donor.calls.select_related("created_by").order_by("-date", "-created_at")

    # لو مش أدمن يشوف المكالمات اللي هو عملها بس
    if not is_admin(request.user):
        calls_qs = calls_qs.filter(created_by=request.user)

    total_calls = calls_qs.count()
    total_donations = calls_qs.filter(is_donation=True).count()
    total_amount = calls_qs.filter(is_donation=True).aggregate(
        total=Sum("amount")
    )["total"] or 0

    context = {
        "donor": donor,
        "calls": calls_qs,
        "total_calls": total_calls,
        "total_donations": total_donations,
        "total_amount": total_amount,
    }
    return render(request, "core/donor_detail.html", context)



@login_required
def donor_search(request):
    query = (request.GET.get("phone") or "").strip()

    donor = None          # متبرع واحد لو جت نتيجة واحدة
    donors = []           # كل المتبرعين اللي مطابقين
    calls = []
    total_calls = 0
    total_donations = 0
    total_amount = 0

    if query:
        # رجّع كل المتبرعين اللي الاسم أو التليفون فيهم الـ query
        donors = list(
            Donor.objects.filter(
                Q(phone__icontains=query) |
                Q(name__icontains=query)
            ).order_by("name")
        )

        # لو لقى متبرع واحد بس → اعمل له نفس الإحصائيات القديمة
        if len(donors) == 1:
            donor = donors[0]
            calls = donor.calls.order_by("-date", "-created_at")
            total_calls = calls.count()
            total_donations = calls.filter(is_donation=True).count()
            total_amount = (
                calls.filter(is_donation=True)
                .aggregate(total=Sum("amount"))["total"]
                or 0
            )

    context = {
        "query": query,
        "donor": donor,
        "donors": donors,              # ✅ جديد
        "calls": calls,
        "total_calls": total_calls,
        "total_donations": total_donations,
        "total_amount": total_amount,
    }
    return render(request, "core/donor_search.html", context)



@login_required
def donor_detail(request, pk):
    donor = get_object_or_404(Donor, pk=pk)

    # كل المكالمات المتعلقة بهذا المتبرّع
    calls_qs = donor.calls.select_related("created_by").order_by("-date", "-created_at")

    # لو مش أدمن → يشوف بس مكالماته هو مع هذا المتبرّع
    if not is_admin(request.user):
        calls_qs = calls_qs.filter(created_by=request.user)

    total_calls = calls_qs.count()
    total_donations = calls_qs.filter(is_donation=True).count()
    total_amount = (
        calls_qs.filter(is_donation=True).aggregate(total=Sum("amount"))["total"] or 0
    )

    context = {
        "donor": donor,
        "calls": calls_qs,
        "total_calls": total_calls,
        "total_donations": total_donations,
        "total_amount": total_amount,
    }
    return render(request, "core/donor_detail.html", context)





@login_required
# … باقي الـ imports

@login_required
def call_create(request):
    if request.method == "POST":
        # ==========================
        # بيانات المتبرع
        # ==========================
        name = request.POST.get("name")
        phone = request.POST.get("phone") or ""
        phone = phone.strip().replace(" ", "")

        # ✅ تأمين رقم التليفون – نثبّت +20 تلقائيًا
        if phone.startswith("0"):
            # مثال: 0100...  ⇒ +20100...
            phone = "+2" + phone
        elif phone.startswith("00"):
            # مثال: 00201... ⇒ +201...
            phone = "+" + phone[2:]
        elif not phone.startswith("+"):
            # أي رقم مش بادئ بـ + نضيف له +20
            phone = "+2" + phone

        address = request.POST.get("address")

        # ==========================
        # تاريخ المكالمة
        # ==========================
        date_str = request.POST.get("date")
        if date_str:
            call_date = date.fromisoformat(date_str)
        else:
            call_date = date.today()

        # ==========================
        # مبلغ التبرع
        # ==========================
        amount_str = request.POST.get("amount") or "0"
        try:
            amount = float(amount_str)
        except ValueError:
            amount = 0.0

        donation_type = request.POST.get("donation_type") or ""
        notes = request.POST.get("notes") or ""
        receipt_number = request.POST.get("receipt_number") or ""
        is_donation = request.POST.get("is_donation") == "on"

        # ==========================
        # 🔔 بيانات الـ Reminder
        # ==========================
        follow_up_date_str = request.POST.get("follow_up_date") or ""
        if follow_up_date_str:
            follow_up_date = date.fromisoformat(follow_up_date_str)
        else:
            follow_up_date = None

        follow_up_note = request.POST.get("follow_up_note") or ""

        # ==========================
        # حفظ/تحديث المتبرع
        # ==========================
        donor, created = Donor.objects.get_or_create(
            phone=phone,  # 👈 هنا بنستخدم الرقم بعد ما اتظبط
            defaults={"name": name, "address": address},
        )
        if not created:
            donor.name = name
            donor.address = address
            donor.save()

        # ==========================
        # إنشاء سجل المكالمة
        # ==========================
        CallRecord.objects.create(
            donor=donor,
            date=call_date,
            amount=amount,
            is_donation=is_donation,
            donation_type=donation_type,
            notes=notes,
            receipt_number=receipt_number,
            created_by=request.user,
            follow_up_date=follow_up_date,
            follow_up_note=follow_up_note,
            # follow_up_done = False (من الموديل)
        )

        return redirect("dashboard")

    return render(request, "core/call_form.html")


from django.utils.dateparse import parse_date
# ... باقي الـ imports عندك فوق

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
# باقي الـ imports بتاعتك...
# from django.contrib.auth.decorators import login_required
# ...

def custom_login(request):
    # لو المستخدم داخل بالفعل، وفتح صفحة login تاني يرجع للداشبورد
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username") or ""
        password = request.POST.get("password") or ""
        remember = request.POST.get("remember_me")  # on / None

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)

            # ✅ تفعيل "تذكرني"
            if remember:
                # 30 يوم
                request.session.set_expiry(60 * 60 * 24 * 30)
            else:
                # الجلسة تنتهي عند إغلاق المتصفح
                request.session.set_expiry(0)

            # رجّعه على الداشبورد
            return redirect("dashboard")
        else:
            # لو البيانات غلط
            context = {"login_error": "اسم المستخدم أو كلمة المرور غير صحيحة"}
            return render(request, "core/login.html", context)

    # أول مرة يفتح الصفحة (GET)
    return render(request, "core/login.html")

@login_required
def call_list(request):
    qs = CallRecord.objects.select_related("donor", "created_by").order_by("-date", "-created_at")

    # ---------- صلاحيات ----------
    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)
        users = []
    else:
        users = User.objects.all()

    # ---------- فلاتر GET ----------
    selected_user_id = request.GET.get("user") or ""
    start_date = request.GET.get("start_date") or ""
    end_date = request.GET.get("end_date") or ""
    donation = request.GET.get("donation") or ""        # 'yes' / 'no' / ''
    donation_type = request.GET.get("donation_type") or ""
    q = request.GET.get("q") or ""   # نص البحث

    # فلتر المستخدم
    if selected_user_id:
        qs = qs.filter(created_by_id=selected_user_id)

    # فلتر التاريخ من / إلى
    if start_date:
        d = parse_date(start_date)
        if d:
            qs = qs.filter(date__gte=d)

    if end_date:
        d = parse_date(end_date)
        if d:
            qs = qs.filter(date__lte=d)

    # فلتر تبرع / لا
    if donation == "yes":
        qs = qs.filter(is_donation=True)
    elif donation == "no":
        qs = qs.filter(is_donation=False)

    # فلتر نوع التبرع
    if donation_type:
        qs = qs.filter(donation_type=donation_type)

    # بحث باسم المتبرع / رقم التليفون / العنوان / رقم الإيصال
    if q:
        qs = qs.filter(
            models.Q(donor__name__icontains=q)
            | models.Q(donor__phone__icontains=q)
            | models.Q(donor__address__icontains=q)
            | models.Q(receipt_number__icontains=q)
        )

    # ---------- Pagination ----------
    paginator = Paginator(qs, 25)  # 25 سجل في الصفحة
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "calls": page_obj,
        "page_obj": page_obj,
        "users": users,
        "q": q,
        "donation": donation,
        "donation_type": donation_type,
        "start_date": start_date,
        "end_date": end_date,
        "selected_user_id": int(selected_user_id) if selected_user_id else None,
    }
    return render(request, "core/call_list.html", context)




@login_required
def call_edit(request, pk):
    call = get_object_or_404(CallRecord, pk=pk)

    # لو مش أدمن لازم يكون هو اللي عامل المكالمة
    if not is_admin(request.user) and call.created_by != request.user:
        return HttpResponseForbidden("غير مسموح بالتعديل على هذه المكالمة")

    # ========= اختيار الفورم حسب نوع الحساب =========
    if is_admin(request.user):
        # 🔹 فورم كامل للأدمن
        class CallRecordAdminForm(forms.ModelForm):
            class Meta:
                model = CallRecord
                fields = [
                    "date",
                    "amount",
                    "is_donation",
                    "donation_type",
                    "receipt_number",
                    "notes",
                    "follow_up_date",
                    "follow_up_note",
                    "follow_up_done",
                ]
    else:
        # 🔹 فورم للحساب الفرعي: ملاحظات + التذكير فقط
        class CallRecordAgentForm(forms.ModelForm):
            class Meta:
                model = CallRecord
                fields = [
                    "notes",
                    "follow_up_date",
                    "follow_up_note",
                ]

        CallRecordAdminForm = CallRecordAgentForm  # علشان نستخدم نفس الاسم تحت

    # ========= POST / GET =========
    if request.method == "POST":
        form = CallRecordAdminForm(request.POST, instance=call)
        if form.is_valid():
            form.save()
            messages.success(request, "تم حفظ التعديلات بنجاح.")
            return redirect("call_list")
    else:
        form = CallRecordAdminForm(instance=call)

    return render(request, "core/call_form.html", {"form": form, "call": call})



@login_required
def reminder_list(request):
    """
    عرض تذكيرات اليوم للمستخدم
    - الأدمن يشوف كل التذكيرات
    - اليوزر يشوف التذكيرات بتاعته بس
    - لو فيه تذكير واحد أو أكثر، نبعت رسالة للـ base.html علشان تظهر Popup + صوت
    """
    now = timezone.localtime()
    today = now.date()

    qs = CallRecord.objects.filter(
        follow_up_date=today,
        follow_up_done=False,
    ).select_related("donor", "created_by").order_by("id")

    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)

    # 🔔 رسالة التذكير اللي هتروح للـ base.html
    reminder_message = ""
    if qs.exists():
        first = qs.first()
        donor_name = first.donor.name if first.donor else "متبرع"
        reminder_message = f"تذكير اليوم: تواصل مع {donor_name} بخصوص المتابعة."

    context = {
        "reminders": qs,
        "today": today,
        "has_reminders": qs.exists(),      # لو لسه محتاجه في الـ template القديم
        "reminder_message": reminder_message,  # دي اللي الـ base.html هيقرأها
    }

    return render(request, "core/reminder_list.html", context)


@login_required
def reminder_done(request, pk):
    """وضع علامة تمت المتابعة"""
    call = get_object_or_404(CallRecord, pk=pk)

    # صلاحية: لو مش أدمن يشوف بس شغله
    if not is_admin(request.user) and call.created_by != request.user:
        return HttpResponseForbidden("غير مسموح")

    if request.method == "POST":
        call.follow_up_done = True
        call.save()
    return redirect("reminder_list")



@login_required
def call_edit_note(request, pk):
    call = get_object_or_404(CallRecord, pk=pk)

    # المستخدم الفرعي ما يعدلش مكالمة بتاعت حد تاني
    if not is_admin(request.user) and call.created_by != request.user:
        return HttpResponseForbidden("ليس لديك صلاحية تعديل هذه المكالمة")

    if request.method == "POST":
        note = request.POST.get("notes", "").strip()
        # عدّل اسم الفيلد لو عندك اسمه مختلف (مثلاً comment)
        call.notes = note
        call.save()
        messages.success(request, "تم تحديث الملاحظات بنجاح.")
        return redirect("call_list")

    return render(request, "core/call_edit_note.html", {"call": call})


@login_required
def call_delete(request, pk):
    # لو مش أدمن → ممنوع حذف
    if not is_admin(request.user):
        return HttpResponseForbidden("غير مسموح بالحذف من هذا الحساب")

    call = get_object_or_404(CallRecord, pk=pk)

    if request.method == "POST":
        call.delete()
        return redirect("call_list")

    return render(request, "core/call_confirm_delete.html", {"call": call})


@login_required
def stats_view(request):
    today = timezone.now().date()
    month = int(request.GET.get("month", today.month))
    year = int(request.GET.get("year", today.year))
    selected_user_id = request.GET.get("user")

    # الأساس: كل سجلات الشهر/السنة
    qs = CallRecord.objects.filter(date__year=year, date__month=month)

    # لو مش أدمن → يشوف شغله بس
    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)
        users = None
    else:
        users = User.objects.all()
        # فلترة حسب موظف معيّن (اختياري)
        if selected_user_id:
            qs = qs.filter(created_by_id=selected_user_id)

    # إحصائيات عامة حسب الفلترة الحالية
    total_calls = qs.count()
    total_donations = qs.filter(is_donation=True).count()
    total_amount = qs.filter(is_donation=True).aggregate(
        total=Sum("amount")
    )["total"] or 0
    donation_rate = (total_donations / total_calls * 100) if total_calls > 0 else 0

    # تجميع أداء الموظفين من نفس الـ qs (يعني متوافق مع الفلترة)
    user_qs = (
        qs.values("created_by__username")
        .annotate(
            total_calls=Count("id"),
            total_donations=Count("id", filter=models.Q(is_donation=True)),
            total_amount=Sum("amount", filter=models.Q(is_donation=True)),
        )
        .order_by("created_by__username")
    )

    users_stats = []
    for u in user_qs:
        calls = u["total_calls"] or 0
        donations = u["total_donations"] or 0
        amount = u["total_amount"] or 0
        rate = (donations / calls * 100) if calls > 0 else 0

        users_stats.append({
            "username": u["created_by__username"],
            "total_calls": calls,
            "total_donations": donations,
            "total_amount": amount,
            "donation_rate": round(rate, 2),
        })

    return render(request, "core/stats.html", {
        "month": month,
        "year": year,
        "users": users,
        "selected_user_id": int(selected_user_id) if selected_user_id else None,
        "total_calls": total_calls,
        "total_donations": total_donations,
        "total_amount": total_amount,
        "donation_rate": round(donation_rate, 2),
        "users_stats": users_stats,   # دايمًا List (حتى لو فاضية)
    })





@login_required
def export_monthly_report(request):
    today = timezone.now().date()
    month = int(request.GET.get("month", today.month))
    year = int(request.GET.get("year", today.year))
    user_id = request.GET.get("user")

    qs = CallRecord.objects.filter(date__year=year, date__month=month)

    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)
    else:
        if user_id:
            qs = qs.filter(created_by_id=user_id)

    users_data = {}
    for rec in qs:
        u = rec.created_by
        if not u:
            continue
        if u.id not in users_data:
            users_data[u.id] = {
                "username": u.username,
                "total_calls": 0,
                "total_donations": 0,
                "total_amount": 0,
            }
        users_data[u.id]["total_calls"] += 1
        if rec.is_donation:
            users_data[u.id]["total_donations"] += 1
            users_data[u.id]["total_amount"] += float(rec.amount)

    response = HttpResponse(content_type="text/csv")
    filename = f"monthly_report_{year}_{month}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow(["User", "Total Calls", "Donations Count", "Total Amount"])
    for data in users_data.values():
        writer.writerow(
            [
                data["username"],
                data["total_calls"],
                data["total_donations"],
                data["total_amount"],
            ]
        )

    return response


@login_required
def export_monthly_report_excel(request):
    # السماح للأدمن فقط
    if not is_admin(request.user):
        return HttpResponseForbidden("غير مسموح لك بتصدير هذا التقرير")

    today = timezone.now().date()
    month = int(request.GET.get("month", today.month))
    year = int(request.GET.get("year", today.year))
    user_id = request.GET.get("user")

    qs = CallRecord.objects.filter(date__year=year, date__month=month)

    if user_id:
        qs = qs.filter(created_by_id=user_id)

    # تجميع per user
    per_user = (
        qs.values("created_by__username")
        .annotate(
            total_calls=Count("id"),
            total_donations=Count(
                "id",
                filter=models.Q(is_donation=True)
            ),
            total_amount=Sum(
                "amount",
                filter=models.Q(is_donation=True)
            ),
        )
        .order_by("created_by__username")
    )

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Stats_{year}_{month}"

    headers = [
        "اسم الموظف",
        "إجمالي المكالمات",
        "عدد التبرعات",
        "إجمالي المبالغ",
        "نسبة التبرعات (%)",
    ]
    ws.append(headers)

    # تخن السطر الأول (هيدر)
    for cell in ws[1]:
        cell.font = Font(bold=True)

    for row in per_user:
        calls = row["total_calls"] or 0
        dons = row["total_donations"] or 0
        amt = row["total_amount"] or 0
        rate = (dons / calls * 100) if calls > 0 else 0

        ws.append([
            row["created_by__username"],
            calls,
            dons,
            amt,
            round(rate, 2),
        ])

    response = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        )
    )
    filename = f"sanad_monthly_stats_{year}_{month}.xlsx"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    wb.save(response)
    return response




@login_required
def export_calls_csv(request):
    qs = CallRecord.objects.select_related("donor", "created_by").order_by("-date", "-created_at")

    user_id = request.GET.get("user")

    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)
    else:
        if user_id:
            qs = qs.filter(created_by_id=user_id)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="calls_report.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            "Date",
            "Donor Name",
            "Phone",
            "Address",
            "Amount",
            "Is Donation",
            "Donation Type",
            "Receipt Number",
            "Notes",
            "Created By",
        ]
    )

    for rec in qs:
        writer.writerow(
            [
                rec.date,
                rec.donor.name,
                rec.donor.phone,
                rec.donor.address,
                rec.amount,
                "Yes" if rec.is_donation else "No",
                rec.get_donation_type_display(),
                rec.receipt_number,
                rec.notes,
                rec.created_by.username if rec.created_by else "",
            ]
        )

    return response


@login_required
def user_list(request):
    if not is_admin(request.user):
        return redirect("dashboard")

    users = User.objects.select_related("profile").order_by("username")
    return render(request, "core/user_list.html", {"users": users})

@login_required
def user_create(request):
    if not is_admin(request.user):
        return redirect("dashboard")

    class UserForm(UserCreationForm):
        class Meta:
            model = User
            fields = ("username", "first_name", "last_name", "email")

    if request.method == "POST":
        form = UserForm(request.POST)
        role = request.POST.get("role", "AGENT")  # ADMIN / AGENT

        if form.is_valid():
            user = form.save()

            # تأكيد وجود الـ Profile
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = role
            profile.save()

            return redirect("user_list")

    else:
        form = UserForm()

    return render(request, "core/user_create.html", {"form": form})

from openpyxl.styles import Border, Side, PatternFill, Alignment, Font
from openpyxl import Workbook
from openpyxl.styles import Border, Side, PatternFill, Font, Alignment


@login_required
def export_calls_excel(request):
    qs = CallRecord.objects.select_related("donor", "created_by").order_by("-date", "-created_at")

    # ---- صلاحيات ----
    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)

    # ---- فلاتر ----
    user_id = request.GET.get("user")
    start_date = request.GET.get("start_date") or ""
    end_date = request.GET.get("end_date") or ""
    donation = request.GET.get("donation") or ""
    donation_type = request.GET.get("donation_type") or ""
    search = request.GET.get("q") or ""

    if user_id not in (None, "", "None"):
        try:
            qs = qs.filter(created_by_id=int(user_id))
        except:
            pass

    if start_date:
        d = parse_date(start_date)
        if d:
            qs = qs.filter(date__gte=d)

    if end_date:
        d = parse_date(end_date)
        if d:
            qs = qs.filter(date__lte=d)

    if donation == "yes":
        qs = qs.filter(is_donation=True)
    elif donation == "no":
        qs = qs.filter(is_donation=False)

    if donation_type:
        qs = qs.filter(donation_type=donation_type)

    if search:
        qs = qs.filter(
            models.Q(donor__name__icontains=search)
            | models.Q(donor__phone__icontains=search)
            | models.Q(receipt_number__icontains=search)
        )

    # ---- Excel ----
    wb = Workbook()
    ws = wb.active
    ws.title = "Calls"

    # ===== تنسيقات =====
    thin_border = Border(left=Side(style="thin"), right=Side(style="thin"),
                         top=Side(style="thin"), bottom=Side(style="thin"))
    header_fill = PatternFill("solid", fgColor="0A7C5F")
    header_font = Font(bold=True, color="FFFFFF")
    center = Alignment(horizontal="center", vertical="center")
    right = Alignment(horizontal="right", vertical="center")

    # ===== إضافة اللوجو =====
    logo_path = os.path.join(settings.BASE_DIR, "static", "logo", "sanad_logo.png")
    if os.path.exists(logo_path):
        img = XLImage(logo_path)
        img.height = 90   # الارتفاع
        img.width = 90    # العرض
        ws.add_image(img, "A1")  # يظهر فوق في الركن اليسار

    # ===== عنوان التقرير =====
    ws.merge_cells("B1:I1")
    title_cell = ws["B1"]
    title_cell.value = "تقرير المكالمات والتبرعات - Sanad"
    title_cell.font = Font(bold=True, size=18)
    title_cell.alignment = center

    ws.append([])  # صف فاصل

    # ===== هيدر الجدول =====
    headers = [
        "تاريخ الاتصال", "اسم المتبرع", "رقم التليفون", "العنوان",
        "قيمة التبرع", "تبرع تم؟", "نوع التبرع", "رقم الإيصال", "المستخدم",
    ]
    ws.append(headers)

    header_row = ws.max_row

    for col in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center
        cell.border = thin_border

    # ===== البيانات =====
    for rec in qs:
        row = [
            rec.date.strftime("%Y-%m-%d"),
            rec.donor.name,
            rec.donor.phone,
            rec.donor.address or "",
            float(rec.amount),
            "نعم" if rec.is_donation else "لا",
            rec.get_donation_type_display() or "",
            rec.receipt_number or "",
            rec.created_by.username if rec.created_by else "",
        ]
        ws.append(row)

        row_idx = ws.max_row
        for col in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col)
            cell.border = thin_border
            cell.alignment = center if col in (1, 5) else right

    # ===== عرض الأعمدة =====
    widths = {"A":14, "B":22, "C":16, "D":24, "E":14, "F":10, "G":14, "H":14, "I":14}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    ws.freeze_panes = "A4"

    # ===== نهاية =====
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="calls_report.xlsx"'

    wb.save(response)
    return response



@login_required
@admin_required
def export_calls_pdf(request):
    # الأساس: كل السجلات
    qs = CallRecord.objects.select_related("donor", "created_by").order_by("-date", "-created_at")

    # لو مش أدمن يشوف بس شغله
    if not is_admin(request.user):
        qs = qs.filter(created_by=request.user)

    # -----------------------
    # فلتر المستخدم (user)
    # -----------------------
    user_id = request.GET.get("user")  # ممكن تبقى None / "" / "None" / "3" مثلاً

    if user_id not in (None, "", "None"):
        try:
            qs = qs.filter(created_by_id=int(user_id))
        except (TypeError, ValueError):
            # لو القيمة مش رقم حقيقي نتجاهلها
            pass

    # -----------------------
    # فلاتر التاريخ من / إلى
    # -----------------------
    start_date = request.GET.get("start_date") or ""
    end_date = request.GET.get("end_date") or ""

    if start_date:
        d = parse_date(start_date)
        if d:
            qs = qs.filter(date__gte=d)

    if end_date:
        d = parse_date(end_date)
        if d:
            qs = qs.filter(date__lte=d)

    # -----------------------
    # فلتر تبرع / لا
    # -----------------------
    donation = request.GET.get("donation") or ""  # "yes" / "no" / ""
    if donation == "yes":
        qs = qs.filter(is_donation=True)
    elif donation == "no":
        qs = qs.filter(is_donation=False)

    # -----------------------
    # فلتر نوع التبرع
    # -----------------------
    donation_type = request.GET.get("donation_type") or ""
    if donation_type:
        qs = qs.filter(donation_type=donation_type)

    # -----------------------
    # البحث (اسم / موبايل / إيصال)
    # -----------------------
    search = request.GET.get("q") or ""
    if search:
        qs = qs.filter(
            models.Q(donor__name__icontains=search)
            | models.Q(donor__phone__icontains=search)
            | models.Q(receipt_number__icontains=search)
        )

    # ============================
    # إعداد الفونت (Cairo-Regular)
    # ============================
    font_path = os.path.join(settings.BASE_DIR, "static", "fonts", "Cairo-Regular.ttf")
    font_path = font_path.replace("\\", "/")

    font_url = f"file:///{font_path}"

    # ============================
    # إعداد لوجو Sanad
    # ============================
    logo_path = os.path.join(settings.BASE_DIR, "static", "img", "sanad-logo.png")
    logo_path = logo_path.replace("\\", "/")

    logo_url = f"file:///{logo_path}"

    # ============================
    # تجهيز الـ Template و الـ PDF
    # ============================
    template_path = "core/pdf_template.html"
    context = {
        "records": qs,
        "font_url": font_url,   # استخدمه في @font-face
        "logo_url": logo_url,   # استخدمه كـ <img src="{{ logo_url }}">
    }

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="sanad_calls_report.pdf"'

    template = get_template(template_path)
    html = template.render(context)

    pisa_status = pisa.CreatePDF(html, dest=response, encoding="UTF-8")

    if pisa_status.err:
        return HttpResponse("Error أثناء إنشاء ملف PDF", status=500)

    return response




@login_required
def donor_report_pdf(request, donor_id):
    # نضمن إن المتبرع موجود
    donor = get_object_or_404(Donor, id=donor_id)
    calls = CallRecord.objects.filter(donor=donor).order_by("-date")

    # 1) تحميل خط أميري من فولدر fonts اللي جنب manage.py
    font_path = os.path.join(settings.BASE_DIR, "fonts", "Amiri-Regular.ttf")
    pdfmetrics.registerFont(TTFont("Arabic", font_path))

    # 2) تجهيز الـ PDF
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="donor_{donor.id}.pdf"'

    p = canvas.Canvas(response, pagesize=A4)
    p.setFont("Arabic", 16)

    # 3) دالة بسيطة لعكس ترتيب الكلمات (عشان العربي)
    def rtl(text):
        text = str(text)
        # 1) نعيد تشكيل الحروف العربية
        reshaped = arabic_reshaper.reshape(text)
        # 2) نرتب الاتجاه من اليمين لليسار
        bidi_text = get_display(reshaped)
        return bidi_text


    y = 800

    # بيانات المتبرع
    p.drawString(50, y, rtl(f"تقرير المتبرع: {donor.name}"))
    y -= 30
    p.drawString(50, y, rtl(f"رقم التليفون: {donor.phone}"))
    y -= 30
    p.drawString(50, y, rtl(f"العنوان: {donor.address or '-'}"))
    y -= 50

    p.drawString(50, y, rtl("سجل المكالمات / التبرعات:"))
    y -= 25

    # عنوان الأعمدة
    p.setFont("Arabic", 13)
    p.drawString(50,  y, rtl("التاريخ"))
    p.drawString(200, y, rtl("قيمة التبرع"))
    p.drawString(350, y, rtl("رقم الإيصال"))
    y -= 20

    # الصفوف
    for c in calls:
        date_str = c.date.strftime("%Y-%m-%d")
        p.drawString(50,  y, rtl(date_str))
        p.drawString(200, y, rtl(str(c.amount or 0)))
        p.drawString(350, y, rtl(str(c.receipt_number or "-")))
        y -= 20

        # لو خلصت الصفحة نعمل صفحة جديدة
        if y < 80:
            p.showPage()
            p.setFont("Arabic", 13)
            y = 800

    p.showPage()
    p.save()
    return response





def logout_view(request):
    logout(request)
    return redirect("login")




