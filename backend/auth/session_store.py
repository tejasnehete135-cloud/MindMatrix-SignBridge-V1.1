import threading


class SessionStore:
    def __init__(self):
        self.current = None
        self.lock = threading.Lock()

    def create(self, user_id, is_guest, role):
        import datetime

        session = {
            "user_id": user_id,
            "is_guest": bool(is_guest),
            "role": role,
            "started_at": datetime.datetime.now(datetime.UTC).isoformat(),
        }
        with self.lock:
            self.current = session
        return dict(session)

    def clear(self):
        with self.lock:
            session = self.current
            self.current = None
        return session

    def get(self):
        with self.lock:
            return dict(self.current) if self.current else None
