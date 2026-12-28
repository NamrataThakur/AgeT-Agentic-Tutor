BUCKET_INCREASE_SNAPSHOT_LUA_SCRIPT = """

    local snapshot_key = KEYS[1]
    local proccessed_snapshot_keys = KEYS[2]

    local job_id = ARGV[1]
    local topic_id = ARGV[2]
    local added_counts_json = ARGV[3]

    -- Validate required arguments
    if not job_id or job_id == ""
        or not topic_id or topic_id == ""
        or not added_counts_json or added_counts_json == "" then

        return -1
    end

    -- Idempotency: Dont process for same regeneration job id and snapshot key:
    if redis.call("SISMEMBER", proccessed_snapshot_keys, job_id) == 1 then
        return 0
    end

    -- Fetch Bucket JSON From Redis Hash:
    local bucket_json = redis.call("HGET", snapshot_key, "buckets")

    if not bucket_json then
        return -2
    end

    local ok, buckets = pcall(cjson.decode, bucket_json)

    if not ok or type(buckets) ~= "table" then
        return -3
    end

    -- Decode actual accepted question counts:
    local additions_ok, added_counts = pcall(cjson.decode, added_counts_json)

    if not additions_ok or type(added_counts) ~= "table" then
        return -4
    end

    -- Find the relevant topic:
    local topic_data = nil

    for _, item in ipairs(buckets) do
        if item.topic == topic_id then
            topic_data = item
            break
        end
    end

    if not topic_data or type(topic_data.buckets) ~= "table" then
        return -5
    end

    -- Validate and apply additions in memory:
    for _, addition in ipairs(added_counts) do

        if not addition.bucket_id or type(addition.count) ~= "table" then
            return -6
        end

        local target_bucket = nil

        for _, bucket in ipairs(topic_data.buckets) do

            if bucket.bucket_id == addition.bucket_id then
                target_bucket = bucket
                break
            end
        end

        if not target_bucket or type(target_bucket.count) ~= "table" then
            return -7
        end


        for level, count in pairs(addition.count) do
            if level ~= "easy" and level ~= "medium" and level ~= "hard" then
                return -8
            end

            local increment_value = tonumber(count)
            local current_value = tonumber(target_bucket.count[level])

            if not increment_value or increment_value < 0 or increment_value ~= math.floor(increment_value) 
                or not current_value or current_value < 0 or current_value ~= math.floor(current_value) then
                return -9
            end

            target_bucket.count[level] = current_value + increment_value

        end
    end

    -- Redis is only written after all entries are validated:
    -- Persist updated snapshot:
    redis.call("HSET", 
                snapshot_key,
                "buckets",
                cjson.encode(buckets)
            )


    -- Mark this regeneration as processed for this snapshot:
    redis.call("SADD", proccessed_snapshot_keys, job_id)

    return 1

"""