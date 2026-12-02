from datetime import datetime, time

from django.utils import timezone


def now_monterrey() -> datetime:
    # en settings ya esta puesta la zona America/Monterrey asi que localtime da la hora directa
    return timezone.localtime()


def to_monterrey(when: datetime) -> datetime:
    #pasa la fecha a hora de Monterrey y si viene sin zona horaria asumimos que ya es de alli
    if timezone.is_naive(when):
        return timezone.make_aware(when)
    return timezone.localtime(when)


def is_service_open(when: datetime) -> bool:
    # abre a las 4:45 y cierra a las 00:00
    return to_monterrey(when).time() >= time(4, 45)


def headways(when: datetime) -> dict[str, float]:
    #minutos entre trenes por linea segun dia de la semana y franja horaria
    when = to_monterrey(when)
    hour = when.time()

    # fin de semana
    if when.weekday() >= 5:
        if time(12, 0) <= hour <= time(19, 0):
            return {"L1": 6.0, "L2": 6.5, "L3": 7.0}
        return {"L1": 8.0, "L2": 8.5, "L3": 9.0}

    # laborables en hora punta de mañana o tarde
    if time(6, 30) <= hour <= time(9, 30) or time(17, 0) <= hour <= time(20, 30):
        return {"L1": 3.5, "L2": 4.0, "L3": 4.5}

    return {"L1": 5.5, "L2": 6.0, "L3": 6.5}
