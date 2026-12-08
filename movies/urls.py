from django.urls import path

from . import views

app_name = 'movies'

urlpatterns = [
    path('', views.home, name='home'),
    path('category/<slug:slug>/', views.category_movies, name='category'),
    path('movies/add/', views.MovieCreateView.as_view(), name='add'),
    path('movies/<int:pk>/', views.movie_detail, name='detail'),
    path('movies/<int:pk>/edit/', views.MovieUpdateView.as_view(), name='edit'),
    path('movies/<int:pk>/delete/', views.MovieDeleteView.as_view(), name='delete'),
    path('movies/<int:pk>/favorite/', views.toggle_favorite, name='toggle_favorite'),
    path('favorites/', views.favorites, name='favorites'),
    path('comments/<int:pk>/delete/', views.delete_comment, name='delete_comment'),
]
