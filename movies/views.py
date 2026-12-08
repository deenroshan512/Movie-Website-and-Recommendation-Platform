from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, UpdateView

from .forms import CommentForm, MovieForm, MovieSearchForm
from .models import Category, Comment, Movie

MOVIES_PER_PAGE = 12

SORT_ORDERING = {
    'newest': ['-created_at'],
    'rating': ['-rating', '-release_date'],
    'release': ['-release_date'],
    'title': ['title'],
}


def recommended_for(user, limit=6):
    """
    Personal recommendations: best-rated movies from the categories the user
    has favourited, excluding movies they already favourited or added themselves.
    """
    if not user.is_authenticated:
        return Movie.objects.none()
    favorite_categories = Movie.objects.filter(favorited_by=user).values('category_id')
    return (
        Movie.objects.filter(category_id__in=favorite_categories)
        .exclude(favorited_by=user)
        .exclude(added_by=user)
        .select_related('category')
        .order_by('-rating', '-release_date')[:limit]
    )


def _filtered_movies(request, category=None):
    """Applies search text, category and sort from the query string."""
    form = MovieSearchForm(request.GET or None)
    movies = Movie.objects.select_related('category', 'added_by')
    query, sort = '', 'newest'
    if form.is_valid():
        query = form.cleaned_data['q'].strip()
        sort = form.cleaned_data['sort'] or 'newest'
    if category is not None:
        movies = movies.filter(category=category)
    if query:
        movies = movies.filter(
            Q(title__icontains=query)
            | Q(actors__icontains=query)
            | Q(description__icontains=query)
            | Q(category__name__icontains=query)
        )
    movies = movies.order_by(*SORT_ORDERING[sort])
    return movies, query, sort


def _paginate(request, queryset):
    return Paginator(queryset, MOVIES_PER_PAGE).get_page(request.GET.get('page'))


def _querystring_without_page(request):
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()


def home(request):
    movies, query, sort = _filtered_movies(request)
    is_browsing = not query and not request.GET.get('page')
    context = {
        'page_obj': _paginate(request, movies),
        'query': query,
        'sort': sort,
        'sort_choices': MovieSearchForm.SORT_CHOICES,
        'base_qs': _querystring_without_page(request),
        'recommended': recommended_for(request.user) if is_browsing else None,
        'top_rated': (
            Movie.objects.select_related('category').order_by('-rating')[:6]
            if is_browsing
            else None
        ),
    }
    return render(request, 'movies/home.html', context)


def category_movies(request, slug):
    category = get_object_or_404(Category, slug=slug)
    movies, query, sort = _filtered_movies(request, category=category)
    context = {
        'category': category,
        'page_obj': _paginate(request, movies),
        'query': query,
        'sort': sort,
        'sort_choices': MovieSearchForm.SORT_CHOICES,
        'base_qs': _querystring_without_page(request),
    }
    return render(request, 'movies/category.html', context)


def movie_detail(request, pk):
    movie = get_object_or_404(Movie.objects.select_related('category', 'added_by'), pk=pk)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect(f"{reverse_lazy('accounts:login')}?next={request.path}")
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            comment = comment_form.save(commit=False)
            comment.movie = movie
            comment.user = request.user
            comment.save()
            messages.success(request, 'Your comment has been posted.')
            return redirect(f'{movie.get_absolute_url()}#comments')
    else:
        comment_form = CommentForm()

    context = {
        'movie': movie,
        'comments': movie.comments.select_related('user', 'user__profile'),
        'comment_form': comment_form,
        'is_owner': movie.is_owned_by(request.user),
        'is_favorite': (
            request.user.is_authenticated
            and movie.favorited_by.filter(pk=request.user.pk).exists()
        ),
        'favorite_count': movie.favorited_by.count(),
        'similar_movies': movie.similar_movies(),
    }
    return render(request, 'movies/movie_detail.html', context)


class OwnerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Only the user who added the movie may change or delete it (403 otherwise)."""

    def test_func(self):
        return self.get_object().is_owned_by(self.request.user)


class MovieCreateView(LoginRequiredMixin, CreateView):
    model = Movie
    form_class = MovieForm
    template_name = 'movies/movie_form.html'

    def form_valid(self, form):
        form.instance.added_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, f'"{self.object.title}" has been added.')
        return response


class MovieUpdateView(OwnerRequiredMixin, UpdateView):
    model = Movie
    form_class = MovieForm
    template_name = 'movies/movie_form.html'

    def form_valid(self, form):
        old_poster = None
        if 'poster' in form.changed_data:
            old_poster = Movie.objects.get(pk=self.object.pk).poster
        response = super().form_valid(form)
        if old_poster:
            old_poster.delete(save=False)
        messages.success(self.request, f'"{self.object.title}" has been updated.')
        return response


class MovieDeleteView(OwnerRequiredMixin, DeleteView):
    model = Movie
    template_name = 'movies/movie_confirm_delete.html'
    success_url = reverse_lazy('accounts:profile')

    def form_valid(self, form):
        title, poster = self.object.title, self.object.poster
        response = super().form_valid(form)
        poster.delete(save=False)
        messages.success(self.request, f'"{title}" has been deleted.')
        return response


@login_required
@require_POST
def toggle_favorite(request, pk):
    movie = get_object_or_404(Movie, pk=pk)
    if movie.favorited_by.filter(pk=request.user.pk).exists():
        movie.favorited_by.remove(request.user)
        messages.info(request, f'Removed "{movie.title}" from your favourites.')
    else:
        movie.favorited_by.add(request.user)
        messages.success(request, f'Added "{movie.title}" to your favourites.')
    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/') and not next_url.startswith('//'):
        return redirect(next_url)
    return redirect(movie)


@login_required
def favorites(request):
    movies = request.user.favorite_movies.select_related('category')
    return render(
        request,
        'movies/favorites.html',
        {'page_obj': _paginate(request, movies), 'base_qs': ''},
    )


@login_required
@require_POST
def delete_comment(request, pk):
    comment = get_object_or_404(Comment, pk=pk)
    if comment.user_id != request.user.pk:
        messages.error(request, 'You can only delete your own comments.')
    else:
        comment.delete()
        messages.info(request, 'Your comment has been deleted.')
    return redirect(f'{comment.movie.get_absolute_url()}#comments')
