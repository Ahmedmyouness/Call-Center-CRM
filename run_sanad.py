import os
import sys
import traceback

def main():
    # نحدد إعدادات Django
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sanad_project.settings")

    from django.core.management import execute_from_command_line

    # نشغل السيرفر بدون auto-reload (مهم مع الـ EXE)
    argv = [sys.argv[0], "runserver", "127.0.0.1:8000", "--noreload"]
    execute_from_command_line(argv)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("حدث خطأ أثناء تشغيل Sanad System:")
        traceback.print_exc()
        input("\nاضغط Enter للإغلاق...")
