# -*- coding: utf-8 -*-
"""The "Add a project to the map" dialog: lists your projects that have a point cloud or map layers, and adds the
chosen ones to the map. The server is asked in background tasks; the layers are made on the main thread, after
the dialog has closed."""
from qgis.core import Qgis, QgsApplication, QgsTask
from qgis.PyQt.QtCore import QCoreApplication, Qt
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from . import plugin_settings, project_layers, project_sources
from .api_client import ApiClient, user_message_for
from .main_dialog import BAR_TITLE
from .server_box import ServerBox
from .transport_qgis import QgisBlockingTransport

_INDEX_ROLE = Qt.ItemDataRole.UserRole  # the project's index in self._projects


class AddProjectDialog(QDialog):
    """registry must provide track_task(task) (the plugin object)."""

    def __init__(self, iface, registry, parent=None):
        super().__init__(parent or iface.mainWindow())
        self.iface = iface
        self.registry = registry
        self._projects = []
        self.setWindowTitle(self.tr('Add a 360ForYou project to the map'))
        self.resize(560, 520)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(self.tr('Your projects with a point cloud or map layers:')))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([self.tr('Project'), self.tr('Adds')])
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.itemDoubleClicked.connect(lambda _item, _column: self.accept())
        layout.addWidget(self.tree, 1)
        self.status_label = QLabel('')
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.server_box = ServerBox(registry, on_connected=self._load_projects)
        layout.addWidget(self.server_box)

        buttons = QDialogButtonBox()
        buttons.addButton(self.tr('Add to map'), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._load_projects()

    def _load_projects(self):
        self.tree.clear()
        self._projects = []
        server, key = self.server_box.values()
        if not server or not key:
            self.status_label.setText(self.tr('Enter the server URL and your API key under "Server", '
                                              'then press "Test connection".'))
            self.server_box.setCollapsed(False)
            return
        self.status_label.setText(self.tr('Loading your projects...'))
        client = ApiClient(server, key, transport=QgisBlockingTransport(), max_retries=1)

        def _work(_task):
            return client.list_projects()

        def _finished(exception, result=None):
            try:
                if exception is None:
                    self._fill(result.get('projects') or [])
                else:
                    self.status_label.setText(user_message_for(exception, server))
            except RuntimeError:
                pass  # dialog already closed/deleted

        task = QgsTask.fromFunction('360ForYou: list projects', _work, on_finished=_finished)
        self.registry.track_task(task)
        QgsApplication.taskManager().addTask(task)

    def _fill(self, projects):
        self._projects = [project for project in projects if project_sources.has_map_data(project)]
        for index, project in enumerate(self._projects):
            adds = []
            if project.get('potree'):
                adds.append(self.tr('point cloud'))
            if project.get('geotiff'):
                adds.append(self.tr('map layers'))
            item = QTreeWidgetItem([project['title'], ', '.join(adds)])
            item.setData(0, _INDEX_ROLE, index)
            item.setToolTip(0, project['name'])
            self.tree.addTopLevelItem(item)
        if self._projects:
            self.status_label.setText('')
        else:
            self.status_label.setText(self.tr('None of your projects has a point cloud or map layers yet.'))

    def accept(self):
        chosen = [self._projects[item.data(0, _INDEX_ROLE)] for item in self.tree.selectedItems()]
        if not chosen:
            QMessageBox.warning(self, BAR_TITLE, self.tr('Choose a project first.'))
            return
        server, key = self.server_box.values()
        plugin_settings.set_server_url(server)
        plugin_settings.set_api_key(key)
        client = ApiClient(server, key, transport=QgisBlockingTransport())
        task = QgsTask.fromFunction('360ForYou: add projects to the map', _read_sources, client, chosen,
                                    on_finished=_make_on_read(self.iface, server))
        self.registry.track_task(task)
        QgsApplication.taskManager().addTask(task)
        super().accept()


def _read_sources(_task, client, projects):
    """WORKER THREAD. [(project, its clouds, its map layers)], as GET /projects/<name>/clouds and geotiff-settings
    answer."""
    sources = []
    for project in projects:
        clouds = client.project_clouds(project['name']) if project.get('potree') else {}
        map_layers = client.project_map_layers(project['name']) if project.get('geotiff') else {}
        sources.append((project, clouds, map_layers))
    return sources


def _translate(text):
    return QCoreApplication.translate('AddProjectDialog', text)


def _make_on_read(iface, server_url):
    """Completion callback of _read_sources: adds the layers on the main thread; holds no dialog refs."""

    def on_read(exception, sources=None):
        bar = iface.messageBar()
        if exception is not None:
            bar.pushMessage(BAR_TITLE, user_message_for(exception, server_url), Qgis.MessageLevel.Critical, 0)
            return
        for project, clouds, map_layers in sources:
            added, problems = project_layers.add_project(iface.mapCanvas(), server_url, project, clouds, map_layers)
            if added and not problems:
                bar.pushMessage(BAR_TITLE, _translate('Project "%s" added to the map.') % project['title'],
                                Qgis.MessageLevel.Success, 6)
                continue
            if added:
                text = _translate('Project "%s" added to the map, but some layers could not be opened.') % project['title']
            else:
                text = _translate('Project "%s" could not be added to the map.') % project['title']
            widget = bar.createMessage(BAR_TITLE, text)
            details = '\n'.join(problems) or _translate('It has no point cloud or map layer to show.')
            button = QPushButton(_translate('Details'))
            button.clicked.connect(lambda _checked=False, message=details: QMessageBox.warning(
                iface.mainWindow(), BAR_TITLE, message))
            widget.layout().addWidget(button)
            bar.pushWidget(widget, Qgis.MessageLevel.Warning if added else Qgis.MessageLevel.Critical, 0)

    return on_read
