from __future__ import annotations

import webbrowser
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.constants import APP_NAME, APP_VERSION
from app.models import ProfileInfo, SteamAccount
from app.services.config_transfer import (
    TransferError,
    TransferOptions,
    transfer_dota_config,
)
from app.services.profile_service import ProfileLookupError, ProfileService
from app.services.settings_service import AppSettings, SettingsService
from app.services.steam_id import SteamIdError, parse_steam_input
from app.services.steam_locator import find_steam_path, scan_accounts


class ProfileLookupThread(QThread):
    completed = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, value: str, api_key: str) -> None:
        super().__init__()
        self.value = value
        self.api_key = api_key

    def run(self) -> None:
        try:
            identity = parse_steam_input(self.value)
            profile = ProfileService(self.api_key).lookup(identity)
            self.completed.emit(profile)
        except (SteamIdError, ProfileLookupError, ValueError) as exc:
            self.failed.emit(str(exc))
        except Exception as exc:
            self.failed.emit(f"Неожиданная ошибка: {exc}")


class AccountPreview(QFrame):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.setObjectName("ProfileCard")
        self.setMinimumHeight(170)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(7)

        caption = QLabel(title)
        caption.setObjectName("Muted")
        self.name_label = QLabel("Аккаунт не выбран")
        self.name_label.setObjectName("BigName")
        self.id_label = QLabel("SteamID64: —")
        self.path_label = QLabel("Папка: —")
        self.path_label.setWordWrap(True)
        self.remote_label = QLabel("Dota 2 remote: —")
        self.cfg_label = QLabel("local/cfg: —")

        layout.addWidget(caption)
        layout.addWidget(self.name_label)
        layout.addWidget(self.id_label)
        layout.addWidget(self.path_label)
        layout.addStretch(1)
        layout.addWidget(self.remote_label)
        layout.addWidget(self.cfg_label)

    def set_account(self, account: SteamAccount | None) -> None:
        if account is None:
            self.name_label.setText("Аккаунт не выбран")
            self.id_label.setText("SteamID64: —")
            self.path_label.setText("Папка: —")
            self.remote_label.setText("Dota 2 remote: —")
            self.cfg_label.setText("local/cfg: —")
            return

        suffix = "  •  последний вход" if account.most_recent else ""
        self.name_label.setText(f"{account.display_name}{suffix}")
        login = f" ({account.account_name})" if account.account_name else ""
        self.id_label.setText(f"SteamID64: {account.steamid64}{login}")
        self.path_label.setText(f"userdata: {account.userdata_path}")
        self.remote_label.setText(
            "Dota 2 remote: найден" if account.remote_path.is_dir() else "Dota 2 remote: не найден"
        )
        self.cfg_label.setText(
            "local/cfg: найден" if account.local_cfg_path.is_dir() else "local/cfg: не найден"
        )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1180, 760)
        self.setMinimumSize(980, 650)

        self.settings_service = SettingsService()
        self.settings = self.settings_service.load()
        self.steam_path: Path | None = None
        self.accounts: list[SteamAccount] = []
        self.lookup_thread: ProfileLookupThread | None = None
        self.current_profile_url = ""

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.setCentralWidget(root)

        root_layout.addWidget(self._build_sidebar())
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_transfer_page())
        self.pages.addWidget(self._build_lookup_page())
        self.pages.addWidget(self._build_settings_page())
        root_layout.addWidget(self.pages, 1)

        self.statusBar().showMessage("Готово")
        self._set_page(0)
        self._detect_steam()

    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(18, 24, 18, 18)
        layout.setSpacing(8)

        brand = QLabel("Dota Bridge")
        brand.setObjectName("Brand")
        subtitle = QLabel("Steam config utility")
        subtitle.setObjectName("BrandSub")
        layout.addWidget(brand)
        layout.addWidget(subtitle)
        layout.addSpacing(22)

        self.nav_buttons: list[QPushButton] = []
        for index, text in enumerate(("Перенос конфига", "SteamID Inspector", "Настройки")):
            button = QPushButton(text)
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, i=index: self._set_page(i))
            self.nav_buttons.append(button)
            layout.addWidget(button)

        layout.addStretch(1)
        version = QLabel(f"v{APP_VERSION}\nPython • PyQt6")
        version.setObjectName("Muted")
        layout.addWidget(version)
        return sidebar

    def _page_shell(self, title: str, description: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(30, 26, 30, 26)
        outer.setSpacing(18)

        title_label = QLabel(title)
        title_label.setObjectName("PageTitle")
        description_label = QLabel(description)
        description_label.setObjectName("PageDescription")
        description_label.setWordWrap(True)

        outer.addWidget(title_label)
        outer.addWidget(description_label)
        return page, outer

    def _card(self, title: str = "") -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        if title:
            label = QLabel(title)
            label.setObjectName("CardTitle")
            layout.addWidget(label)
        return card, layout

    def _build_transfer_page(self) -> QWidget:
        page, outer = self._page_shell(
            "Перенос настроек Dota 2",
            "Программа связывает папки userdata с реальными Steam-аккаунтами и переносит только нужные каталоги AppID 570.",
        )

        steam_card, steam_layout = self._card("Steam")
        row = QHBoxLayout()
        self.steam_path_label = QLabel("Steam пока не найден")
        self.steam_path_label.setWordWrap(True)
        choose_button = QPushButton("Выбрать папку")
        choose_button.clicked.connect(self._choose_steam_path)
        refresh_button = QPushButton("Обновить")
        refresh_button.clicked.connect(self._detect_steam)
        row.addWidget(self.steam_path_label, 1)
        row.addWidget(choose_button)
        row.addWidget(refresh_button)
        steam_layout.addLayout(row)
        outer.addWidget(steam_card)

        selectors_card, selectors_layout = self._card("Аккаунты")
        selector_row = QHBoxLayout()

        source_column = QVBoxLayout()
        source_column.addWidget(QLabel("Откуда копировать"))
        self.source_combo = QComboBox()
        self.source_combo.currentIndexChanged.connect(self._update_account_previews)
        source_column.addWidget(self.source_combo)
        self.source_preview = AccountPreview("ИСТОЧНИК")
        source_column.addWidget(self.source_preview)

        target_column = QVBoxLayout()
        target_column.addWidget(QLabel("Куда копировать"))
        self.target_combo = QComboBox()
        self.target_combo.currentIndexChanged.connect(self._update_account_previews)
        target_column.addWidget(self.target_combo)
        self.target_preview = AccountPreview("ПОЛУЧАТЕЛЬ")
        target_column.addWidget(self.target_preview)

        selector_row.addLayout(source_column, 1)
        selector_row.addSpacing(12)
        selector_row.addLayout(target_column, 1)
        selectors_layout.addLayout(selector_row)
        outer.addWidget(selectors_card)

        options_card, options_layout = self._card("Что переносить")
        self.remote_checkbox = QCheckBox("remote — бинды, настройки игры, сетки героев и другие облачные данные")
        self.remote_checkbox.setChecked(True)
        self.local_checkbox = QCheckBox("local/cfg — локальные и графические параметры")
        self.backup_checkbox = QCheckBox("Сделать резервную копию файлов получателя")
        self.backup_checkbox.setChecked(True)
        options_layout.addWidget(self.remote_checkbox)
        options_layout.addWidget(self.local_checkbox)
        options_layout.addWidget(self.backup_checkbox)

        warning = QLabel(
            "Steam и Dota 2 должны быть полностью закрыты. После переноса при конфликте Steam Cloud выбирайте локальные файлы."
        )
        warning.setObjectName("Hint")
        warning.setWordWrap(True)
        options_layout.addWidget(warning)

        transfer_button = QPushButton("Перенести конфиг")
        transfer_button.setObjectName("PrimaryButton")
        transfer_button.clicked.connect(self._transfer)
        options_layout.addWidget(transfer_button)
        self.transfer_result = QLabel("")
        self.transfer_result.setWordWrap(True)
        options_layout.addWidget(self.transfer_result)
        outer.addWidget(options_card)
        outer.addStretch(1)
        return self._wrap_scroll(page)

    def _build_lookup_page(self) -> QWidget:
        page, outer = self._page_shell(
            "SteamID Inspector",
            "Распознаёт SteamID64, SteamID2, SteamID3, AccountID, пользовательский адрес и ссылку на профиль.",
        )

        search_card, search_layout = self._card("Поиск аккаунта")
        search_row = QHBoxLayout()
        self.lookup_input = QLineEdit()
        self.lookup_input.setPlaceholderText(
            "Например: 7656119..., STEAM_0:1:..., [U:1:...], AccountID или ссылка"
        )
        self.lookup_input.returnPressed.connect(self._lookup_profile)
        self.lookup_button = QPushButton("Найти")
        self.lookup_button.setObjectName("PrimaryButton")
        self.lookup_button.clicked.connect(self._lookup_profile)
        search_row.addWidget(self.lookup_input, 1)
        search_row.addWidget(self.lookup_button)
        search_layout.addLayout(search_row)
        outer.addWidget(search_card)

        result_card, result_layout = self._card("Результат")
        profile_row = QHBoxLayout()
        self.avatar_label = QLabel("STEAM")
        self.avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar_label.setFixedSize(128, 128)
        self.avatar_label.setStyleSheet(
            "background:#0f1219;border:1px solid #343a49;border-radius:14px;color:#727b90;font-weight:700;"
        )

        details = QVBoxLayout()
        self.profile_name = QLabel("Аккаунт ещё не выбран")
        self.profile_name.setObjectName("BigName")
        self.profile_status = QLabel("—")
        self.profile_status.setObjectName("Muted")
        self.profile_real_name = QLabel("")
        self.profile_real_name.setObjectName("Value")
        details.addWidget(self.profile_name)
        details.addWidget(self.profile_status)
        details.addWidget(self.profile_real_name)
        details.addStretch(1)

        profile_row.addWidget(self.avatar_label)
        profile_row.addSpacing(16)
        profile_row.addLayout(details, 1)
        result_layout.addLayout(profile_row)

        self.id64_label = QLabel("SteamID64: —")
        self.id2_label = QLabel("SteamID2: —")
        self.id3_label = QLabel("SteamID3: —")
        self.accountid_label = QLabel("AccountID: —")
        for label in (self.id64_label, self.id2_label, self.id3_label, self.accountid_label):
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            result_layout.addWidget(label)

        self.open_profile_button = QPushButton("Открыть профиль Steam")
        self.open_profile_button.setEnabled(False)
        self.open_profile_button.clicked.connect(self._open_current_profile)
        result_layout.addWidget(self.open_profile_button)
        self.lookup_error = QLabel("")
        self.lookup_error.setWordWrap(True)
        result_layout.addWidget(self.lookup_error)
        outer.addWidget(result_card)
        outer.addStretch(1)
        return self._wrap_scroll(page)

    def _build_settings_page(self) -> QWidget:
        page, outer = self._page_shell(
            "Настройки",
            "API-ключ необязателен. Без него приложение использует публичную XML-страницу профиля Steam.",
        )

        path_card, path_layout = self._card("Путь к Steam")
        self.settings_path_input = QLineEdit(self.settings.steam_path)
        path_row = QHBoxLayout()
        path_row.addWidget(self.settings_path_input, 1)
        browse = QPushButton("Обзор")
        browse.clicked.connect(self._choose_settings_steam_path)
        path_row.addWidget(browse)
        path_layout.addLayout(path_row)
        outer.addWidget(path_card)

        api_card, api_layout = self._card("Steam Web API")
        self.api_key_input = QLineEdit(self.settings.api_key)
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("Необязательно")
        api_layout.addWidget(self.api_key_input)
        note = QLabel(
            "Не вшивайте свой API-ключ в публичный EXE или GitHub-репозиторий. "
            "Здесь ключ хранится только локально в настройках текущего пользователя."
        )
        note.setObjectName("Hint")
        note.setWordWrap(True)
        api_layout.addWidget(note)
        outer.addWidget(api_card)

        save_button = QPushButton("Сохранить настройки")
        save_button.setObjectName("PrimaryButton")
        save_button.clicked.connect(self._save_settings)
        outer.addWidget(save_button)
        outer.addStretch(1)
        return self._wrap_scroll(page)

    @staticmethod
    def _wrap_scroll(widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        return scroll

    def _set_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for button_index, button in enumerate(self.nav_buttons):
            button.setChecked(button_index == index)

    def _choose_steam_path(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Выберите папку Steam")
        if selected:
            self.settings.steam_path = selected
            self.settings_path_input.setText(selected)
            self.settings_service.save(self.settings)
            self._detect_steam()

    def _choose_settings_steam_path(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Выберите папку Steam")
        if selected:
            self.settings_path_input.setText(selected)

    def _save_settings(self) -> None:
        self.settings = AppSettings(
            steam_path=self.settings_path_input.text().strip(),
            api_key=self.api_key_input.text().strip(),
        )
        self.settings_service.save(self.settings)
        self.statusBar().showMessage("Настройки сохранены", 4000)
        self._detect_steam()

    def _detect_steam(self) -> None:
        preferred = self.settings_path_input.text().strip() if hasattr(self, "settings_path_input") else self.settings.steam_path
        self.steam_path = find_steam_path(preferred)
        if not self.steam_path:
            self.steam_path_label.setText("Steam не найден автоматически. Укажите папку вручную.")
            self.accounts = []
            self._fill_account_combos()
            return

        self.steam_path_label.setText(str(self.steam_path))
        self.accounts = scan_accounts(self.steam_path)
        self.settings.steam_path = str(self.steam_path)
        if hasattr(self, "settings_path_input"):
            self.settings_path_input.setText(str(self.steam_path))
        self._fill_account_combos()
        self.statusBar().showMessage(f"Найдено Steam-аккаунтов: {len(self.accounts)}", 5000)

    def _fill_account_combos(self) -> None:
        for combo in (self.source_combo, self.target_combo):
            combo.blockSignals(True)
            combo.clear()
            for account in self.accounts:
                marker = "★ " if account.most_recent else ""
                login = f" • {account.account_name}" if account.account_name else ""
                dota = " • Dota" if account.remote_path.is_dir() else ""
                combo.addItem(f"{marker}{account.display_name}{login}{dota}", account.account_id)
            combo.blockSignals(False)

        if len(self.accounts) > 1:
            self.source_combo.setCurrentIndex(0)
            self.target_combo.setCurrentIndex(1)
        elif self.accounts:
            self.source_combo.setCurrentIndex(0)
            self.target_combo.setCurrentIndex(0)
        self._update_account_previews()

    def _selected_account(self, combo: QComboBox) -> SteamAccount | None:
        if combo.currentIndex() < 0:
            return None
        account_id = combo.currentData()
        return next((item for item in self.accounts if item.account_id == account_id), None)

    def _update_account_previews(self) -> None:
        self.source_preview.set_account(self._selected_account(self.source_combo))
        self.target_preview.set_account(self._selected_account(self.target_combo))

    def _transfer(self) -> None:
        source = self._selected_account(self.source_combo)
        target = self._selected_account(self.target_combo)
        if not source or not target:
            QMessageBox.warning(self, APP_NAME, "Сначала выберите два Steam-аккаунта.")
            return

        options = TransferOptions(
            copy_remote=self.remote_checkbox.isChecked(),
            copy_local_cfg=self.local_checkbox.isChecked(),
            create_backup=self.backup_checkbox.isChecked(),
        )

        confirmation = QMessageBox.question(
            self,
            "Подтверждение переноса",
            f"Скопировать настройки:\n\n{source.display_name}\n→ {target.display_name}\n\n"
            "Файлы выбранных каталогов получателя будут заменены.",
        )
        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            report = transfer_dota_config(source, target, options)
        except TransferError as exc:
            QMessageBox.critical(self, "Перенос не выполнен", str(exc))
            self.transfer_result.setText(str(exc))
            return
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка файловой системы", str(exc))
            self.transfer_result.setText(str(exc))
            return

        message = "Перенесено: " + ", ".join(report.copied) + "."
        if report.backup_path:
            message += f"\nРезервная копия: {report.backup_path}"
        self.transfer_result.setText(message)
        QMessageBox.information(self, "Готово", message)
        self._detect_steam()

    def _lookup_profile(self) -> None:
        value = self.lookup_input.text().strip()
        if not value:
            self.lookup_error.setText("Введите идентификатор или ссылку.")
            return

        if self.lookup_thread and self.lookup_thread.isRunning():
            return

        self.lookup_button.setEnabled(False)
        self.lookup_button.setText("Поиск…")
        self.lookup_error.setText("")
        self.statusBar().showMessage("Запрашиваю данные Steam…")
        self.lookup_thread = ProfileLookupThread(value, self.api_key_input.text().strip())
        self.lookup_thread.completed.connect(self._show_profile)
        self.lookup_thread.failed.connect(self._show_lookup_error)
        self.lookup_thread.finished.connect(self._lookup_finished)
        self.lookup_thread.start()

    def _lookup_finished(self) -> None:
        self.lookup_button.setEnabled(True)
        self.lookup_button.setText("Найти")

    def _show_profile(self, profile: ProfileInfo) -> None:
        identity = profile.identity
        self.profile_name.setText(profile.personaname)
        status_parts = [part for part in (profile.online_state, profile.visibility) if part]
        self.profile_status.setText(" • ".join(status_parts) or "Данные получены")
        extra_parts = [part for part in (profile.real_name, profile.country_code, profile.member_since) if part]
        self.profile_real_name.setText(" • ".join(extra_parts))

        self.id64_label.setText(f"SteamID64: {identity.steamid64}")
        self.id2_label.setText(f"SteamID2: {identity.steamid2}")
        self.id3_label.setText(f"SteamID3: {identity.steamid3}")
        self.accountid_label.setText(f"AccountID: {identity.account_id}")
        self.current_profile_url = profile.profile_url
        self.open_profile_button.setEnabled(bool(self.current_profile_url))
        self.lookup_error.setText("")

        if profile.avatar_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(profile.avatar_bytes):
                self.avatar_label.setPixmap(
                    pixmap.scaled(
                        self.avatar_label.size(),
                        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        else:
            self.avatar_label.clear()
            self.avatar_label.setText("STEAM")

        self.statusBar().showMessage("Аккаунт найден", 5000)

    def _show_lookup_error(self, message: str) -> None:
        self.lookup_error.setText(message)
        self.statusBar().showMessage("Аккаунт не найден", 5000)

    def _open_current_profile(self) -> None:
        if self.current_profile_url:
            webbrowser.open(self.current_profile_url)
