# Decision records

* [App name Mirage](app-name.md) - Code name Mirage, visible name "Location Simulator".
* [Python and PyGObject](python-pygobject.md) - Same stack as the other apps; shared code from phosh-toolkit.
* [AGPL-3.0 license](license.md) - Same licence and contributor terms as the other apps.
* [Feed GeoClue through its NMEA socket](geoclue-nmea-socket.md) - A socket in /var/lib/mirage that a one-time host setup points GeoClue at; the modem GPS is turned off meanwhile.
* [Switch GeoClue to the socket only while Mirage is open](geoclue-mode-switch.md) - A path unit and a root helper from the setup turn the modem GPS off while the app is open and back on when it quits.
* [Serve gpsd clients on localhost port 2947](gpsd-emulation.md) - Mirage answers like gpsd on the loopback with the stream GeoClue gets, while open and on by default; a taken port is reported.
* [Search places with Nominatim, switchable from the repository](place-search.md) - The public Nominatim server through the toolkit's shared geocoder; data/services.json on main moves or pauses it.
* [Follow roads with the FOSSGIS OSRM server](routing-service.md) - Drawn routes follow roads through routing.openstreetmap.de, only when the user taps Follow Roads.
