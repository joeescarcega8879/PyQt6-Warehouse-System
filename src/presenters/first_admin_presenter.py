import re

from src.domain.password_policy import PasswordPolicy
from src.models.user_model import UserModel

# Igual que el servidor (app/api_public/almacen/usuarios.py: USERNAME_RE), ya en minúsculas.
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,49}$")


class FirstAdminPresenter:
    """Crea el primer administrador de la empresa y abre su sesión."""

    def __init__(self, view, on_created):
        self.view = view
        self._on_created = on_created
        view.password_edited.connect(lambda t: view.set_checklist(PasswordPolicy.checklist(t)))
        view.create_requested.connect(self._create)
        view.set_checklist(PasswordPolicy.checklist(""))

    def _validate(self, data: dict) -> str | None:
        if not USERNAME_RE.match(data["username"].lower()):
            return "El usuario debe tener de 3 a 50 caracteres: letras, números, punto, guion o guion bajo."
        if not data["full_name"]:
            return "Escribe el nombre completo."
        if data["password"] != data["confirm"]:
            return "Las contraseñas no coinciden."
        ok, error = PasswordPolicy.validate(data["password"])
        return None if ok else error

    def _create(self) -> None:
        data = self.view.get_data()
        if error := self._validate(data):
            self.view.show_error(error)
            return
        self.view.set_busy(True)
        user, error = UserModel.create_initial_admin(data["username"], data["password"], data["full_name"])
        self.view.set_busy(False)
        if error:
            self.view.show_error(error)
            return
        self.view.accept()
        self._on_created(user)
