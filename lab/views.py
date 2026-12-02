from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie  # los POST a /api/ necesitan la cookie csrftoken
def index(request):
    return render(request, "lab/lab.html")
