from src.common.error_messages import ErrorMessages
from src.config.logger_config import logger
from src.models.user_model import UserModel


class LoginPresenter:
    """Inicio de sesión contra el servidor. El bloqueo tras 5 fallos (30 min) lo aplica el
    servidor, que responde igual a un usuario inexistente y a una contraseña mala."""

    def __init__(self, view, on_login_success):
        self.view = view
        self._on_login_success = on_login_success
        self._connect_signals()

    def _connect_signals(self):
        self.view.login_request.connect(self._handle_login)

    def _handle_login(self):
        username, password = self.view.get_credentials()
        if not username or not password:
            self.view.show_error(ErrorMessages.VALIDATION_ERROR)
            return
        user, error = UserModel.authenticate_user(username, password)
        if error:
            self.view.show_error(error)
            return
        logger.info("inicio de sesión: %s", user.username)
        self.view.clear_form()
        self.view.close_view()
        self._on_login_success(user)
