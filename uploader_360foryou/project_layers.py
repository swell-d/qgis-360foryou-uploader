# -*- coding: utf-8 -*-
"""Puts a project of the server on the map: its point cloud and map layers in one group named after it, streamed
from the server by address (EPT/COPC and WMTS), nothing downloaded first. add_project runs on the main thread only."""
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsDataSourceUri,
    QgsPointCloudLayer,
    QgsProject,
    QgsRasterLayer,
)
from qgis.PyQt.QtCore import QUrl

from . import plugin_settings, project_sources


def add_api_key(request):
    """QGIS's own request for a file of a private project, through the API, gets the saved key: the layers keep a bare
    address, so the key never goes into a saved QGIS project. A request with a key of its own keeps it ("Test
    connection" tries the one typed in). Set with QgsNetworkAccessManager.setRequestPreprocessor: runs on any thread."""
    url = request.url().toString()
    if '/api/v1/projects/' not in url or request.hasRawHeader(b'Authorization'):
        return  # most requests: base maps, other services; checked before the settings are read
    key = plugin_settings.api_key()
    files = QUrl(plugin_settings.server_url() + '/api/v1/projects/').toString()
    if key and url.startswith(files):
        request.setRawHeader(b'Authorization', b'Bearer ' + key.encode('utf-8'))


def add_project(canvas, server_url, project, clouds, map_layers):
    """Adds the group of `project` (a record of GET /projects) and shows it whole on `canvas`. Returns the number of
    layers added and a line for each layer that QGIS could not open."""
    layers, problems = [], []
    crs = QgsCoordinateReferenceSystem(project_sources.project_crs(project))
    files = project_sources.files_url(server_url, project)
    for title, url, provider in project_sources.cloud_sources(files, clouds):
        layer = QgsPointCloudLayer(url, title, provider)
        if not layer.isValid():
            problems.append('%s: %s' % (title, layer.error().summary()))
            continue
        if not layer.crs().isValid():  # an EPT of the server names no coordinate system, a COPC file may
            layer.setCrs(crs)
        layers.append(layer)
    for map_layer in map_layers.get('geotiff') or []:
        params = project_sources.wmts_source(files, map_layer)
        if params is None:
            problems.append('%s: its zoom levels are unknown' % map_layer['name'])
            continue
        uri = QgsDataSourceUri()
        for key, value in params.items():
            uri.setParam(key, value)
        layer = QgsRasterLayer(bytes(uri.encodedUri()).decode('utf-8'), map_layer['name'], 'wms')
        if not layer.isValid():
            problems.append('%s: %s' % (map_layer['name'], layer.error().summary()))
            continue
        layers.append(layer)

    if layers:
        qgis_project = QgsProject.instance()
        group = qgis_project.layerTreeRoot().insertGroup(0, project['title'])
        for layer in layers:  # the cloud first: on top of the map layers
            qgis_project.addMapLayer(layer, False)
            group.addLayer(layer)
        _show_whole(canvas, layers)
    return len(layers), problems


def _show_whole(canvas, layers):
    """Zooms the map to the extents of `layers` taken together."""
    target = canvas.mapSettings().destinationCrs()
    extent = None
    try:
        for layer in layers:
            transform = QgsCoordinateTransform(layer.crs(), target, QgsProject.instance())
            box = transform.transformBoundingBox(layer.extent())
            if extent is None:
                extent = box
            else:
                extent.combineExtentWith(box)
    except QgsCsException:
        return  # the map's coordinate system cannot show this place: the map stays where it is
    canvas.setExtent(extent)
    canvas.refresh()
