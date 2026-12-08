import logging

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_http_methods

from .forms import LoginForm, ProfileUpdateForm, RegistrationForm, UserUpdateForm

logger = logging.getLogger(__name__)


def send_welcome_email(request, user):
    context = {
        'user': user,
        'site_url': request.build_absolute_uri(reverse('movies:home')),
    }
    try:
        send_mail(
            subject='Welcome to CineVerse!',
            message=render_to_string('accounts/email/welcome.txt', context),
            html_message=render_to_string('accounts/email/welcome.html', context),
            from_email=None,  # DEFAULT_FROM_EMAIL
            recipient_list=[user.email],
        )
    except Exception:  # A mail outage must never break sign-up.
        logger.exception('Could not send welcome email to user %s', user.pk)


@require_http_methods(['GET', 'POST'])
def register(request):
    if request.user.is_authenticated:
        return redirect('movies:home')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
            send_welcome_email(request, user)
            login(request, user)
            messages.success(
                request,
                f'Welcome to CineVerse, {user.first_name}! Your account has been created '
                f'and a welcome email is on its way to {user.email}.',
            )
            return redirect('movies:home')
    else:
        form = RegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


class LoginView(auth_views.LoginView):
    template_name = 'accounts/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'Welcome back, {self.request.user.get_short_name() or self.request.user.username}!')
        return response


class LogoutView(auth_views.LogoutView):
    def post(self, request, *args, **kwargs):
        messages.info(request, 'You have been logged out.')
        return super().post(request, *args, **kwargs)


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('accounts:profile')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for field in form.fields.values():
            field.widget.attrs['class'] = 'form-control'
        return form

    def form_valid(self, form):
        messages.success(self.request, 'Your password has been changed.')
        return super().form_valid(form)


@login_required
def profile(request):
    user = request.user
    return render(
        request,
        'accounts/profile.html',
        {
            'profile_user': user,
            'is_own_profile': True,
            'movies': user.movies.select_related('category'),
            'favorites': user.favorite_movies.select_related('category'),
        },
    )


def public_profile(request, username):
    profile_user = get_object_or_404(User, username=username, is_active=True)
    if request.user == profile_user:
        return redirect('accounts:profile')
    return render(
        request,
        'accounts/profile.html',
        {
            'profile_user': profile_user,
            'is_own_profile': False,
            'movies': profile_user.movies.select_related('category'),
            'favorites': None,  # Favourites are private.
        },
    )


@login_required
@require_http_methods(['GET', 'POST'])
def profile_edit(request):
    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(
            request.POST, request.FILES, instance=request.user.profile
        )
        if user_form.is_valid() and profile_form.is_valid():
            with transaction.atomic():
                user_form.save()
                profile_form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('accounts:profile')
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=request.user.profile)
    return render(
        request,
        'accounts/profile_edit.html',
        {'user_form': user_form, 'profile_form': profile_form},
    )
