# -*- coding: utf-8 -*-
"""The "Server" section of both dialogs: server URL and API key, "Get an API key..." and "Test connection"."""
from qgis.core import QgsApplication, QgsTask
from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from . import plugin_settings
from .api_client import ApiClient, normalize_server_url, user_message_for
from .transport_qgis import QgisBlockingTransport


class ServerBox(QgsCollapsibleGroupBox):
    """registry must provide track_task(task) (the plugin object). on_connected() is called after a test that
    succeeded, which saves the URL and the key."""

    def __init__(self, registry, on_connected=None, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.on_connected = on_connected
        self.setTitle(self.tr('Server'))
        server_layout = QVBoxLayout(self)
        url_row = QHBoxLayout()
        url_row.addWidget(QLabel(self.tr('Server URL:')))
        self.server_edit = QLineEdit(plugin_settings.server_url())
        url_row.addWidget(self.server_edit, 1)
        server_layout.addLayout(url_row)
        key_row = QHBoxLayout()
        key_row.addWidget(QLabel(self.tr('API key:')))
        self.key_edit = QLineEdit(plugin_settings.api_key())
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        key_row.addWidget(self.key_edit, 1)
        self.show_key = QCheckBox(self.tr('Show'))
        self.show_key.toggled.connect(self._toggle_key_visibility)
        key_row.addWidget(self.show_key)
        server_layout.addLayout(key_row)
        actions_row = QHBoxLayout()
        get_key = QPushButton(self.tr('Get an API key...'))
        get_key.setToolTip(self.tr('Opens your profile — create a key with scopes '
                                   'projects:read and projects:write'))
        get_key.clicked.connect(self._open_key_page)
        actions_row.addWidget(get_key)
        self.test_button = QPushButton(self.tr('Test connection'))
        self.test_button.clicked.connect(self._test_connection)
        actions_row.addWidget(self.test_button)
        self.test_label = QLabel('')
        actions_row.addWidget(self.test_label, 1)
        server_layout.addLayout(actions_row)
        self.setCollapsed(bool(plugin_settings.api_key()))

    def values(self):
        """(server URL, API key) as entered."""
        return normalize_server_url(self.server_edit.text()), self.key_edit.text().strip()

    def _toggle_key_visibility(self, show):
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Normal if show
                                  else QLineEdit.EchoMode.Password)

    def _open_key_page(self):
        server = normalize_server_url(self.server_edit.text()) or plugin_settings.DEFAULT_SERVER_URL
        QDesktopServices.openUrl(QUrl(server + '/profile#api-keys'))

    def _test_connection(self):
        server, key = self.values()
        if not server or not key:
            self.test_label.setText(self.tr('Enter the server URL and API key first.'))
            return
        client = ApiClient(server, key, transport=QgisBlockingTransport(), max_retries=1)
        self.test_button.setEnabled(False)
        self.test_label.setText(self.tr('Testing...'))

        def _work(_task):
            client.list_projects()
            return True

        def _finished(exception, _result=None):
            try:
                self.test_button.setEnabled(True)
                if exception is None:
                    self.test_label.setText(self.tr('Connected — the key works.'))
                    plugin_settings.set_server_url(server)
                    plugin_settings.set_api_key(key)
                    if self.on_connected is not None:
                        self.on_connected()
                else:
                    self.test_label.setText(user_message_for(exception, server))
            except RuntimeError:
                pass  # dialog already closed/deleted

        task = QgsTask.fromFunction('360ForYou: test connection', _work,
                                    on_finished=_finished)
        self.registry.track_task(task)
        QgsApplication.taskManager().addTask(task)
