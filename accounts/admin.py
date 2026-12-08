from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.db.models import Count

from .models import Profile


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    fields = ('avatar', 'bio', 'location', 'birth_date')


# Replace the default User admin so admins can view users together with their
# profile and activity, and delete them (single or bulk "Delete selected users").
admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'movie_count',
        'is_active',
        'is_staff',
        'date_joined',
        'last_login',
    )
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'date_joined')
    ordering = ('-date_joined',)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_movie_count=Count('movies'))

    @admin.display(description='Movies added', ordering='_movie_count')
    def movie_count(self, obj):
        return obj._movie_count
