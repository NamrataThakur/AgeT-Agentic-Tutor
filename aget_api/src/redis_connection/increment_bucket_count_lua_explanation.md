# AgeT: Redis Lua Script for Incrementing Interview Bucket Snapshots

## 1. Purpose

This script updates **one interview's Redis bucket snapshot** after a
successful global bucket-regeneration job. The worker invokes it once
for each active interview snapshot.

AgeT maintains: - **Global bucket inventory** in MongoDB, representing
globally available questions. - **Interview bucket snapshots** in Redis,
representing the remaining questions for each interview.

The worker must increment each interview snapshot by the **actual number
of accepted and persisted questions**, not the number requested from the
generation model.


## 2. Redis keys and arguments

The script receives two Redis keys and three arguments.

### KEYS

  -----------------------------------------------------------------------
  Key                                 Meaning
  ----------------------------------- -----------------------------------
  `KEYS[1]` --- `snapshot_key`        Redis Hash containing one
                                      interview's bucket snapshot.

  `KEYS[2]` ---                       Redis Set of regeneration job IDs
  `processed_snapshot_keys`           already applied to this snapshot.
  -----------------------------------------------------------------------

The processed-jobs Set should be unique to each snapshot, for example:

``` python
processed_snapshot_keys = f"{snapshot_key}:processed_regeneration_jobs"
```

This allows the same global regeneration job to update many interviews,
but only once per interview.

### ARGV

  -----------------------------------------------------------------------
  Argument                            Meaning
  ----------------------------------- -----------------------------------
  `ARGV[1]` --- `job_id`              Unique ID of the global
                                      regeneration job.

  `ARGV[2]` --- `topic_id`            Topic whose snapshot data is being
                                      updated.

  `ARGV[3]` --- `added_counts_json`   JSON containing actual accepted
                                      question counts grouped by bucket
                                      and difficulty.
  -----------------------------------------------------------------------

Example payload:

``` json
[
    {
        "bucket_id": "bucket_1",
        "count": {"easy": 5, "medium": 3, "hard": 0}
    },
    {
        "bucket_id": "bucket_2",
        "count": {"easy": 0, "medium": 4, "hard": 2}
    }
]
```

## 3. Detailed explanation

### Step 1: Read keys and arguments

``` lua
local snapshot_key = KEYS[1]
local processed_snapshot_keys = KEYS[2]

local job_id = ARGV[1]
local topic_id = ARGV[2]
local added_counts_json = ARGV[3]
```

`KEYS` contains Redis keys. `ARGV` contains ordinary arguments passed by
the caller. The `2` in the eventual `redis.eval` call tells Redis that
the first two arguments after the script are keys.

### Step 2: Validate required arguments

The script checks that the job ID, topic ID, and additions JSON are
present. If any is missing or empty, it returns `-1`.

### Step 3: Check idempotency

``` lua
if redis.call("SISMEMBER", processed_snapshot_keys, job_id) == 1 then
    return 0
end
```

`SISMEMBER` checks whether this job ID is already in the processed-jobs
Set for this snapshot.

For example, suppose the worker has ten active snapshots. It updates six
and crashes. On retry, those six return `0` and are not incremented
again. The other four can still be updated.

### Step 4: Fetch the snapshot

``` lua
local bucket_json = redis.call("HGET", snapshot_key, "buckets")
```

The snapshot is a Redis Hash, and its `buckets` field contains the
serialized nested topic/bucket structure. If the field is missing, the
script returns `-2`.

### Step 5: Decode the snapshot

``` lua
local ok, buckets = pcall(cjson.decode, bucket_json)
```

`cjson.decode` parses the JSON into a Lua table. `pcall` catches
decoding errors instead of allowing malformed stored JSON to terminate
the script unexpectedly. Invalid JSON or an unexpected top-level type
returns `-3`.

### Step 6: Decode the additions payload

The same protected decoding pattern is used for `added_counts_json`.
Invalid JSON or an unexpected type returns `-4`.

### Step 7: Find the topic

``` lua
for _, item in ipairs(buckets) do
    if item.topic == topic_id then
        topic_data = item
        break
    end
end
```

The outer `buckets` value is a JSON array, so `ipairs` is appropriate.
The script finds the matching topic and verifies that its `buckets`
field is a table. If it cannot find the topic, it returns `-5`.

### Step 8: Find each bucket

For each addition, the script validates `bucket_id` and `count`, then
searches the selected topic's bucket array for the matching bucket.

It does not create missing buckets. A missing bucket or invalid existing
count structure returns `-7`; a malformed addition returns `-6`.

### Step 9: Validate and increment each difficulty

``` lua
for level, count in pairs(addition.count) do
```

`pairs` is required because `addition.count` is a JSON object with
string keys. For every entry:

-   The key must be `easy`, `medium`, or `hard`.
-   The increment must be a non-negative integer.
-   The existing snapshot count must be a non-negative integer.
-   The new count is `current_value + increment_value`.

The corrected condition uses `and`:

``` lua
if level ~= "easy"
    and level ~= "medium"
    and level ~= "hard" then
    return -8
end
```

A key is invalid only if it is different from all three supported
values.

For example:

  Difficulty     Existing count   Added count   Updated count
  ------------ ---------------- ------------- ---------------
  Easy                        3             5               8
  Medium                      4             3               7
  Hard                        2             0               2

Zero is a valid increment and leaves that difficulty unchanged.

### Step 10: Persist the snapshot

All changes so far are in the decoded Lua table in memory. Only after
the validation loops finish does the script serialize the updated table
and write it using `HSET`.

This avoids persisting some bucket increments and then encountering a
validation error in a later addition.

### Step 11: Record the job ID

``` lua
redis.call("SADD", processed_snapshot_keys, job_id)
```

After writing the snapshot, the script records the job ID in the
snapshot's processed-jobs Set. It then returns `1`.

Redis executes the Lua script atomically, so other Redis commands cannot
interleave with this script's read-modify-write sequence.

## 4. Return codes

  ------------------------------------------------------------------------
                          Code Meaning               Suggested handling
  ---------------------------- --------------------- ---------------------
                           `1` Snapshot incremented  Continue to next
                               successfully          snapshot.

                           `0` Job already applied   Treat as successful
                               to this snapshot      skip.

                          `-1` Required argument     Fail and inspect
                               missing or invalid    caller.

                          `-2` Snapshot or `buckets` Remove stale registry
                               field missing         entry if appropriate.

                          `-3` Invalid snapshot JSON Investigate stored
                                                     snapshot.

                          `-4` Invalid additions     Investigate worker
                               JSON                  payload.

                          `-5` Topic missing from    Investigate
                               snapshot              topic/snapshot
                                                     consistency.

                          `-6` Invalid addition      Inspect regeneration
                               structure             output.

                          `-7` Bucket missing or     Investigate bucket
                               invalid bucket count  consistency.
                               structure             

                          `-8` Unsupported           Inspect payload
                               difficulty key        schema.

                          `-9` Invalid existing or   Investigate inventory
                               increment count       data.
  ------------------------------------------------------------------------

## 5. Calling the script from RedisService

``` python
async def increment_bucket_snapshot(
    self,
    snapshot_key: str,
    job_id: str,
    topic_id: str,
    actual_added_counts: list[dict]
) -> int:

    processed_snapshot_keys = (
        f"{snapshot_key}:processed_regeneration_jobs"
    )

    result = await self.redis.eval(
        BUCKET_INCREASE_SNAPSHOT_LUA_SCRIPT,
        2,
        snapshot_key,
        processed_snapshot_keys,
        job_id,
        topic_id,
        json.dumps(actual_added_counts)
    )

    return int(result)
```

The `2` specifies that the first two arguments after the script are
Redis keys. The remaining arguments become `ARGV`.

