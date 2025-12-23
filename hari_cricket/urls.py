from django.contrib import admin
from django.urls import path
from cricket import views
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.dashboard, name='dashboard'),
    path('create-match/', views.create_match, name='create_match'),
    path('edit-match/<int:match_id>/', views.edit_match, name='edit_match'),
    path('delete-match/<int:match_id>/', views.delete_match, name='delete_match'),
    path('match/<int:match_id>/', views.match_detail, name='match_detail'),

    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
    path('signup/', views.signup, name='signup'),
    path('create-team/', views.create_team, name='create_team'),
    path('team/<int:team_id>/', views.manage_team, name='manage_team'),
    path('profile/', views.profile_settings, name='profile_settings'),

]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
