# -*- coding: utf-8 -*-
"""Where QGIS finds a project's point cloud and map layers, read off the answers of the API: GET /projects,
/projects/<name>/clouds and /projects/<name>/geotiff-settings. QGIS streams them from these addresses itself.

Pure Python standard library — no qgis/PyQt imports (unit-testable anywhere)."""
from urllib.parse import quote

PRIVATE = 2  # privacy_mode of a project that only its owners and invited users may open

# What the server tiles the map layers of a project without a coordinate system in: the cloud's own numbers read as
# EPSG:3857. The cloud read the same way lines up with them, as on the project's map on the site.
STAND_IN_CRS = 'EPSG:3857'


def has_map_data(project):
    """Whether a project of GET /projects is ready and has a point cloud or map layers. One still processing comes
    with its name and status alone."""
    return project.get('status') == 100 and bool(project.get('potree') or project.get('geotiff'))


def project_crs(project):
    """The coordinate system of the project's clouds, as QgsCoordinateReferenceSystem takes it."""
    if project.get('epsg'):
        return 'EPSG:%d' % project['epsg']
    if project.get('proj4'):
        return 'PROJ:' + project['proj4']
    return STAND_IN_CRS


def files_url(server_url, project):
    """Where QGIS reads the files of `project`: a private one through the API, with the key the plugin adds to these
    requests (project_layers.add_api_key); any other at the site's addresses, so that a saved QGIS project opens
    without a key too."""
    if project.get('privacy_mode') == PRIVATE:
        return '%s/api/v1/projects/%s' % (server_url, project['name'])
    return '%s/projects/%s' % (server_url, project['name'])


def cloud_sources(files, clouds):
    """(layer name, address, QGIS provider) of each cloud to add: the merged cloud when there is one, which the
    viewer shows instead of the others, else every cloud. `files` is the files_url of the project."""
    merged = clouds.get('merged') or []
    if merged and merged[0].get('ept'):
        return [('Point cloud', files + '/potree/_merged/ept.json', 'ept')]
    if merged and merged[0].get('copc_file'):
        return [('Point cloud', files + '/potree/_merged/merged.copc.laz', 'copc')]
    return [(cloud['name'], files + '/potree/' + quote(cloud['name']) + '/ept.json', 'ept')
            for cloud in clouds.get('clouds') or []]


def wmts_source(files, layer):
    """The data source parameters of a QGIS WMTS layer for a layer of GET /projects/<name>/geotiff-settings, or None
    when its zoom levels are unknown. The server's WMTS service puts a layer in the tile matrix set
    WebMercatorQuad-<its last zoom level>."""
    max_zoom = (layer.get('zoom') or '').partition('-')[2]
    if not max_zoom.isdigit():
        return None
    return {
        'crs': 'EPSG:3857',
        'format': 'image/' + layer['tile_format'],
        'layers': layer['dir_name'],
        'styles': 'default',
        'tileMatrixSet': 'WebMercatorQuad-' + max_zoom,
        'url': files + '/wmts/1.0.0/WMTSCapabilities.xml',
    }
