# Third Party Dependencies
import flask_login
from google.auth.transport import requests as google_requests  # don't confuse with flask.request
from google.oauth2 import id_token


class BakuUser(flask_login.UserMixin):
    def __init__(self, token, GOOGLE_CLIENT_ID):
        self.is_authenticated = False
        self.email = ""
        try:
            id_info = id_token.verify_oauth2_token(token, google_requests.Request(), GOOGLE_CLIENT_ID)

            self.domain = id_info.get("hd")
            self.email = id_info.get("email")
            self.name = id_info.get("name")

            if self.domain == "n26.com":
                self.is_authenticated = True

        except Exception:
            self.is_authenticated = False

    def is_authenticated(self):
        return self.is_authenticated

    def is_active(self):
        return True

    def get_id(self):
        return self.email

    def __repr__(self):
        return f"{self.email}"
