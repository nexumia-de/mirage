project('mirage',
  version: '1.1.0',
  meson_version: '>= 1.0',
  license: 'AGPL-3.0-or-later',
)

base_id = 'de.nexumia.Mirage'
# Nightly app next to the stable one (phosh-toolkit docs/flatpak-workflow.md).
nightly = get_option('profile') == 'development'
app_id = nightly ? base_id + '.Devel' : base_id

python = import('python').find_installation('python3')
pythondir = python.get_install_dir()

python.install_sources(
  'mirage/__init__.py',
  'mirage/__main__.py',
  'mirage/bottom_bar.py',
  'mirage/cli.py',
  'mirage/coordinates.py',
  'mirage/demo.py',
  'mirage/dialogs.py',
  'mirage/draw_bar.py',
  'mirage/feeder.py',
  'mirage/geoclue_mode.py',
  'mirage/geocoder.py',
  'mirage/gpsd.py',
  'mirage/gpsd_server.py',
  'mirage/gpx.py',
  'mirage/host_setup.py',
  'mirage/main.py',
  'mirage/map_page.py',
  'mirage/map_search.py',
  'mirage/map_view.py',
  'mirage/nmea.py',
  'mirage/nmea_log.py',
  'mirage/places.py',
  'mirage/places_page.py',
  'mirage/playback.py',
  'mirage/playback_bar.py',
  'mirage/preferences.py',
  'mirage/routing.py',
  'mirage/settings.py',
  'mirage/setup_page.py',
  'mirage/simulation.py',
  'mirage/tracks.py',
  'mirage/track_files.py',
  'mirage/tracks_page.py',
  'mirage/window.py',
  preserve_path: true,
)
# Loaded next to the Python files, also from the source tree.
install_data('mirage/style.css', install_dir: pythondir / 'mirage')

conf = configuration_data()
conf.set('PYTHON', python.full_path())
conf.set('PYTHONDIR', get_option('prefix') / pythondir)
configure_file(
  input: 'data/mirage.in',
  output: 'mirage',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x',
)

config = configuration_data()
config.set('APP_ID', app_id)
config.set('BUILD_LABEL', get_option('build_label'))
configure_file(
  input: 'mirage/config.py.in',
  output: 'config.py',
  configuration: config,
  install: true,
  install_dir: pythondir / 'mirage',
)

if nightly
  # The stable files in data/ stay the only source; the nightly app gets
  # its own id and the name "Location Simulator (Nightly)".
  sed = find_program('sed')
  variant = [sed, '-e', 's/' + base_id + '/' + app_id + '/g',
             '-e', 's/^Name=Location Simulator$/Name=Location Simulator (Nightly)/',
             '-e', 's|<name>Location Simulator</name>|<name>Location Simulator (Nightly)</name>|',
             '@INPUT@']
  desktop = configure_file(input: 'data' / base_id + '.desktop',
    output: app_id + '.desktop', command: variant, capture: true)
  metainfo = configure_file(input: 'data' / base_id + '.metainfo.xml',
    output: app_id + '.metainfo.xml', command: variant, capture: true)
else
  desktop = files('data' / base_id + '.desktop')
  metainfo = files('data' / base_id + '.metainfo.xml')
endif
install_data(desktop, install_dir: get_option('datadir') / 'applications')
# DBusActivatable=true: Phosh starts or reaches the app by its id, e.g.
# for the Stop button of the notification.
service = configuration_data()
service.set('APP_ID', app_id)
service.set('BINDIR', get_option('prefix') / get_option('bindir'))
configure_file(
  input: 'data' / base_id + '.service.in',
  output: app_id + '.service',
  configuration: service,
  install: true,
  install_dir: get_option('datadir') / 'dbus-1/services',
)
install_data(metainfo, install_dir: get_option('datadir') / 'metainfo')
install_data('data/icons/hicolor/scalable/apps' / base_id + '.svg',
  install_dir: get_option('datadir') / 'icons/hicolor/scalable/apps',
  rename: app_id + '.svg')
# The start page shows <app id>-symbolic (mirage/window.py).
install_data('data/icons/hicolor/symbolic/apps' / base_id + '-symbolic.svg',
  install_dir: get_option('datadir') / 'icons/hicolor/symbolic/apps',
  rename: app_id + '-symbolic.svg')

desktop_file_validate = find_program('desktop-file-validate', required: false)
if desktop_file_validate.found()
  test('validate-desktop', desktop_file_validate, args: [desktop])
endif
appstreamcli = find_program('appstreamcli', required: false)
if appstreamcli.found()
  test('validate-metainfo', appstreamcli,
    args: ['validate', '--no-net', metainfo])
endif
