# Explanation of the Redis Lua Decrement Script

## 1. Purpose

The `redis_decrease_snapshot_lua` Lua script atomically decreases the
available question count for a particular bucket and difficulty in an
interview's Redis bucket snapshot.

It also prevents the same interview turn from decrementing the count
more than once. This is important when a workflow operation is retried.

The script performs the read, validation, decrement, snapshot update,
and duplicate-turn registration inside one Redis Lua execution.

## 2. Redis data structure

The script works with two Redis keys:
    
  -----------------------------------------------------------------------
  Key                     Redis type              Purpose
  ----------------------- ----------------------- -----------------------
  `snapshot_key`          Hash                    Stores the interview's
                                                  bucket snapshot. The
                                                  `buckets` field
                                                  contains a
                                                  JSON-serialized list of
                                                  buckets.

  `consumed_key`          Set                     Stores turn IDs that
                                                  have already consumed a
                                                  question.
  -----------------------------------------------------------------------

An example `buckets` field:

``` json
[
  {
    "bucket_id": "bucket_1",
    "bucket_name": "Python fundamentals",
    "count": {
      "easy": 3,
      "medium": 4,
      "hard": 2
    }
  },
  {
    "bucket_id": "bucket_2",
    "bucket_name": "Data structures",
    "count": {
      "easy": 5,
      "medium": 2,
      "hard": 1
    }
  }
]
```

The `consumed_key` is a Redis Set. For example, it might contain:

``` text
1
2
3
4
```

Each value represents a turn whose question consumption has already been
applied.

## 3. Inputs passed to the script

The script receives two Redis keys and three arguments.

### Keys

-   `KEYS[1]`: the bucket snapshot Hash key.
-   `KEYS[2]`: the consumed-turns Set key.

### Arguments

-   `ARGV[1]`: the bucket ID whose count should decrease.
-   `ARGV[2]`: the difficulty (`easy`, `medium`, or `hard`).
-   `ARGV[3]`: the stable turn ID used for idempotency.

For example:

``` python
result = await redis.eval(
    lua_script,
    2,
    snapshot_key,
    consumed_key,
    bucket_id,
    difficulty,
    turn_id,
)
```

The `2` indicates that two Redis keys are passed to the script.

## 4. Script execution, step by step

### Step 1: Read the inputs

The script assigns the supplied keys and arguments to local variables:

``` lua
local snapshot_key = KEYS[1]
local consumed_key = KEYS[2]

local bucket_id = ARGV[1]
local difficulty = ARGV[2]
local turn_count = ARGV[3]
```

This makes the rest of the script easier to read.

### Step 2: Validate required arguments

``` lua
if not bucket_id or bucket_id == ""
    or not difficulty or difficulty == ""
    or not turn_count or turn_count == "" then
    return -6
end
```

The script checks that all three arguments are present and non-empty.

If any required argument is missing, it returns `-6` without changing
Redis data.

### Step 3: Check whether the turn was already processed

``` lua
if redis.call("SISMEMBER", consumed_key, turn_id) == 1 then
    return 0
end
```

`SISMEMBER` checks whether the supplied turn ID is already in the
consumed-turns Set.

-   `1` means the turn ID exists, so the script returns `0`.
-   `0` means it has not been recorded, so execution continues.

This is the idempotency check. If the same operation is retried, it will
not decrement the count a second time.

### Step 4: Read the bucket snapshot

``` lua
local raw_buckets = redis.call("HGET", snapshot_key, "buckets")

if not raw_buckets then
    return -1
end
```

The script reads the `buckets` field from the snapshot Hash.

If the field does not exist, it returns `-1`.

### Step 5: Decode the JSON

``` lua
local ok, buckets = pcall(cjson.decode, raw_buckets)

if not ok or type(buckets) ~= "table" then
    return -2
end
```

The bucket list is stored as JSON, so Lua must decode it before
accessing individual buckets.

`pcall` protects the script from stopping with an unhandled Lua error if
the JSON is malformed.

If decoding fails, or the decoded value is not a Lua table, the script
returns `-2`.

### Step 6: Validate the difficulty

``` lua
local valid_difficulties = {
    easy = true,
    medium = true,
    hard = true
}

if not valid_difficulties[difficulty] then
    return -4
end
```

Only the three supported difficulty values are accepted.

An unsupported difficulty returns `-4`.

### Step 7: Find the requested bucket

``` lua
local target_bucket = nil

for _, bucket in ipairs(buckets) do
    if bucket.bucket_id == bucket_id then
        target_bucket = bucket
        break
    end
end

if not target_bucket then
    return -3
end
```

`ipairs` iterates through the bucket list in sequence.

The script compares each bucket's `bucket_id` with the requested ID.
When it finds a match, it stores that bucket in `target_bucket` and
stops searching.

If no matching bucket exists, it returns `-3`.

### Step 8: Validate the count

``` lua
if type(target_bucket.count) ~= "table" then
    return -5
end

local current_count = tonumber(target_bucket.count[difficulty])

if not current_count or current_count <= 0
    or current_count ~= math.floor(current_count) then
    return -5
end
```

The script first checks that the bucket has a `count` table.

It then reads the count for the requested difficulty and converts it to
a number.

The count must:

-   Exist and be numeric.
-   Be greater than zero.
-   Be an integer.

If any condition fails, the script returns `-5`. This prevents the count
from becoming negative and rejects invalid count values.

### Step 9: Decrement the count

``` lua
target_bucket.count[difficulty] = current_count - 1
```

Once all validations pass, the selected difficulty count is decreased by
one.

For example, if the `medium` count was `4`, it becomes `3`.

### Step 10: Save the updated bucket list

``` lua
redis.call(
    "HSET",
    snapshot_key,
    "buckets",
    cjson.encode(buckets)
)
```

The modified Lua table is encoded back into JSON.

`HSET` replaces the existing `buckets` field with the updated JSON
value.

Other fields in the Redis Hash are left unchanged.

### Step 11: Record the consumed turn

``` lua
redis.call("SADD", consumed_key, turn_id)

return 1
```

After successfully updating the snapshot, the script adds the turn ID to
the consumed-turns Set.

It then returns `1`, indicating that the decrement succeeded.

Recording the turn after validation and the snapshot update ensures that
invalid operations are not marked as consumed.

## 5. Return codes

The Python service can interpret the returned integer:

    Return code Meaning
  ------------- -----------------------------------------------------
            `1` Count successfully decremented.
            `0` Turn was already processed; no decrement performed.
           `-1` Bucket snapshot does not exist.
           `-2` Bucket snapshot JSON is invalid.
           `-3` Requested bucket was not found.
           `-4` Difficulty is invalid.
           `-5` Count is missing, invalid, or zero.
           `-6` Required arguments are missing or invalid.

## 6. Why use Lua instead of a Python read-modify-write operation?

Consider two concurrent operations that both need to decrement the same
bucket count.

Suppose the current count is `5`.

With a separate Python read-modify-write sequence:

1.  Operation A reads `5`.
2.  Operation B reads `5`.
3.  Operation A writes `4`.
4.  Operation B writes `4`.

Two questions were consumed, but the stored count decreased only once.

This is a lost-update problem.

With the Lua script, Redis executes each script atomically relative to
other Redis commands:

1.  Operation A reads and changes `5` to `4`.
2.  Operation B then reads `4` and changes it to `3`.

The final count is correct.

The duplicate-turn check and decrement are also part of the same script
execution. This prevents concurrent retries of the same turn from
decrementing twice.

## 7. Important implementation considerations

### Stable turn IDs

The `turn_count` must be stable across retries and unique for each
question-consumption operation within an interview.

If one question is consumed per turn, a monotonically increasing turn
count can be used, provided it is not reset or reused within that
interview.

### Consumed-turn Set lifecycle

The consumed-turns Set should remain available for the lifetime of the
interview. If it is deleted or expires while the interview is active, an
old retry could decrement the count again.

Delete it when the interview is permanently completed or abandoned.

### Atomicity boundary

Redis executes the Lua script atomically on the Redis instance. Other
Redis commands cannot interleave with the script while it is executing.

This protects the snapshot update from concurrent Redis operations. It
does not create a transaction across Redis and MongoDB, and it does not
by itself handle background-worker recovery.

### Validation before mutation

The script validates the required arguments, snapshot, bucket,
difficulty, and count before changing the stored snapshot.

This keeps expected validation failures from leaving a partially updated
bucket count.

## 8. Overall flow in AgeT

The decrement operation belongs in the bucket inventory update path
after a question has been consumed.

A typical flow is:

1.  The Qs Agent selects a question from the interview's available
    question bank.
2.  The interview processes the user's answer through the Evaluation
    Agent or Explanation Agent.
3.  The Memory Update path identifies the question's `bucket_id`,
    difficulty, and stable `turn_id`.
4.  `RedisService.decrement_bucket_count()` executes the Lua script.
5.  The script atomically updates the interview's Redis bucket snapshot
    and records the consumed turn.
6.  The bucket health check can then evaluate the updated snapshot.

The global question bank and global bucket inventory are not decremented
by this operation. It updates only the individual interview's Redis
snapshot.
