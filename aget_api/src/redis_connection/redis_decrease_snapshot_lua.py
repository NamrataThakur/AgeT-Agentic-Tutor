BUCKET_DECREASE_SNAPSHOT_LUA_SCRIPT = """

    local snapshot_key = KEYS[1]
    local consumed_key = KEYS[2]

    local bucket_id = ARGV[1]
    local difficulty = ARGV[2]
    local turn_count = ARGV[3]
    local topic_id = ARGV[4]

    -- Validate required arguments
    if not bucket_id or bucket_id == ""
        or not difficulty or difficulty == ""
        or not turn_count or turn_count == ""
        or not topic_id or topic_id == "" then
        return -5
    end

    -- Check Duplicate Consumption for the same turn:
    if redis.call("SISMEMBER", consumed_key, turn_count) == 1 then
        return 0
    end

    -- Fetch Bucket JSON From Redis Hash:
    local buckets_json = redis.call("HGET", snapshot_key, "buckets")

    if not buckets_json then
        return -1
    end

    -- Bucket Existing for the Snapshot:
    local buckets = cjson.decode(buckets_json)

    local found = false

    -- Find matching bucket:
    for _, topic_data in ipairs(buckets) do

        if topic_data.topic == topic_id then

            for _, bucket in ipairs(topic_data.buckets) do 

                if bucket["bucket_id"] == bucket_id then
                    
                    if bucket["count"][difficulty] == nil then
                        return -3
                    end

                    local current_bucket_level_count = tonumber(bucket["count"][difficulty])

                    if current_bucket_level_count <= 0 then
                        return -4
                    end

                    -- Decrease the Bucket Level Count:
                    bucket["count"][difficulty] = current_bucket_level_count - 1

                    found = true

                    break

                end

            end

            -- Stop after matching topic
            break

        end

    end

    if not found then
        return -2
    end

    -- Save Updated Bucket into the Snapshot:
    redis.call("HSET",
                snapshot_key,
                "buckets",
                cjson.encode(buckets)
            ) 

    -- Record the turn count into the consumed key:
    redis.call("SADD", consumed_key, turn_count)

    return 1

"""