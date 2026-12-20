from django.urls import path
from captcha.views import captcha_image
from menu import views

urlpatterns = [
    path("api/catalog", views.catalog),
    path("api/challenge", views.challenge),
    path("api/image/<str:key>/", captcha_image, name="captcha-image"),
    path("api/action", views.action),
    path("api/package/<slug:code>", views.package),
    path("api/menu", views.plan),
    path("api/reviews/<int:recipe_id>", views.reviews),
    path("api/moderation", views.reviews),
]
