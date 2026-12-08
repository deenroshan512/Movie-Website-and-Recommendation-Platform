from .models import Category


def categories(request):
    """Makes the category list available to the navbar on every page."""
    return {'nav_categories': Category.objects.all()}
