import os
import boto3

s3 = boto3.client("s3")
BUCKET_NAME = os.environ["BUCKET_NAME"]

def lambda_handler(event, context):
    # List objects and find the largest one
    response = s3.list_objects_v2(Bucket=BUCKET_NAME)
    contents = [
        obj for obj in response.get("Contents", [])
        if obj["Key"] != "plot"  # keep plot artifact
    ]
    if not contents:
        print("No objects to clean.")
        return {"status": "no_objects"}

    largest = max(contents, key=lambda obj: obj["Size"])
    key = largest["Key"]
    size = largest["Size"]

    # Delete the largest object
    s3.delete_object(Bucket=BUCKET_NAME, Key=key)
    print(f"Deleted largest object {key} ({size} bytes) to reduce bucket size.")

    return {"status": "deleted", "object": key, "size": size}
