import shutil
import tempfile
from datetime import date
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Category, Comment, Movie, extract_youtube_id

TEMP_MEDIA = tempfile.mkdtemp()


def make_image(name='poster.png'):
    buf = BytesIO()
    Image.new('RGB', (20, 30), (200, 30, 30)).save(buf, 'PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class MovieTestBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.owner = User.objects.create_user('owner', 'owner@example.com', 'pw')
        self.other = User.objects.create_user('other', 'other@example.com', 'pw')
        self.action = Category.objects.create(name='Action')
        self.drama = Category.objects.create(name='Drama')
        self.movie = self.create_movie('Speed Chase', self.action, rating='8.5')

    def create_movie(self, title, category, rating='7.0', actors='John Doe, Jane Roe', owner=None):
        return Movie.objects.create(
            title=title,
            poster=make_image(),
            description=f'{title} description',
            release_date=date(2024, 1, 1),
            actors=actors,
            rating=rating,
            category=category,
            trailer_url='https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            added_by=owner or self.owner,
        )

    def movie_post_data(self, **overrides):
        data = {
            'title': 'New Movie',
            'description': 'A great film.',
            'release_date': '2025-06-01',
            'actors': 'Actor A,  Actor B ,',
            'rating': '7.5',
            'category': self.drama.pk,
            'trailer_url': 'https://youtu.be/dQw4w9WgXcQ',
            'poster': make_image(),
        }
        data.update(overrides)
        return data


class YoutubeTests(TestCase):
    def test_extract_id_from_common_formats(self):
        for url in (
            'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
            'https://youtube.com/watch?feature=share&v=dQw4w9WgXcQ',
            'https://youtu.be/dQw4w9WgXcQ',
            'https://www.youtube.com/embed/dQw4w9WgXcQ',
            'https://www.youtube.com/shorts/dQw4w9WgXcQ',
        ):
            self.assertEqual(extract_youtube_id(url), 'dQw4w9WgXcQ', url)
        self.assertIsNone(extract_youtube_id('https://vimeo.com/12345'))


class AddMovieTests(MovieTestBase):
    def test_add_requires_login(self):
        response = self.client.get(reverse('movies:add'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response.url)

    def test_logged_in_user_can_add_movie(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse('movies:add'), self.movie_post_data())
        movie = Movie.objects.get(title='New Movie')
        self.assertRedirects(response, movie.get_absolute_url())
        self.assertEqual(movie.added_by, self.other)
        self.assertEqual(movie.actors, 'Actor A, Actor B')

    def test_all_fields_required(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse('movies:add'), {})
        errors = response.context['form'].errors
        for field in ('title', 'poster', 'description', 'release_date', 'actors',
                      'rating', 'category', 'trailer_url'):
            self.assertIn(field, errors)

    def test_invalid_trailer_and_rating_rejected(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse('movies:add'),
            self.movie_post_data(trailer_url='https://vimeo.com/123', rating='11'),
        )
        errors = response.context['form'].errors
        self.assertIn('trailer_url', errors)
        self.assertIn('rating', errors)

    def test_non_image_poster_rejected(self):
        self.client.force_login(self.other)
        bogus = SimpleUploadedFile('poster.png', b'not an image', content_type='image/png')
        response = self.client.post(reverse('movies:add'), self.movie_post_data(poster=bogus))
        self.assertIn('poster', response.context['form'].errors)


class OwnershipTests(MovieTestBase):
    def test_owner_can_edit(self):
        self.client.force_login(self.owner)
        data = self.movie_post_data(title='Speed Chase 2')
        data.pop('poster')  # keep existing poster
        response = self.client.post(reverse('movies:edit', args=[self.movie.pk]), data)
        self.assertRedirects(response, self.movie.get_absolute_url())
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.title, 'Speed Chase 2')

    def test_other_user_cannot_edit_or_delete(self):
        self.client.force_login(self.other)
        for name in ('movies:edit', 'movies:delete'):
            url = reverse(name, args=[self.movie.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url, self.movie_post_data()).status_code, 403)
        self.assertTrue(Movie.objects.filter(pk=self.movie.pk).exists())

    def test_anonymous_redirected_to_login(self):
        response = self.client.post(reverse('movies:delete', args=[self.movie.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Movie.objects.filter(pk=self.movie.pk).exists())

    def test_owner_can_delete(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('movies:delete', args=[self.movie.pk]))
        self.assertRedirects(response, reverse('accounts:profile'))
        self.assertFalse(Movie.objects.filter(pk=self.movie.pk).exists())

    def test_edit_buttons_only_shown_to_owner(self):
        edit_url = reverse('movies:edit', args=[self.movie.pk])
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(self.movie.get_absolute_url()), edit_url)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.movie.get_absolute_url()), edit_url)


class SearchAndCategoryTests(MovieTestBase):
    def setUp(self):
        super().setUp()
        self.create_movie('Quiet Tears', self.drama, actors='Meryl Example')

    def test_search_by_title(self):
        response = self.client.get(reverse('movies:home'), {'q': 'speed'})
        titles = [m.title for m in response.context['page_obj']]
        self.assertEqual(titles, ['Speed Chase'])

    def test_search_by_actor(self):
        response = self.client.get(reverse('movies:home'), {'q': 'meryl'})
        titles = [m.title for m in response.context['page_obj']]
        self.assertEqual(titles, ['Quiet Tears'])

    def test_view_by_category(self):
        response = self.client.get(reverse('movies:category', args=[self.drama.slug]))
        titles = [m.title for m in response.context['page_obj']]
        self.assertEqual(titles, ['Quiet Tears'])

    def test_sort_by_rating(self):
        response = self.client.get(reverse('movies:home'), {'sort': 'rating'})
        titles = [m.title for m in response.context['page_obj']]
        self.assertEqual(titles, ['Speed Chase', 'Quiet Tears'])

    def test_unknown_category_404(self):
        response = self.client.get(reverse('movies:category', args=['nope']))
        self.assertEqual(response.status_code, 404)


class CommentAndFavoriteTests(MovieTestBase):
    def test_comment_requires_login(self):
        self.client.post(self.movie.get_absolute_url(), {'text': 'Hi'})
        self.assertEqual(Comment.objects.count(), 0)

    def test_post_and_delete_own_comment(self):
        self.client.force_login(self.other)
        self.client.post(self.movie.get_absolute_url(), {'text': 'Loved it!'})
        comment = Comment.objects.get()
        self.assertEqual(comment.user, self.other)

        # Somebody else cannot delete it.
        self.client.force_login(self.owner)
        self.client.post(reverse('movies:delete_comment', args=[comment.pk]))
        self.assertTrue(Comment.objects.filter(pk=comment.pk).exists())

        self.client.force_login(self.other)
        self.client.post(reverse('movies:delete_comment', args=[comment.pk]))
        self.assertFalse(Comment.objects.filter(pk=comment.pk).exists())

    def test_toggle_favorite_and_favorites_page(self):
        self.client.force_login(self.other)
        url = reverse('movies:toggle_favorite', args=[self.movie.pk])
        self.client.post(url)
        self.assertIn(self.movie, self.other.favorite_movies.all())
        response = self.client.get(reverse('movies:favorites'))
        self.assertContains(response, 'Speed Chase')
        self.client.post(url)
        self.assertNotIn(self.movie, self.other.favorite_movies.all())

    def test_favorite_ignores_external_next_url(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse('movies:toggle_favorite', args=[self.movie.pk]), {'next': '//evil.com'}
        )
        self.assertRedirects(response, self.movie.get_absolute_url())


class RecommendationTests(MovieTestBase):
    def test_recommendations_from_favourite_categories(self):
        better_action = self.create_movie('Big Boom', self.action, rating='9.0', owner=self.owner)
        self.create_movie('Sad Story', self.drama, rating='9.5', owner=self.owner)
        self.movie.favorited_by.add(self.other)

        self.client.force_login(self.other)
        recommended = list(self.client.get(reverse('movies:home')).context['recommended'])
        self.assertEqual(recommended, [better_action])

    def test_similar_movies_same_category(self):
        sequel = self.create_movie('Speed Chase 2', self.action)
        self.create_movie('Sad Story', self.drama)
        self.assertEqual(list(self.movie.similar_movies()), [sequel])


class AdminTests(MovieTestBase):
    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser('admin', 'admin@example.com', 'pw')
        self.client.force_login(self.admin)

    def test_admin_pages_load(self):
        for url in (
            reverse('admin:movies_category_changelist'),
            reverse('admin:movies_category_add'),
            reverse('admin:movies_movie_changelist'),
            reverse('admin:movies_movie_add'),
            reverse('admin:auth_user_changelist'),
            reverse('admin:auth_user_change', args=[self.owner.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_admin_add_category(self):
        self.client.post(reverse('admin:movies_category_add'), {'name': 'Horror', 'slug': 'horror'})
        self.assertTrue(Category.objects.filter(slug='horror').exists())

    def test_admin_delete_movie(self):
        self.client.post(reverse('admin:movies_movie_delete', args=[self.movie.pk]), {'post': 'yes'})
        self.assertFalse(Movie.objects.filter(pk=self.movie.pk).exists())

    def test_admin_delete_user_keeps_their_movies(self):
        self.client.post(reverse('admin:auth_user_delete', args=[self.owner.pk]), {'post': 'yes'})
        self.assertFalse(User.objects.filter(pk=self.owner.pk).exists())
        self.movie.refresh_from_db()
        self.assertIsNone(self.movie.added_by)
