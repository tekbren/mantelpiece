"""Stops the sign-in form being used to guess passwords."""
import time

WINDOW = 15 * 60


class Limit:
    def __init__(self, per_user=5, per_server=20):
        self.per_user, self.per_server = per_user, per_server
        self.failed, self.busy = [], set()     # (when, user, server)

    def start(self, user, server):
        """False when this attempt must wait."""
        now = time.monotonic()
        self.failed = [f for f in self.failed if now - f[0] < WINDOW]
        if (user in self.busy or sum(f[1] == user for f in self.failed) >= self.per_user
                or sum(f[2] == server for f in self.failed) >= self.per_server):
            return False
        self.busy.add(user)
        return True

    def finish(self, user, server, ok):
        self.busy.discard(user)
        if not ok:
            self.failed.append((time.monotonic(), user, server))
