from django import forms

from accounts.forms import BootstrapFormMixin

from .models import Comment, Movie

MAX_POSTER_SIZE = 5 * 1024 * 1024  # 5 MB


class MovieForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Movie
        fields = (
            'title',
            'poster',
            'description',
            'release_date',
            'actors',
            'rating',
            'category',
            'trailer_url',
        )
        widgets = {
            'release_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'description': forms.Textarea(attrs={'rows': 5}),
            'rating': forms.NumberInput(attrs={'step': '0.1', 'min': '0', 'max': '10'}),
            'poster': forms.FileInput(attrs={'accept': 'image/*'}),
            'trailer_url': forms.URLInput(
                attrs={'placeholder': 'https://www.youtube.com/watch?v=...'}
            ),
            'actors': forms.TextInput(attrs={'placeholder': 'Actor One, Actor Two, ...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].empty_label = 'Select a category'

    def clean_title(self):
        return self.cleaned_data['title'].strip()

    def clean_actors(self):
        actors = [a.strip() for a in self.cleaned_data['actors'].split(',') if a.strip()]
        if not actors:
            raise forms.ValidationError('Enter at least one actor.')
        return ', '.join(actors)

    def clean_poster(self):
        poster = self.cleaned_data.get('poster')
        # Only newly uploaded files have a content_type; existing files are left alone.
        if poster and hasattr(poster, 'content_type'):
            if poster.size > MAX_POSTER_SIZE:
                raise forms.ValidationError('Poster must be smaller than 5 MB.')
        return poster


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ('text',)
        labels = {'text': ''}
        widgets = {
            'text': forms.Textarea(
                attrs={
                    'rows': 3,
                    'class': 'form-control',
                    'placeholder': 'Share your thoughts about this movie...',
                }
            )
        }


class MovieSearchForm(forms.Form):
    SORT_CHOICES = [
        ('newest', 'Newest added'),
        ('rating', 'Top rated'),
        ('release', 'Latest release'),
        ('title', 'Title A-Z'),
    ]
    q = forms.CharField(required=False)
    sort = forms.ChoiceField(choices=SORT_CHOICES, required=False)
