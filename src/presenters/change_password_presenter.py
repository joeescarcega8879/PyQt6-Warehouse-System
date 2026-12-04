from src.common.error_messages import ErrorMessages
from src.domain.password_policy import PasswordPolicy
from src.models.user_model import UserModel
from src.presenters.base_presenter import BasePresenter


class ChangePasswordPresenter(BasePresenter):
    """Cambio de contraseña.

    - Propia (`user_id` es el usuario actual): pide la actual; el servidor cierra las demás
      sesiones y devuelve una nueva (se avisa con `on_own_changed(usuario)`).
    - De otro usuario (pantalla de usuarios): queda como temporal y deberá cambiarla al entrar.
    El servidor registra el cambio en la auditoría.
    """

    def __init__(self, view, user_id, current_user, status_handler, on_own_changed=None):
        super().__init__(view=view, status_handler=status_handler, current_user=current_user)
        self.user_id = user_id
        self._own = user_id == current_user.user_id
        self._on_own_changed = on_own_changed

        self._connect_signals()
        self.view.password_edited.connect(self._on_password_edited)
        self._on_password_edited("")

    def _connect_signals(self):
        self.view.get_button_box().accepted.connect(self._change_password)
        self.view.get_button_box().rejected.connect(self.view.reject)

    def _on_password_edited(self, text: str) -> None:
        self.view.set_checklist(PasswordPolicy.checklist(text))

    def _emit_error(self, message: str) -> None:
        # el error se muestra dentro del diálogo (la barra de estado queda detrás)
        self.view.show_error(message)
        super()._emit_error(message)

    def _change_password(self):
        password = self.view.get_password()
        confirm_password = self.view.get_confirm_password()

        if not password or not confirm_password or (self._own and not self.view.get_current_password()):
            self._emit_error(ErrorMessages.VALIDATION_ERROR)
            return
        if password != confirm_password:
            self._emit_error(ErrorMessages.PASSWORD_MISMATCH)
            return
        is_valid, policy_error = PasswordPolicy.validate(password)
        if not is_valid:
            self._emit_error(policy_error)
            return

        if self._own:
            user, error = UserModel.change_own_password(self.view.get_current_password(), password)
            if error:
                self._emit_error(error)
                return
            if self._on_own_changed:
                self._on_own_changed(user)
        else:
            ok, error = UserModel.change_user_password(self.user_id, password)
            if not ok:
                self._emit_error(error or ErrorMessages.PASSWORD_CHANGE_FAILED)
                return
        self._emit_success(ErrorMessages.PASSWORD_CHANGE_SUCCESS)
        self.view.accept()
