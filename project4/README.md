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

![Architecture](docs/diagram.png)

## Data model

| Pattern | Table | Partition key | Sort key | Operation |
|---|---|---|---|---|
| P1 building + day | access | building_code+access_time | access_time+event_id | Query: retrieve rows with building B and day D with ScanIndexForward=True to maintain chronological order |
| P2 user, newest first | access | user_identity | access_time+event_id | Query: retrieve rows with user U with 
  ScanIndexForward=False and Limit=N to select N newest accesses |
| P3 one event | access | event_id | event_id | GetItem: retrieve the single event by id |

## Design decisions

Answer each in 2-4 sentences, in your own words, with your own numbers.

1. **Keys.** The keys can answer P1, P2, and P3 without a scan because each question has its own partition key, and the sort key keeps the items in that partition in order, so DynamoDB reads only the matching items instead of the whole table. A write costs 3 items per event, one for each question. This is worth it because although it is three times the storage and write capacity of a single item, each read only touches the items it needs instead of the whole table. The starting key (event_id + access_time) was not enough because this partition was not tailored to answer each question.

2. **Hot partitions.** The P1 partition gets the most writes at 08:30 on a Monday because every event for that building on that day goes into the same partition, and many people arrive at the same time. If the university had 100 times more readers, the design could be changed to reduce the load on the busy partitions by spreading the partition out. An example of this would be adding the hour as a key.
   
3. **Idempotency.** Two events are "the same" if they have the same primary key. On a re-uploaded file, if an item with this primary key does not exist, it is added to the table, and if it does exist, it is replaced. If the same file is uploaded again, there is only one file with the same name and events. If the reader sends the same events in a new file, there are two files with different names but the event count does not increase. If the same event is repeated inside one file, both copies are valid, but they have the same primary key, so only one item is kept and the event count does not increase.
   
4. **Data errors vs infrastructure errors.** Data errors occur in files or events, such as bad inputs or missing fields. Infrastructure errors occur in systems that handle the files and events. The pipeline records data errors and returns normally. Chaos card C3 shows that an invalid event is counted as rejected with its reason (R1 to R6) and a file that is not valid JSON is logged as rejected. With infrastructure errors, the function raises an exception, so the message is not deleted and is retried. In chaos card C4, after the function failed three times on the same file due to a configuration error, the message waits in the dead-letter queue so that the files are not lost while waiting for the developer makes the fix. After the fix, a redrive sends the message back from the queue to be processed.
   
5. **Time.** Every access_time is stored in UTC, which is the "normalized" time that systems use to align events with different offsets. For example, for an event at 00:30+01:00, this means that it is stored as 23:30 on the previous day in UTC. Without normalizing, the same moment could be filed under different days depending on the offset it arrived with, which is incorrect and problematic.

6. **Cost and limits.** At 1 million events a day in files of 50 events, there are 20,000 files a day, which is about 600,000 Lambda runs a month. Lambda charges $0.20 per million requests, which is about $0.12 a month (source: https://aws.amazon.com/lambda/pricing/). This design writes 3 DynamoDB items per event, so 3 million writes a day, which is about 90 million a month. DynamoDB charges $0.625 per million writes, which is about $56 a month (source: https://aws.amazon.com/dynamodb/pricing/). At this time, Lambda is not expensive while DynamoDB writes are. However, if the files were very large or the number of runs increased, then this pipeline would benefit from switching to a streaming service.

## Chaos round

| Card | Prediction | What I did | Numbers before → after | Explanation |
|---|---|---|---|---|
| C1 Same file twice | Counts do not change; files rows do not change | doors.py normal --files 1, then again uploads/… | D04 on 2026-12-92: 11 -> 11; /files rows 11 -> 11 | If an item with the same key already exists, then the second upload replaces that item. |
| C4 Broken config, DLQ, redrive | After 3 failed attempts, events wait in DLQ | Changed “access” to “acess” in config.json stage local, then doors.py normal --files 2 | /files rows 11 -> 13 | Events went to DLQ after 3 failed attempts since there was a bug; after the bug was fixed, the 2 files were successfully uploaded. |
| C3 Bad and broken files | Bad files give status:partial while broken files give status:rejected | python kit\doors.py bad ; python kit\doors.py broken | 'status': 'partial', 'valid': 10, 'rejected': 6 ; 'status': 'rejected' | For bad files, 10 valid items passed but 6 invalid items were rejected, resulting in status:partial. For broken files, the entire file is rejected because it has invalid JSON. Reuploading does not work since the file itself cannot be interpreted. |

![Lambda terminal during card C4](docs/C4.png)

## API

curl.exe "http://localhost:8000/buildings/D04/access?date=2026-12-02"
Returns all events for a building (here, D04) on one day (here, 2026-12-02), in time order.
{"building_code":"D04","date":"2026-12-02","count":11,"events":[{"event_id":"D04-65-20261202080117-a495","building_code":"D04","building_door_id":"65","user_identity":"kul7d","access_time":"2026-12-02T08:01:17Z","result":"granted"},{"event_id":"D04-65-20261202081026-920d","building_code":"D04","building_door_id":"65","user_identity":"an9ws","access_time":"2026-12-02T08:10:26Z","result":"granted"}, ...]}

curl.exe "http://localhost:8000/buildings/D04/after-hours?date=2026-12-02"
Returns granted entries for a building (here, D04) between 22:00 and 06:00 UTC on one day (here, 2026-12-02).
{"building_code":"D04","date":"2026-12-02","count":0,"events":[]} (no matches)

curl.exe "http://localhost:8000/users/kul7d/access?limit=2"
Returns a specified number (here, 2) of newest events for a user (here, kul7d).
{"user_identity":"kul7d","count":2,"events":[{"event_id":"G07-21-20261202090056-1b41","building_code":"G07","building_door_id":"21","user_identity":"kul7d","access_time":"2026-12-02T09:00:56Z","result":"granted"},{"event_id":"D04-65-20261202080117-a495","building_code":"D04","building_door_id":"65","user_identity":"kul7d","access_time":"2026-12-02T08:01:17Z","result":"granted"}]}

curl.exe "http://localhost:8000/events/D04-65-20261202080117-a495"
Returns one event (here, D04-65-20261202080117-a495)
{"event_id":"D04-65-20261202080117-a495","building_code":"D04","building_door_id":"65","user_identity":"kul7d","access_time":"2026-12-02T08:01:17Z","result":"granted"}
Returns 404 if the event id (here, NOPE) is unknown
{"Code":"NotFoundError","Message":"event NOPE not found"}

curl.exe "http://localhost:8000/files"
Returns uploaded files with their status (ok/partial/rejected)
[{"file_key":"uploads/E05-41/20261203T133552-57ad.json","processed_at":"2026-12-03T13:35:53+00:00","status":"ok","valid":8,"rejected":0,"reasons":[]}, ..., {"file_key":"check/J10-11/f4.json","processed_at":"2026-12-02T10:43:46+00:00","status":"rejected","valid":0,"rejected":1,"reasons":["not JSON: Expecting property name enclosed in double quotes: line 9 column 6 (char 200)"]}, ..., {"file_key":"check/J10-12/f3.json","processed_at":"2026-12-02T10:43:46+00:00","status":"partial","valid":6,"rejected":6,"reasons":["R1 missing user_identity","R2 unknown building","R3 door not 10-69","R4 bad user_identity","R5 access_time in the future","R6 result not granted/denied"]}, ...]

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