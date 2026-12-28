## TrekYourWorld Data
This repository is the data aggregator for the TrekYourWorld project. All the treks information is contained under one roof and ingested into the database.

## Actions
If you want to add your organisation information, we are here to help you onboard your information on our platform.
You can reach out at [Email](mailto:labs.neo73@gmail.com)

## Map pins
`data/pins.json` holds the place each trek is named after, or why it has none. After adding treks, run `/find-pins` in Claude Code: it looks up the missing ones in OpenStreetMap and asks you to approve them. The import then sends them to the site.

Coordinates in `data/pins.json` © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).

## License
The project is licensed under [MIT License](/LICENSE)