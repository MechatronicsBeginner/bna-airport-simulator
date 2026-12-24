# BNA Airport Simulator

A personal airport simulator modelled on Nashville International Airport. It starts with one runway and six gates and grows with demand.

- The plan: [master plan](https://claude.ai/artifact/D4bSp8hcmao2ac7FdGpcvr)
- The technical design: [docs/blueprint.md](docs/blueprint.md)
- For an AI that works here: [AGENTS.md](AGENTS.md), and [how work passes from one AI to another](docs/handoff/README.md)
- Built with [Godot 4.8](https://godotengine.org). Open the folder in Godot to run it, or use a ready version from the Google Drive folder "Airport Simulator".

Private project. Airline names and logos belong to their owners, and parts of the aircraft come from FlightGear under the GPL, so talk about licences before sharing it.

## Where things come from

- Map: Overture Maps Foundation and OpenStreetMap contributors (ODbL)
- Aerial photo: USDA NAIP, December 3, 2021, and ground heights: USGS 3D Elevation Program, both from the U.S. Geological Survey (public domain)
- Tree heights: Meta and World Resources Institute, High Resolution Canopy Height Maps (CC BY 4.0)
- Skies, asphalt, rock and grass close up: Poly Haven (CC0)
- 737-800: our own shape in `tools/hangar`, measured on FlightGear's 737-800YV, whose fan blades it keeps (GPL)
- Vehicles, jet bridges, terminal and bus stations: our own models in `tools/workshop` and `tools/terminal`. Outlines and heights of the buildings come from a public laser scan of 2022
- People: bodies and clothes from [MakeHuman](http://www.makehumancommunity.org) (CC0). The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.
