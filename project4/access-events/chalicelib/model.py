"""Your key design: how one event becomes DynamoDB item(s), and the keys each route queries.

The three access patterns (BRIEF.md) must each be answered by a Query or a GetItem,
never a Scan:
  P1  every access to building B on UTC day D, oldest first
  P2  the latest N accesses of user U, newest first
  P3  one event by its event_id

Write your design here first (it becomes "Data model" in your README):
  This design will have one table, called access, with one item for each question. For P1, the partition key 
  will be building_code and the sort key will be access_time+event_id. The query will retrieve rows with building 
  B and day D with ScanIndexForward=True to maintain chronological order. For P2, the partition key will be 
  user_identity and the sort key will be access_time+event_id. The query will retrieve rows with user U with 
  ScanIndexForward=False and Limit=N to select N newest accesses. For P3, the partition key will be event_id and 
  the sort key will be event_id. The getitem will retrieve the single event by id.
"""
FIELDS = ["event_id", "building_code", "building_door_id", "user_identity", "access_time", "result"]


def items_for(event):
    """Return three DynamoDB items for one valid event."""

    event_id = event["event_id"]
    building_code = event["building_code"]
    building_door_id = event["building_door_id"]
    user_identity = event["user_identity"]
    access_time = event["access_time"]
    result = event["result"]

    # P1: Building access
    p1 = {
        "PK": f"BUILDING#{building_code}",
        "SK": f"ACCESS#{access_time}#{event_id}",
        "event_id": event_id,
        "building_code": building_code,
        "building_door_id": building_door_id,
        "user_identity": user_identity,
        "access_time": access_time,
        "result": result
    }

    # P2: User access
    p2 = {
        "PK": f"USER#{user_identity}",
        "SK": f"ACCESS#{access_time}#{event_id}",
        "event_id": event_id,
        "building_code": building_code,
        "building_door_id": building_door_id,
        "user_identity": user_identity,
        "access_time": access_time,
        "result": result
    }

    # P3: Event lookup
    p3 = {
        "PK": f"EVENT#{event_id}",
        "SK": f"EVENT#{event_id}",
        "event_id": event_id,
        "building_code": building_code,
        "building_door_id": building_door_id,
        "user_identity": user_identity,
        "access_time": access_time,
        "result": result
    }

    return [p1, p2, p3]


def public(item):
    """The event as the API returns it: the six FIELDS only, without your key attributes."""
    return {f: item[f] for f in FIELDS if f in item}
