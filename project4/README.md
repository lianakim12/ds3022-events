# Building Access Events Pipeline

**Author:** Liana Kim
**DS 3022 Data Project 4, Fall 2026**

## How to run

```bash
# 1. Set up the environment
cd ds3022-events # enter cloned repository
python3 -m venv .venv # create virtual environment - use if macOS/Linux
python -m venv .venv # create virtual environment - use if Windows (Powershell)
source .venv/bin/activate # activate virtual environment - use if macOS/Linux
.venv\Scripts\Activate.ps1 # activate virtual environment - use if Windows (Powershell)
pip install -r requirements.txt # install required packages
cd project4 # switch into project4 folder

# 2. Start the pipeline
moto_server -p 9324 # Terminal 1: local AWS emulator (keep running)
python kit/stack.py create # Terminal 4: create the stack
python kit/local_lambda.py # Terminal 2: local Lambda service (keep running)
chalice local --stage local --port 8000 # Terminal 3: local web server (keep running)

# 3. Upload files (Terminal 4)
python kit/doors.py normal # upload 5 files of recent events (last hour)

# 4. Check and tests (Terminal 4)
python kit/check_project.py # check the pipeline and run pytest
pytest -q # run pytest only (no pipeline needed; optional)
```

## Architecture

_(replace: a diagram (an image in docs/ or a text diagram) of reader files → bucket → trigger → `on_file` → your table(s) → routes, plus the error path (retries, dead-letter queue, redrive). Use your own names.)_

![Architecture](docs/diagram.png)

## Data model

| Pattern | Table | Partition key | Sort key | Operation |
|---|---|---|---|---|
| P1 building + day | access | building_code | access_time+event_id | Query: retrieve rows with building 
  B and day D with ScanIndexForward=True to maintain chronological order |
| P2 user, newest first | access | user_identity | access_time+event_id | Query: retrieve rows with user U with 
  ScanIndexForward=False and Limit=N to select N newest accesses |
| P3 one event | access | event_id | event_id | GetItem: retrieve the single event by id |

## Design decisions

Answer each in 2-4 sentences, in your own words, with your own numbers.

1. **Keys.** _(replace: why these keys answer P1, P2 and P3 without a Scan. What does a write cost (how many items per event), and why is that worth it? Why was the starting key (event_key + access_time) not enough?)_
2. **Hot partitions.** _(replace: which partition gets the most writes at 08:30 on a Monday? What would you change if the university had 100 times more readers?)_
3. **Idempotency.** _(replace: what makes two events "the same"? What happens, item by item, on a re-uploaded file, a reader retry and an event repeated inside one file?)_
4. **Data errors vs infrastructure errors.** _(replace: which problems you record and return, which you let raise, and why. Give one example of each from your chaos round.)_
5. **Time.** _(replace: why you store UTC, what happens to an event at 00:30+01:00, and how late events (card C6) end up on the right day.)_
6. **Cost and limits.** _(replace: at 1 million events a day in files of 50 events, about how many Lambda invocations a month, and what they cost (use the AWS pricing page; cite it). How many DynamoDB writes does your design make, and what do they cost on demand? When would you stop using Lambda for this?)_

## Chaos round

| Card | Prediction | What I did | Numbers before → after | Explanation |
|---|---|---|---|---|
| C1 Same file twice | Counts do not change; files rows do not change | doors.py normal --files 1, then again uploads/… | D04 on 2026-12-92: 11 -> 11; /files rows 11 -> 11 | If an item with the same key already exists, then the second upload replaces that item. |
| C4 Broken config, DLQ, redrive | After 3 failed attempts, events wait in DLQ | Changed “access” to “acess” in config.json stage local, then doors.py normal --files 2 | /files rows 11 -> 13 | Events went to DLQ after 3 failed attempts since there was a bug; after the bug was fixed, the 2 files were successfully uploaded. |
| C3 Bad and broken files | Bad files give status:partial while broken files give status:rejected | python kit\doors.py bad ; python kit\doors.py broken | 'status': 'partial', 'valid': 10, 'rejected': 6 ; 'status': 'rejected' | For bad files, 10 valid items passed but 6 invalid items were rejected, resulting in status:partial. For broken files, the entire file is rejected because it has invalid JSON. Reuploading does not work since the file itself cannot be interpreted. |

![Lambda terminal during card C4](docs/C4.png)

## API

_(replace: one example call and a shortened response for each of the five routes, taken from your own running API.)_

## Tests

Run tests by running pytest -q in the terminal. There are 14 tests in total:
- Happy path: a valid file is ingested and the building route returns its events in time order. 
- Idempotency: re-uploading a file, or duplicate events within a file, doesn't create duplicates.
- User route: returns the newest events first with the limit parameter.
- Event route: returns normalized UTC time; unknown event id gives an error (404).
- After-hours route: returns only granted events outside normal hours.
- Broken input: a file with invalid JSON is rejected without crashing.
- Missing date: a missing date query parameter gives an error (400).
- R1: rejects the event if it is not an object, or if any required field is absent, null, or an empty string.
- R2: rejects an unknown building code.
- R3: rejects a door number that is not between 10 and 69.
- R4: rejects an invalid user identity.
- R5: rejects an access time that is not ISO 8601 with a time zone.
- R5: also rejects an access time that is in the future.
- R6: rejects a result that is not "granted" or "denied".

To prove that a test can fail, the R3 check was commented out in validate.py. An event with building_door_id : 7 was then accepted instead of rejected, so running the tests resulted in 1 failing and the other 13 passing. After restoring the check, all 14 tests passed again.

![check_project.py output](docs/check.png)

## Reflection

From completing this project, I learned about event-driven and serverless systems and how AWS only runs the function when there is an event trigger. The developer pays per run and pays nothing when nothing happens. Once files are uploaded to the bucket, Lambda is triggered. It checks the events and uploads valid ones into the DynamoDB database, which stores data based on partition and sort keys. I also learned about dead-letter queues and how they store failed messages so that they are not lost. A redrive sends the events back to be processed again after the bug is fixed. In comparison, batch-driven systems run and collect data in specified intervals. This is best for collecting large snapshots of data. Streaming systems are always running and collect data as soon as they arrive. This is best for data that need continuous and instant processing, although there is a higher cost. Event-driven systems are best for data with irregular uploads.

## Acknowledgements

Professor Pons helped answer any questions I had during our DS 3022 class. He also provided guide documents to walk students through each step in the project. A comprehensive framework for this project was provided as class material, and my role was to make and understand design decisions, as well as to run chaos runs and checks to ensure the pipeline worked as intended. I used AI assistance to gain a better understanding of the tests and kit/ scripts that were provided. I reviewed the clarifications and made sure they aligned with the information provided from the guide documents as well as the terminal outputs.