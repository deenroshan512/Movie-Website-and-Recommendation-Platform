from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


def avatar_upload_path(instance, filename):
    return f'avatars/user_{instance.user_id}/{filename}'


class Profile(models.Model):
    """Extra profile information attached one-to-one to Django's built-in User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile'
    )
    bio = models.TextField(max_length=500, blank=True)
    location = models.CharField(max_length=100, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    avatar = models.ImageField(upload_to=avatar_upload_path, blank=True)

    def __str__(self):
        return f'Profile of {self.user.username}'


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """Every user (including superusers created from the CLI) gets a profile."""
    if created:
        Profile.objects.create(user=instance)
