import os
import sys
import time
from confluent_kafka.admin import AdminClient, NewTopic, NewPartitions, ConfigResource, ResourceType

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9093")
TOPIC = os.getenv("KAFKA_TOPIC", "volunteer-requests")
PARTITIONS = max(1, int(os.getenv("TOPIC_PARTITIONS", "1")))
RETENTION_MS = str(int(os.getenv("TOPIC_RETENTION_MS", "604800000")))
SEGMENT_MS = str(int(os.getenv("TOPIC_SEGMENT_MS", "15000")))

admin = AdminClient({"bootstrap.servers": BOOTSTRAP, "client.id": "topic-configurator"})

def wait_for_broker():
    last_error = None
    for _ in range(30):
        try:
            admin.list_topics(timeout=5)
            return
        except Exception as exc:
            last_error = exc
            time.sleep(2)
    raise RuntimeError(f"Kafka is unavailable: {last_error}")

def ensure_topic():
    wait_for_broker()
    metadata = admin.list_topics(timeout=10)
    if TOPIC not in metadata.topics or metadata.topics[TOPIC].error is not None:
        futures = admin.create_topics([
            NewTopic(
                TOPIC,
                num_partitions=PARTITIONS,
                replication_factor=1,
                config={"retention.ms": RETENTION_MS, "segment.ms": SEGMENT_MS, "cleanup.policy": "delete"}
            )
        ])
        for name, future in futures.items():
            try:
                future.result()
                print(f"Created topic {name}: partitions={PARTITIONS}, retention.ms={RETENTION_MS}")
            except Exception as exc:
                if "TopicExists" not in str(exc):
                    raise
    else:
        current = len(metadata.topics[TOPIC].partitions)
        if PARTITIONS > current:
            future = admin.create_partitions([NewPartitions(TOPIC, PARTITIONS)])[TOPIC]
            future.result()
            print(f"Increased {TOPIC} partitions: {current} -> {PARTITIONS}")
        elif PARTITIONS < current:
            print(f"WARNING: requested {PARTITIONS} partitions, but {TOPIC} already has {current}. Kafka cannot reduce partition count; keeping {current}.")
        else:
            print(f"Topic {TOPIC} already has {current} partitions.")

    # Apply the topic-level retention setting from .env on every run.
    resource = ConfigResource(
        ResourceType.TOPIC,
        TOPIC,
        set_config={"retention.ms": RETENTION_MS, "segment.ms": SEGMENT_MS, "cleanup.policy": "delete"}
    )
    future = admin.alter_configs([resource])[resource]
    future.result()
    print(f"Applied topic config: retention.ms={RETENTION_MS}, cleanup.policy=delete")

if __name__ == "__main__":
    try:
        ensure_topic()
    except Exception as exc:
        print(f"Topic configuration failed: {exc}", file=sys.stderr)
        raise
