# -*- coding: utf-8 -*-
from uploader_360foryou import project_sources as ps

SERVER = 'https://example.com'
FILES = 'https://example.com/projects/Ab12Cd34'


def test_only_ready_projects_with_a_cloud_or_map_layers_are_offered():
    assert ps.has_map_data({'status': 100, 'potree': True, 'geotiff': False})
    assert ps.has_map_data({'status': 100, 'potree': False, 'geotiff': True})
    assert not ps.has_map_data({'status': 100, 'potree': False, 'geotiff': False})
    assert not ps.has_map_data({'name': 'Ab12Cd34', 'status': 40})  # processing: name and status alone


def test_project_crs():
    assert ps.project_crs({'epsg': 25832, 'proj4': ''}) == 'EPSG:25832'
    assert ps.project_crs({'epsg': None, 'proj4': '+proj=tmerc +lat_0=0'}) == 'PROJ:+proj=tmerc +lat_0=0'
    assert ps.project_crs({'epsg': None, 'proj4': ''}) == ps.STAND_IN_CRS


def test_a_private_project_is_read_through_the_api_any_other_at_the_sites_addresses():
    assert ps.files_url(SERVER, {'name': 'Ab12Cd34', 'privacy_mode': ps.PRIVATE}) == 'https://example.com/api/v1/projects/Ab12Cd34'
    assert ps.files_url(SERVER, {'name': 'Ab12Cd34', 'privacy_mode': 1}) == FILES
    assert ps.files_url(SERVER, {'name': 'Ab12Cd34', 'privacy_mode': 0}) == FILES


def test_the_merged_cloud_stands_for_all_clouds():
    clouds = {'clouds': [{'name': 'scan 1'}, {'name': 'scan 2'}],
              'merged': [{'name': '_merged', 'ept': True, 'copc_file': False}]}
    assert ps.cloud_sources(FILES, clouds) == [('Point cloud', FILES + '/potree/_merged/ept.json', 'ept')]


def test_a_merged_copc_file_is_opened_as_copc():
    clouds = {'clouds': [], 'merged': [{'name': '_merged', 'ept': False, 'copc_file': True}]}
    assert ps.cloud_sources(FILES, clouds) == [('Point cloud', FILES + '/potree/_merged/merged.copc.laz', 'copc')]


def test_without_a_merged_cloud_every_cloud_is_added_with_its_name_quoted():
    clouds = {'clouds': [{'name': 'Waw 21-1'}, {'name': 'Waw 21-2'}], 'merged': []}
    assert ps.cloud_sources(FILES, clouds) == [
        ('Waw 21-1', FILES + '/potree/Waw%2021-1/ept.json', 'ept'),
        ('Waw 21-2', FILES + '/potree/Waw%2021-2/ept.json', 'ept')]


def test_a_merged_folder_without_a_cloud_in_it_is_passed_over():
    clouds = {'clouds': [{'name': 'scan'}], 'merged': [{'name': '_merged', 'ept': False, 'copc_file': False}]}
    assert [url for _, url, _ in ps.cloud_sources(FILES, clouds)] == [FILES + '/potree/scan/ept.json']


def test_wmts_source():
    layer = {'dir_name': 'xray', 'name': 'xray', 'tile_format': 'webp', 'zoom': '12-20'}
    assert ps.wmts_source(FILES, layer) == {
        'crs': 'EPSG:3857',
        'format': 'image/webp',
        'layers': 'xray',
        'styles': 'default',
        'tileMatrixSet': 'WebMercatorQuad-20',
        'url': FILES + '/wmts/1.0.0/WMTSCapabilities.xml',
    }


def test_a_layer_without_zoom_levels_has_no_wmts_source():
    for zoom in ('-', '12-', ''):
        assert ps.wmts_source(FILES, {'dir_name': 'x', 'tile_format': 'webp', 'zoom': zoom}) is None
