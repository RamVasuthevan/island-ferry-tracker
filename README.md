# island-ferry-tracker

Better user interface for the Toronto Island ferry schedule.

## Running the schedule generator locally

```bash
cd src/json-schedule-generator
pipenv install --dev
pipenv run python -m grpc_tools.protoc -I. --python_out=. models/proto/schedules.proto
pipenv run python json_schedule_generator.py
```

Run the tests against the saved copy of the schedule page with:

```bash
pipenv run python -m unittest discover -s tests -t .
```

`schedules_pb2.py` is generated from `models/proto/schedules.proto` and is not checked in.
