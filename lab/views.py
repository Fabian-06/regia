from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie  #hace falta la cookie csrftoken para los POST a /api/
def index(request):
    return render(request, "lab/lab.html")
