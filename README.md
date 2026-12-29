# Waytide: Kacheln, Karte und Adressen

Hier liegen die Offline-Daten für die Fahrrad-App Waytide, je Stand ein Release: Kacheln für die Routen (`.rd5`),
Kartenfelder (`.pmtiles`) und Adressen. Die App lädt sie von selbst. Welche Datei wozu gehört, wie groß sie ist und welche
Prüfsumme sie hat, steht in `katalog.json` am Release; ältere Stände haben stattdessen ein Manifest.

*Offline data for the Waytide bicycle app, one release per data set: routing tiles, map tiles and addresses. The app
downloads them by itself. `katalog.json` in each release lists every file with its size and checksum.*

## Herkunft und Lizenz · Sources and licence

**© OpenStreetMap-Mitwirkende / contributors.** Kacheln, Karten und Adressen sind aus Daten von OpenStreetMap abgeleitet
und stehen unter der [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Mehr dazu:
<https://www.openstreetmap.org/copyright>. *Derived from OpenStreetMap data, made available under the ODbL 1.0.*

**Höhen · Elevation**

* [Sonny's LiDAR Digital Terrain Models](https://sonny.4lima.de/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
  für die Kacheln umgerechnet und zusammengefasst. *Resampled and aggregated for the routing tiles.*
* [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/), wo die Modelle von Sonny nicht hinreichen. Die
  Nennungen der Teilquellen im Wortlaut · *required attribution of the underlying sources:*

```text
* ArcticDEM terrain data DEM(s) were created from DigitalGlobe, Inc., imagery and funded under National Science Foundation awards 1043681, 1559691, and 1542736;
* Australia terrain data © Commonwealth of Australia (Geoscience Australia) 2017;
* Austria terrain data © offene Daten Österreichs – Digitales Geländemodell (DGM) Österreich;
* Canada terrain data contains information licensed under the Open Government Licence – Canada;
* Europe terrain data produced using Copernicus data and information funded by the European Union - EU-DEM layers;
* Global ETOPO1 terrain data U.S. National Oceanic and Atmospheric Administration
* Mexico terrain data source: INEGI, Continental relief, 2016;
* New Zealand terrain data Copyright 2011 Crown copyright (c) Land Information New Zealand and the New Zealand Government (All rights reserved);
* Norway terrain data © Kartverket;
* United Kingdom terrain data © Environment Agency copyright and/or database right 2015. All rights reserved;
* United States 3DEP (formerly NED) and global GMTED2010 and SRTM terrain data courtesy of the U.S. Geological Survey.
```

Welche Höhen in einem Satz stecken, steht am Release. *Each release names the elevation sources it contains.*
