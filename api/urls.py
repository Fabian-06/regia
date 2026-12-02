# El frontend usa estas rutas: si se cambian hay que cambiar también api.js
from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("health/", views.health, name="health"),
    path("stations/", views.stations, name="stations"),
    path("context/", views.context, name="context"),
    path("route/", views.route, name="route"),
    path("assistant/", views.assistant, name="assistant"),
]
