from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path("login/", views.custom_login, name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    path("", views.dashboard, name="dashboard"),

    
    path("call/new/", views.call_create, name="call_create"),
    path("calls/", views.call_list, name="call_list"),
    path("call/<int:pk>/edit/", views.call_edit, name="call_edit"),
    path("call/<int:pk>/delete/", views.call_delete, name="call_delete"),
    path("call/<int:pk>/note/", views.call_edit_note, name="call_edit_note"),

    path("stats/", views.stats_view, name="stats"),
    path("stats/export/", views.export_monthly_report, name="export_monthly_report"),  # CSV القديم لو حابب تحتفظ بيه
    path("stats/export-excel/", views.export_monthly_report_excel, name="export_monthly_report_excel"), # الجديد

    path("calls/export/", views.export_calls_csv, name="export_calls_csv"),

    path("users/", views.user_list, name="user_list"),
    path("users/new/", views.user_create, name="user_create"),
    path("users/<int:pk>/edit/", views.user_edit, name="user_edit"),
    path("export/excel/", views.export_calls_excel, name="export_calls_excel"),
    path("export/pdf/", views.export_calls_pdf, name="export_calls_pdf"),

    
    path("donor/search/", views.donor_search, name="donor_search"),
    path("donor/<int:donor_id>/report/", views.donor_report_pdf, name="donor_report_pdf"),
    path("donor/<int:pk>/", views.donor_detail, name="donor_detail"),


    path("calls/new/", views.call_create, name="call_create"),
    path("call/<int:pk>/edit/", views.call_edit, name="call_edit"),
    # ✅ صفحة التذكيرات
    path("reminders/", views.reminder_list, name="reminder_list"),
    path("reminders/<int:pk>/done/", views.reminder_done, name="reminder_done"),


    path("logout-view/", views.logout_view, name="logout_view"),


]
