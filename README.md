# CineVerse — Movie Website and Recommendation Platform

A Django site where users share, find and discuss movies. Users add movies with posters and YouTube trailers, comment on them, keep a favourites list, and get recommendations based on that list. Admins manage categories, movies and users from the Django admin panel.

## Features

### User module
| # | Requirement | Where it lives |
|---|-------------|----------------|
| 1 | Registration and login | `accounts/views.py` → `register`, `LoginView` |
| 2 | Unique username, first name, last name, email and password, with form validation | `accounts/forms.py` → `RegistrationForm`. Username and email are unique regardless of letter case. Names may contain only letters. Django's password validators apply. |
| 3 | Welcome message on registration | A message appears on screen and a welcome email is sent (`templates/accounts/email/`) |
| 4 | Secure login | Django's hashed passwords, CSRF protection, POST-only logout, login required for every write action |
| 5 | View and edit profile | `/accounts/profile/` and `/accounts/profile/edit/` (avatar, bio, location, birth date). Users can also change their password. |
| 6–7 | Add movies with title, poster, description, release date, actors, rating, category and YouTube trailer, all required | `movies/forms.py` → `MovieForm`. The trailer link must be on YouTube, the rating must be 0–10, and the poster must be a real image under 5 MB. |
| 8 | Only the user who added a movie can edit or delete it | `OwnerRequiredMixin` in `movies/views.py` returns 403 to anyone else |
| 9 | Movies grouped by genre | `Category` model, `/category/<slug>/` pages, navbar menu |
| 10 | Search and view by category | Search by title, actor, keyword or genre, sort the results, and browse 12 per page |

Extras: comments (users can delete their own), favourites, **Recommended for you** (top-rated movies from the genres you favourited), **More like this** on each movie page, and public profile pages.

### Admin panel (`/admin/`)
1. **Add a category.** The slug fills itself in from the name.
2. **Add or delete movies.** The list shows poster thumbnails, filters and search, and the edit page has a comments inline.
3. **View users.** The list shows each user's profile and how many movies they added, with filters.
4. **Delete users.** Delete one user or several at once. Their movies stay on the site with no owner; their comments are deleted.

## Setup (Windows)

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_categories      # adds 13 default genres
python manage.py createsuperuser      # an account for the admin panel
python manage.py runserver
```

Then open http://127.0.0.1:8000/. The admin panel is at http://127.0.0.1:8000/admin/.

## Email

By default the welcome email is **printed in the terminal** running `runserver`. To send real email, set these environment variables before starting the server (Gmail example, using an app password):

```powershell
$env:EMAIL_HOST="smtp.gmail.com"; $env:EMAIL_PORT="587"
$env:EMAIL_HOST_USER="you@gmail.com"; $env:EMAIL_HOST_PASSWORD="your-app-password"
$env:DEFAULT_FROM_EMAIL="CineVerse <you@gmail.com>"
```

## Tests

```powershell
python manage.py test
```

38 tests cover registration and validation, the welcome email, login and logout, profile editing, adding movies and validating their fields, owner-only edit and delete, search, category pages, sorting, comments, favourites, recommendations and the admin actions.

## Project layout

```
movieplatform/   settings and root URLs
accounts/        registration, login, profiles (Profile model, forms, views, admin)
movies/          Category, Movie, Comment models; views, forms, admin; seed_categories command
templates/       Bootstrap 5 templates (base, partials, accounts, movies, 403/404)
static/css/      theme styles
media/           uploaded posters and avatars (created at runtime)
```

## Production notes
Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False` and `DJANGO_ALLOWED_HOSTS`, then run `collectstatic`. Serve `media/` with your web server, because Django only serves uploaded files when `DEBUG` is on.
