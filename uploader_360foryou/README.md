# 360ForYou Uploader

QGIS plugin that uploads data from the current QGIS project to
[360-for-you.com](https://360-for-you.com) (or a self-hosted 360ForYou server)
and creates a shareable viewer project — and puts your projects back on the
QGIS map.

## What it uploads

| QGIS layer / input        | Sent to the server as                                        |
|---------------------------|--------------------------------------------------------------|
| Raster layer              | GeoTIFF — the source file as-is when it is already an RGB(A) Byte GeoTIFF, otherwise a rendered RGBA GeoTIFF (what you see in QGIS) |
| Vector layer              | KML (EPSG:4326), styling exported best-effort — the one vector format the server shows both on the project map and as 3D lines in the point cloud viewer |
| Point cloud layer         | its LAS/LAZ source file, unchanged                           |
| "Additional files" picker | any file type the server accepts (IFC, E57, panoramas, and DXF / Shapefile / GeoPackage / GeoJSON drawings, which become 3D lines in the point cloud viewer) |

Layers without a valid CRS are listed but disabled — the server cannot
position them. Picking the `.shp` of a Shapefile also adds its `.shx`, `.dbf`,
`.prj` and `.cpg` sidecars: a lone `.shp` cannot be read. Uploads are chunked and resumable and run as a background task
in the QGIS task manager (cancelable). When processing finishes, a message bar
notification offers to open the new project in the browser.

## Requirements

- QGIS 3.40 or newer (Qt5 and Qt6 builds supported)
- A 360ForYou account with API access and an API key with scopes
  `projects:read` and `projects:write` — create one under
  **Profile → API keys** (`<server>/profile#api-keys`)

## Usage

1. Click the 360ForYou toolbar button (or *Plugins → 360ForYou Uploader*).
2. Enter the server URL (self-hosted installations only — the default is
   360-for-you.com) and your API key; *Test connection* verifies both.
   The server URL must be https — plain http is accepted only for
   localhost development servers.
3. Check the layers to upload, optionally add files from disk.
4. Set the project title and privacy, press **Upload**.

## Adding a project to the map

The second toolbar button, *Add a 360ForYou project to the map*, lists your
projects that have a point cloud or map layers. Pick one or more and press
**Add to map**: each project becomes a group named after it, holding

- its point cloud — the merged one when the project has it, otherwise every
  cloud — streamed from the server (EPT, or COPC for a merged COPC file), in
  the project's coordinate system;
- its map layers (the GeoTIFF layers of the project) from the project's WMTS
  service.

The map then zooms to the project. Nothing is downloaded first: QGIS reads
what the current view needs, as the web viewer does. A project without a
coordinate system is placed where its own map layers lie, near the zero point
of the world map.

A private project is read through the API: the plugin adds your API key to
these requests of QGIS, so the key is never saved in the QGIS project file.
Such a project file therefore shows the private layers only where the plugin
is installed with a key of the project's owner; the layers of public projects
and of projects accessible via link open anywhere.

**Known issue:** QGIS itself does not draw the points of EPT clouds like ours
yet, because it reads their point count from a field that LAS 1.4 files leave
empty ([QGIS issue #67719](https://github.com/qgis/QGIS/issues/67719)); the
cloud layer is added all the same and shows its points once QGIS is fixed.

## License

GPL-2.0-or-later — see LICENSE.
