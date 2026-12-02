"""Hora de Monterrey, horario de servicio y frecuencias de paso."""
from datetime import datetime, time

from django.utils import timezone


def now_monterrey() -> datetime:
    # TIME_ZONE es America/Monterrey, así que localtime() ya da esa hora
    return timezone.localtime()


def to_monterrey(when: datetime) -> datetime:
    """Pasa una hora a la de Monterrey. Si no trae zona, se asume que ya lo es."""
    if timezone.is_naive(when):
        return timezone.make_aware(when)
    return timezone.localtime(when)


def is_service_open(when: datetime) -> bool:
    # El metro abre a las 4:45 y cierra a medianoche
    return to_monterrey(when).time() >= time(4, 45)


def headways(when: datetime) -> dict[str, float]:
    """Minutos entre trenes de cada línea según el día y la hora."""
    when = to_monterrey(when)
    hour = when.time()

    # Sábado y domingo
    if when.weekday() >= 5:
        if time(12, 0) <= hour <= time(19, 0):
            return {"L1": 6.0, "L2": 6.5, "L3": 7.0}
        return {"L1": 8.0, "L2": 8.5, "L3": 9.0}

    # Entre semana: hora punta de mañana o de tarde
    if time(6, 30) <= hour <= time(9, 30) or time(17, 0) <= hour <= time(20, 30):
        return {"L1": 3.5, "L2": 4.0, "L3": 4.5}

    return {"L1": 5.5, "L2": 6.0, "L3": 6.5}
