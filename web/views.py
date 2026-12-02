from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie


#aqui solo devolvemos la pagina y el js pide los datos a /api/
@ensure_csrf_cookie  #hace falta la cookie csrftoken para los POST a /api/
def index(request):
    return render(request, "web/planner.html")
