from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import UserProfile


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    أول ما يتعمل User جديد بن create، نعمل له UserProfile تلقائي
    """
    if created:
        UserProfile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """
    لو حصل save على الـ User نحافظ إن الـ profile يتعمله save برضه
    (احتياطي – مش ضروري قوي هنا بس كويس)
    """
    if hasattr(instance, "profile"):
        instance.profile.save()
