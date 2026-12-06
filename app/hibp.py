"""Cliente de Have I Been Pwned (HIBP).

Dos modos de funcionamiento, seleccionados con HIBP_MODE en el .env:

* mock: brechas simuladas, sin coste ni clave. Los resultados son deterministas
  (el mismo correo devuelve siempre las mismas brechas) para que la demostración
  sea repetible. Puede simular el error 429 de límite de tasa.
* real: llamada a la API v3 de HIBP con una clave de suscripción (HIBP_API_KEY).
"""
import hashlib
import random
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import quote

import requests

API_URL = "https://haveibeenpwned.com/api/v3/breachedaccount/{cuenta}"
USER_AGENT = "LeakedCheck-prototipo/1.0"


class RateLimitError(Exception):
    """HIBP ha respondido 429: límite de tasa superado."""

    def __init__(self, retry_after=2):
        super().__init__(f"Límite de tasa superado; reintentar en {retry_after} s")
        self.retry_after = retry_after


@dataclass
class Brecha:
    nombre: str
    fecha: date | None
    datos: list[str] = field(default_factory=list)


# Catálogo de brechas FICTICIAS usado en modo mock
CATALOGO_MOCK = [
    Brecha("ForoTecnico (simulada)", date(2019, 3, 14), ["Email addresses", "Usernames", "Passwords"]),
    Brecha("TiendaModa (simulada)", date(2021, 7, 2), ["Email addresses", "Names", "Phone numbers"]),
    Brecha("AppFitness (simulada)", date(2022, 11, 20), ["Email addresses", "Dates of birth"]),
    Brecha("PlataformaCursos (simulada)", date(2023, 5, 8), ["Email addresses", "Names"]),
    Brecha("RedProfesional (simulada)", date(2024, 1, 30), ["Email addresses", "Passwords", "Job titles"]),
]

# Datos cuya exposición implica más gravedad
DATOS_ALTA = {"Passwords", "Password hints", "Credit cards", "Bank account numbers"}
DATOS_MEDIA = {"Phone numbers", "Physical addresses", "Dates of birth", "IP addresses"}


def calcular_severidad(datos):
    """Severidad de una exposición según los datos filtrados."""
    conjunto = set(datos)
    if conjunto & DATOS_ALTA:
        return "alta"
    if conjunto & DATOS_MEDIA:
        return "media"
    return "baja"


class HIBPClient:
    def __init__(self, modo="mock", api_key="", prob_rate_limit=0.0):
        self.modo = modo
        self.api_key = api_key
        self.prob_rate_limit = prob_rate_limit

    def consultar(self, correo):
        """Devuelve la lista de brechas en las que aparece el correo."""
        if self.modo == "real":
            return self._consultar_real(correo)
        return self._consultar_mock(correo)

    # --- Modo real ---------------------------------------------------------
    def _consultar_real(self, correo):
        if not self.api_key:
            raise RuntimeError("HIBP_MODE=real requiere HIBP_API_KEY")
        resp = requests.get(
            API_URL.format(cuenta=quote(correo)),
            params={"truncateResponse": "false"},
            headers={"hibp-api-key": self.api_key, "user-agent": USER_AGENT},
            timeout=20,
        )
        if resp.status_code == 404:            # el correo no aparece en ninguna brecha
            return []
        if resp.status_code == 429:            # límite de tasa superado
            raise RateLimitError(int(resp.headers.get("retry-after", "2")))
        resp.raise_for_status()
        brechas = []
        for b in resp.json():
            fecha = date.fromisoformat(b["BreachDate"]) if b.get("BreachDate") else None
            brechas.append(Brecha(b["Name"], fecha, b.get("DataClasses", [])))
        return brechas

    # --- Modo simulado -----------------------------------------------------
    def _consultar_mock(self, correo):
        if self.prob_rate_limit and random.random() < self.prob_rate_limit:
            raise RateLimitError(retry_after=1)

        correo = correo.lower()
        h = int(hashlib.sha256(correo.encode()).hexdigest(), 16)
        local = correo.split("@")[0]

        # Correos de demostración que siempre aparecen filtrados
        if local.startswith(("filtrado", "pwned")):
            i1 = h % len(CATALOGO_MOCK)
            i2 = (i1 + 1 + (h // 7) % (len(CATALOGO_MOCK) - 1)) % len(CATALOGO_MOCK)  # siempre distinta de i1
            return [CATALOGO_MOCK[i] for i in sorted((i1, i2))]

        # Para el resto, aproximadamente un 40 % aparece en 1 o 2 brechas
        if h % 10 >= 4:
            return []
        n = 1 + (h // 10) % 2
        indices = {(h // (13 ** i)) % len(CATALOGO_MOCK) for i in range(n)}
        return [CATALOGO_MOCK[i] for i in sorted(indices)]
