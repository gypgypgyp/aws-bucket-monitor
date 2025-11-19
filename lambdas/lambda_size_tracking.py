"""
lambda_size_tracking.py
-----------------------
Triggered by S3 events (PUT, POST, DELETE).
Computes total bucket size and stores results into DynamoDB.

IAM PolicyName: S3DynamoDBAccessPolicy
"""

import boto3
import time
import os
import json
from datetime import datetime, timezone

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
cloudwatch = boto3.client("cloudwatch")
TABLE_NAME = os.environ["TABLE_NAME"]
METRIC_NAMESPACE = os.environ.get("METRIC_NAMESPACE", "Assignment4App")
TOTAL_SIZE_METRIC_NAME = os.environ.get("TOTAL_SIZE_METRIC_NAME", "BucketTotalSize")
table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    # Loop through SQS messages
    for record in event['Records']:
        body = json.loads(record['body'])            # SQS wrapper
        sns_msg = json.loads(body['Message'])        # SNS message
        s3_event = sns_msg['Records'][0]             # S3 event

        bucket_name = s3_event['s3']['bucket']['name']
        key = s3_event['s3']['object']['key']
        # size = s3_event['s3']['object'].get('size')

        # 1️⃣ List objects → compute total size
        response = s3.list_objects_v2(Bucket=bucket_name)
        total_size = sum(obj["Size"] for obj in response.get("Contents", []))
        total_objects = len(response.get("Contents", []))


        # 2️⃣ Prepare the record
        item = {
            "bucket_name": bucket_name,
            "timestamp": int(time.time()),
            "total_size": total_size,
            "object_count": total_objects
        }

        # 3️⃣ Write to DynamoDB
        table.put_item(Item=item)

        # Emit a high-resolution metric for CloudWatch alarm triggering
        try:
            cloudwatch.put_metric_data(
                Namespace=METRIC_NAMESPACE,
                MetricData=[{
                    "MetricName": TOTAL_SIZE_METRIC_NAME,
                    "Timestamp": datetime.now(timezone.utc),
                    "Value": total_size,
                    "Unit": "Bytes",
                    "StorageResolution": 1
                }]
            )
        except Exception as metric_exc:
            print(f"Failed to publish metric: {metric_exc}")

        print("Recorded:", item)
    return {"status": "success", "data": item}
