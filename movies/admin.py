from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html

from .models import Category, Comment, Movie


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'movie_count')
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_movie_count=Count('movies'))

    @admin.display(description='Movies', ordering='_movie_count')
    def movie_count(self, obj):
        return obj._movie_count


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    fields = ('user', 'text', 'created_at')
    readonly_fields = ('created_at',)
    autocomplete_fields = ('user',)


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = (
        'poster_thumb',
        'title',
        'category',
        'release_date',
        'rating',
        'added_by',
        'created_at',
    )
    list_display_links = ('poster_thumb', 'title')
    list_filter = ('category', 'release_date', 'created_at')
    search_fields = ('title', 'actors', 'description', 'added_by__username')
    date_hierarchy = 'release_date'
    autocomplete_fields = ('added_by',)
    readonly_fields = ('poster_preview', 'created_at', 'updated_at')
    filter_horizontal = ('favorited_by',)
    inlines = [CommentInline]
    fieldsets = (
        (None, {'fields': ('title', 'category', 'description', 'actors')}),
        ('Media', {'fields': ('poster', 'poster_preview', 'trailer_url')}),
        ('Details', {'fields': ('release_date', 'rating', 'added_by')}),
        ('Activity', {'fields': ('favorited_by', 'created_at', 'updated_at'), 'classes': ('collapse',)}),
    )

    @admin.display(description='Poster')
    def poster_thumb(self, obj):
        if obj.poster:
            return format_html('<img src="{}" style="height:60px;border-radius:4px">', obj.poster.url)
        return '-'

    @admin.display(description='Preview')
    def poster_preview(self, obj):
        if obj.poster:
            return format_html('<img src="{}" style="max-height:240px;border-radius:6px">', obj.poster.url)
        return '-'

    def save_model(self, request, obj, form, change):
        if not change and obj.added_by_id is None:
            obj.added_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('movie', 'user', 'short_text', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('text', 'user__username', 'movie__title')
    autocomplete_fields = ('movie', 'user')

    @admin.display(description='Comment')
    def short_text(self, obj):
        return obj.text if len(obj.text) <= 60 else obj.text[:57] + '...'
