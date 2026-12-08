import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

YOUTUBE_ID_RE = re.compile(
    r'(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})'
)


def extract_youtube_id(url):
    match = YOUTUBE_ID_RE.search(url or '')
    return match.group(1) if match else None


def validate_youtube_url(value):
    if not extract_youtube_id(value):
        raise ValidationError(
            'Enter a valid YouTube link, e.g. https://www.youtube.com/watch?v=XXXXXXXXXXX '
            'or https://youtu.be/XXXXXXXXXXX'
        )


def poster_upload_path(instance, filename):
    return f'posters/{filename}'


class Category(models.Model):
    """A genre or type of movie (Action, Drama, Documentary, ...). Managed by admins."""

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=70, unique=True, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('movies:category', args=[self.slug])


class Movie(models.Model):
    title = models.CharField(max_length=200)
    poster = models.ImageField(upload_to=poster_upload_path)
    description = models.TextField()
    release_date = models.DateField()
    actors = models.CharField(
        max_length=500, help_text='Comma-separated list, e.g. "Actor One, Actor Two"'
    )
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        validators=[MinValueValidator(0), MaxValueValidator(10)],
        help_text='Rating out of 10',
    )
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='movies')
    trailer_url = models.URLField('YouTube trailer link', validators=[validate_youtube_url])

    # Kept when the user is deleted so the catalogue does not lose content;
    # such orphaned movies can then only be managed from the admin panel.
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='movies',
    )
    favorited_by = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name='favorite_movies', blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['title'])]

    def __str__(self):
        return f'{self.title} ({self.release_date.year})'

    def get_absolute_url(self):
        return reverse('movies:detail', args=[self.pk])

    @property
    def youtube_id(self):
        return extract_youtube_id(self.trailer_url)

    @property
    def trailer_embed_url(self):
        return f'https://www.youtube-nocookie.com/embed/{self.youtube_id}'

    @property
    def actor_list(self):
        return [a.strip() for a in self.actors.split(',') if a.strip()]

    def is_owned_by(self, user):
        return user.is_authenticated and self.added_by_id == user.pk

    def similar_movies(self, limit=6):
        """Simple content-based recommendation: same category, best rated first."""
        return (
            Movie.objects.filter(category_id=self.category_id)
            .exclude(pk=self.pk)
            .select_related('category')
            .order_by('-rating', '-release_date')[:limit]
        )


class Comment(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comments'
    )
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} on {self.movie.title}'
