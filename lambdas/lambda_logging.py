import json
import boto3
import os
import time

logs = boto3.client("logs")

# Use provided log group name, or default to the function's log group
LOG_GROUP_NAME = os.environ.get(
    "LOG_GROUP_NAME",
    f"/aws/lambda/{os.environ.get('AWS_LAMBDA_FUNCTION_NAME', '')}"
)

def find_previous_size(object_name):
    """
    For delete events, S3 does not provide object size.
    We must search CloudWatch Logs for the last create event of the same object.
    """
    response = logs.filter_log_events(
        logGroupName=LOG_GROUP_NAME,
        filterPattern=f'"{object_name}" "size_delta"',
        limit=20  # reduce cost
    )

    # Look for a positive size_delta (create event)
    for event in reversed(response.get("events", [])):
        msg = event["message"]
        try:
            data = json.loads(msg)
            if data.get("object_name") == object_name and data.get("size_delta", 0) > 0:
                return data["size_delta"]
        except:
            continue

    print(f"⚠ Cannot find previous create log for object={object_name}")
    return 0


def lambda_handler(event, context):

    for record in event["Records"]:
        # SQS layer
        body = json.loads(record["body"])
        # SNS layer
        sns_msg = json.loads(body["Message"])
        # S3 event layer
        s3_event = sns_msg["Records"][0]

        event_name = s3_event["eventName"]
        bucket = s3_event["s3"]["bucket"]["name"]
        key = s3_event["s3"]["object"]["key"]

        # Ignore plot artifacts to avoid noisy metrics/alarms
        if key == "plot":
            continue

        if "ObjectCreated" in event_name:
            size = s3_event["s3"]["object"]["size"]
            log_entry = {
                "object_name": key,
                "size_delta": size
            }

        elif "ObjectRemoved" in event_name:
            # must find previous size
            prev_size = find_previous_size(key)
            log_entry = {
                "object_name": key,
                "size_delta": -prev_size
            }

        else:
            # unexpected event
            continue

        print(json.dumps(log_entry))

    return {"status": "ok"}
