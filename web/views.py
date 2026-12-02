from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie


# Solo se entrega la página; los datos los pide el JavaScript a /api/
@ensure_csrf_cookie  # los POST a /api/ necesitan la cookie csrftoken
def index(request):
    return render(request, "web/planner.html")
