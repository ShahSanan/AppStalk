from django.contrib import admin
from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required

urlpatterns = [
    path('', views.home, name='home'),
    path('signup/', views.signup_view, name='signup'),
    path('about/', views.about, name='about'),
    path('login/', auth_views.LoginView.as_view(
        template_name='login.html'
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('subscribe/free/', login_required(views.subscribe_free), name='subscribe_free'),
    path('dashboard/', login_required(views.dashboard), name='dashboard'),
    
    path('room/<str:room_id>/', views.room_detail, name='room_detail'), # For the chat page itself

    # --- CORRECTED API PATHS ---
    path(
        'api/room/<str:room_id>/send/', # <-- CHANGED: Matches JS fetch URL
        views.api_send_message,
        name='api_send_message'
    ),
    path(
        'api/room/<str:room_id>/clear/', # <-- CHANGED: Matches JS fetch URL
        views.api_clear_chat,
        name='api_clear_chat'
    ),
    
    
    path('dashboard/invite/', views.generate_client_invite, name='generate_client_invite'),
    path('invite/<uuid:token>/', views.accept_invite,name='accept_invite'),

]