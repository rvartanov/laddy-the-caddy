"""Ephemeral authentication state for the private HTTPS management form."""
from dataclasses import dataclass
import hmac
import re
import secrets
import threading
import time


COOKIE = "__Host-laddy"
FORM_AGE = 300
SESSION_AGE = 3600
CAPACITY = 256
FAIL_LIMIT = 5
FAIL_WINDOW = 60


def cookie_header(token, age):
    # A signed-in user may open the dashboard from a different site (e.g. LED).
    # Lax admits that top-level navigation, not cross-site POSTs. The short
    # form ticket stays Strict, and all mutations still need Origin and CSRF.
    same_site = "Strict" if age == FORM_AGE else "Lax"
    return f"{COOKIE}={token}; Path=/; Max-Age={age}; Secure; HttpOnly; SameSite={same_site}"


def cookie_token(headers):
    token = None
    for line in headers.get_all("Cookie", []):
        for part in line.split(";"):
            name, _, value = part.strip().partition("=")
            if name == COOKIE:
                if token is not None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", value):
                    return None
                token = value
    return token


@dataclass(frozen=True)
class Ticket:
    origin: str
    csrf: str
    deadline: float
    generation: tuple | None = None


class BrowserAuth:
    def __init__(self):
        self.forms = {}
        self.sessions = {}
        self.failures = {}
        self.lock = threading.Lock()

    def _issue(self, table, origin, age, generation=None):
        # Fixed lifetimes and insertion order keep the earliest expiry first.
        if len(table) >= CAPACITY:
            del table[next(iter(table))]
        token = secrets.token_urlsafe(32)
        ticket = Ticket(origin, secrets.token_urlsafe(32), time.monotonic() + age, generation)
        table[token] = ticket
        return token, ticket

    def begin(self, origin):
        with self.lock:
            return self._issue(self.forms, origin, FORM_AGE)

    def lookup(self, token, origin, generation):
        with self.lock:
            table = self.sessions if token in self.sessions else self.forms
            ticket = table.get(token)
            if ticket and ticket.origin == origin:
                if ticket.deadline > time.monotonic() and (
                        ticket.generation is None or ticket.generation == generation):
                    return ticket
                del table[token]
            return None

    def login(self, token, ticket, device, supplied, expected, generation):
        with self.lock:
            table = self.forms if ticket.generation is None else self.sessions
            now = time.monotonic()
            if table.get(token) is not ticket or now >= ticket.deadline:
                return 400, None
            # Device is canonicalised only after the ingress allowlist check.
            for key, (_, until) in list(self.failures.items()):
                if now >= until:
                    del self.failures[key]
            count, until = self.failures.get(device, (0, now + FAIL_WINDOW))
            if count >= FAIL_LIMIT or (not count and len(self.failures) >= CAPACITY):
                return 429, None
            if not hmac.compare_digest(supplied, expected):
                self.failures[device] = (count + 1, until)
                return 401, None
            self.failures.pop(device, None)
            del table[token]
            new_token, _ = self._issue(self.sessions, ticket.origin, SESSION_AGE, generation)
            return 303, new_token

    def logout(self, token):
        with self.lock:
            self.sessions.pop(token, None)
