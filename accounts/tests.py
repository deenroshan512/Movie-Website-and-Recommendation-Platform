from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import Profile

VALID_REGISTRATION = {
    'username': 'alice',
    'first_name': 'Alice',
    'last_name': 'Smith',
    'email': 'alice@example.com',
    'password1': 'Str0ng-Passw0rd!',
    'password2': 'Str0ng-Passw0rd!',
}


class RegistrationTests(TestCase):
    def test_register_creates_user_profile_logs_in_and_sends_welcome(self):
        response = self.client.post(reverse('accounts:register'), VALID_REGISTRATION, follow=True)

        user = User.objects.get(username='alice')
        self.assertEqual((user.first_name, user.last_name), ('Alice', 'Smith'))
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)
        # Welcome message: flash message on screen + email.
        self.assertContains(response, 'Welcome to CineVerse, Alice!')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['alice@example.com'])
        self.assertIn('Welcome', mail.outbox[0].subject)

    def test_all_fields_are_required(self):
        response = self.client.post(reverse('accounts:register'), {})
        form = response.context['form']
        for field in ('username', 'first_name', 'last_name', 'email', 'password1', 'password2'):
            self.assertIn(field, form.errors)

    def test_username_must_be_unique_case_insensitive(self):
        User.objects.create_user('Alice', 'other@example.com', 'x')
        response = self.client.post(reverse('accounts:register'), VALID_REGISTRATION)
        self.assertIn('username', response.context['form'].errors)

    def test_email_must_be_unique(self):
        User.objects.create_user('bob', 'ALICE@example.com', 'x')
        response = self.client.post(reverse('accounts:register'), VALID_REGISTRATION)
        self.assertIn('email', response.context['form'].errors)

    def test_password_mismatch_and_weak_password_rejected(self):
        data = {**VALID_REGISTRATION, 'password2': 'different'}
        response = self.client.post(reverse('accounts:register'), data)
        self.assertIn('password2', response.context['form'].errors)

        data = {**VALID_REGISTRATION, 'password1': '123', 'password2': '123'}
        response = self.client.post(reverse('accounts:register'), data)
        self.assertFalse(User.objects.filter(username='alice').exists())

    def test_name_with_digits_rejected(self):
        data = {**VALID_REGISTRATION, 'first_name': 'Al1ce'}
        response = self.client.post(reverse('accounts:register'), data)
        self.assertIn('first_name', response.context['form'].errors)


class LoginTests(TestCase):
    def setUp(self):
        User.objects.create_user('alice', 'alice@example.com', 'Str0ng-Passw0rd!')

    def test_login_success(self):
        response = self.client.post(
            reverse('accounts:login'), {'username': 'alice', 'password': 'Str0ng-Passw0rd!'}
        )
        self.assertRedirects(response, reverse('movies:home'))

    def test_login_wrong_password(self):
        response = self.client.post(
            reverse('accounts:login'), {'username': 'alice', 'password': 'wrong'}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_requires_post(self):
        self.client.login(username='alice', password='Str0ng-Passw0rd!')
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)
        self.client.post(reverse('accounts:logout'))
        self.assertNotIn('_auth_user_id', self.client.session)


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            'alice', 'alice@example.com', 'Str0ng-Passw0rd!', first_name='Alice', last_name='Smith'
        )

    def test_profile_requires_login(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('accounts:profile')}")

    def test_view_and_edit_profile(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse('accounts:profile')), 'Alice Smith')

        response = self.client.post(
            reverse('accounts:profile_edit'),
            {
                'first_name': 'Alicia',
                'last_name': 'Smith',
                'email': 'alicia@example.com',
                'bio': 'Loves sci-fi.',
                'location': 'Kochi',
                'birth_date': '1995-05-01',
            },
        )
        self.assertRedirects(response, reverse('accounts:profile'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Alicia')
        self.assertEqual(self.user.email, 'alicia@example.com')
        self.assertEqual(self.user.profile.bio, 'Loves sci-fi.')

    def test_edit_profile_rejects_email_of_other_user(self):
        User.objects.create_user('bob', 'bob@example.com', 'x')
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('accounts:profile_edit'),
            {'first_name': 'Alice', 'last_name': 'Smith', 'email': 'bob@example.com'},
        )
        self.assertIn('email', response.context['user_form'].errors)
