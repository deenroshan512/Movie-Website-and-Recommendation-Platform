from django.core.management.base import BaseCommand

from movies.models import Category

DEFAULT_CATEGORIES = [
    'Action',
    'Adventure',
    'Animation',
    'Comedy',
    'Crime',
    'Documentary',
    'Drama',
    'Fantasy',
    'Horror',
    'Mystery',
    'Romance',
    'Science Fiction',
    'Thriller',
]


class Command(BaseCommand):
    help = 'Creates a default set of movie categories (safe to run more than once).'

    def handle(self, *args, **options):
        created = 0
        for name in DEFAULT_CATEGORIES:
            _, was_created = Category.objects.get_or_create(name=name)
            created += was_created
        self.stdout.write(self.style.SUCCESS(
            f'{created} categories created, {len(DEFAULT_CATEGORIES) - created} already existed.'
        ))
