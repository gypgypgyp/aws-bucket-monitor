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

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ["TABLE_NAME"]
table = dynamodb.Table(TABLE_NAME)
# TABLE_NAME = "S3-object-size-history"
# table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    # The bucket name can be retrieved from the event
    bucket_name = event['Records'][0]['s3']['bucket']['name']

    # 1️⃣ List all objects in the bucket
    response = s3.list_objects_v2(Bucket=bucket_name)
    total_size = 0
    total_objects = 0

    if "Contents" in response:
        for obj in response["Contents"]:
            total_size += obj["Size"]
            total_objects += 1

    # 2️⃣ Prepare the record
    item = {
        "bucket_name": bucket_name,
        "timestamp": int(time.time()),
        "total_size": total_size,
        "object_count": total_objects
    }

    # 3️⃣ Write to DynamoDB
    table.put_item(Item=item)

    print(f"✅ Recorded size info: {item}")
    return {"status": "success", "data": item}
