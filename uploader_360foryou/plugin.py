# -*- coding: utf-8 -*-
"""Plugin entry object: toolbar buttons, menu entries, the registry that
keeps background tasks / pollers alive between dialogs, and the key for the
layers of private projects."""
import os

from qgis.core import QgsNetworkAccessManager
from qgis.PyQt.QtCore import QCoreApplication

try:  # QAction lives in QtGui on Qt6; the qgis.PyQt shim provides it there on Qt5 too
    from qgis.PyQt.QtGui import QAction, QIcon
except ImportError:
    from qgis.PyQt.QtGui import QIcon
    from qgis.PyQt.QtWidgets import QAction

PLUGIN_DIR = os.path.dirname(__file__)
MENU_TITLE = '&360ForYou Uploader'


class UploaderPlugin:

    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.add_action = None
        self._key_preprocessor = None
        self._tasks = []    # Python refs — QgsTask wrappers must not be GC'd mid-run
        self._pollers = []

    # -- registry protocol used by main_dialog ------------------------------

    def track_task(self, task):
        self._tasks.append(task)

    def register_poller(self, poller):
        self._pollers.append(poller)

    # -- QGIS plugin interface ----------------------------------------------

    def initGui(self):
        icon = QIcon(os.path.join(PLUGIN_DIR, 'icon.png'))
        self.action = QAction(icon, self.tr('Upload to 360ForYou...'),
                              self.iface.mainWindow())
        self.action.setToolTip(self.tr('Upload layers and files to a 360ForYou project'))
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu(MENU_TITLE, self.action)

        add_icon = QIcon(os.path.join(PLUGIN_DIR, 'icon_add.png'))
        self.add_action = QAction(add_icon, self.tr('Add a 360ForYou project to the map...'),
                                  self.iface.mainWindow())
        self.add_action.setToolTip(self.tr('Add the point cloud and map layers of one of your '
                                           '360ForYou projects to the map'))
        self.add_action.triggered.connect(self.run_add)
        self.iface.addToolBarIcon(self.add_action)
        self.iface.addPluginToMenu(MENU_TITLE, self.add_action)

        # Here, not on the button: a saved QGIS project with such layers opens at start-up too
        from .project_layers import add_api_key
        self._key_preprocessor = QgsNetworkAccessManager.setRequestPreprocessor(add_api_key)

    def unload(self):
        if self._key_preprocessor is not None:
            QgsNetworkAccessManager.removeRequestPreprocessor(self._key_preprocessor)
            self._key_preprocessor = None
        for poller in self._pollers:
            try:
                poller.stop()
            except RuntimeError:
                pass  # underlying C++ object already gone
        self._pollers = []
        self._tasks = []
        for action in (self.action, self.add_action):
            if action is not None:
                self.iface.removePluginMenu(MENU_TITLE, action)
                self.iface.removeToolBarIcon(action)
        self.action = None
        self.add_action = None

    def run(self):
        from .main_dialog import UploadDialog
        dialog = UploadDialog(self.iface, self)
        dialog.exec()

    def run_add(self):
        from .add_dialog import AddProjectDialog
        dialog = AddProjectDialog(self.iface, self)
        dialog.exec()

    # ------------------------------------------------------------------------

    def tr(self, message):
        return QCoreApplication.translate('UploaderPlugin', message)
