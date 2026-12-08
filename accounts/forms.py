from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Profile

NAME_VALIDATION_MSG = 'Only letters, spaces, apostrophes and hyphens are allowed.'


def _clean_person_name(value):
    value = (value or '').strip()
    if not value:
        raise forms.ValidationError('This field is required.')
    if not all(ch.isalpha() or ch in " '-" for ch in value):
        raise forms.ValidationError(NAME_VALIDATION_MSG)
    return value


class BootstrapFormMixin:
    """Adds Bootstrap classes to every widget so templates stay simple."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput,)):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')

    def full_clean(self):
        super().full_clean()
        for name in self.errors:
            if name in self.fields:
                attrs = self.fields[name].widget.attrs
                attrs['class'] = f"{attrs.get('class', '')} is-invalid".strip()


class RegistrationForm(BootstrapFormMixin, UserCreationForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField(max_length=254, help_text='We will send a welcome message here.')

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def clean_first_name(self):
        return _clean_person_name(self.cleaned_data.get('first_name'))

    def clean_last_name(self):
        return _clean_person_name(self.cleaned_data.get('last_name'))

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_username(self):
        username = self.cleaned_data['username']
        # Django's unique check is case-sensitive; make "Alice" and "alice" collide too.
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass


class UserUpdateForm(BootstrapFormMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField(max_length=254)

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email')

    def clean_first_name(self):
        return _clean_person_name(self.cleaned_data.get('first_name'))

    def clean_last_name(self):
        return _clean_person_name(self.cleaned_data.get('last_name'))

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email


class ProfileUpdateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('avatar', 'bio', 'location', 'birth_date')
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'bio': forms.Textarea(attrs={'rows': 4}),
            'avatar': forms.FileInput(),
        }

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar and hasattr(avatar, 'size') and avatar.size > 2 * 1024 * 1024:
            raise forms.ValidationError('Avatar must be smaller than 2 MB.')
        return avatar
