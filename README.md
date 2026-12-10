# island-ferry-tracker

Shows the next Toronto Island ferries from the City's schedule, in Toronto time: https://island-ferry-tracker.pages.dev

## How it works

1. Every night at midnight UTC, the [Download and Push File](.github/workflows/generate-schedule-json.yml) workflow downloads the City's [ferry routes and schedules page](https://www.toronto.ca/explore-enjoy/toronto-island-ferries/ferry-routes-schedules/) and turns it into [`output/schedule.json`](output/schedule.json).
2. If the schedule changed, the workflow opens or updates a single "Update schedule.json" pull request from the `update-schedules-json` branch, assigned to the repo owner with a review request, so GitHub sends a notification.
3. Merging that pull request updates the site. Cloudflare Pages runs [`build.sh`](build.sh), which copies `output/schedule.json` to `website/data/`, and serves the static page in [`website/`](website/).

The site lists the remaining departures for today, then tomorrow's departures up to the current time of day, using whichever schedule applies on each day.

## Running the schedule generator locally

```bash
cd src/json-schedule-generator
pipenv install --dev
pipenv run python -m grpc_tools.protoc -I. --python_out=. models/proto/schedules.proto
pipenv run python json_schedule_generator.py
```

This writes `output/schedule.json`.

Run the tests against the saved copy of the schedule page with:

```bash
pipenv run python -m unittest discover -s tests -t .
```

`schedules_pb2.py` is generated from `models/proto/schedules.proto` and is not checked in.

## Checks on pull requests

The [Check schedule generator](.github/workflows/check-generator.yml) workflow runs `black --check` and the tests on every pull request, so parser changes and Dependabot updates are checked before merge.

## Running the site locally

```bash
./build.sh
cd website
python3 -m http.server
```

Then open http://localhost:8000.
