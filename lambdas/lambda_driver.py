"""
lambda_driver.py
----------------
Simulates S3 object operations that should trip the size alarm/cleaner,
then triggers the plotting API.
"""

import boto3
import time
import requests  # must include this dependency in Lambda layer or zip
import os

BUCKET_NAME = os.environ["BUCKET_NAME"]
# Try to get PLOT_API_URL from environment, or fetch from stack output
PLOT_API_URL = os.environ.get("PLOT_API_URL")
if not PLOT_API_URL:
    # Get from CloudFormation stack output
    cf = boto3.client("cloudformation")
    try:
        stack_outputs = cf.describe_stacks(StackName="ApiStack")["Stacks"][0]["Outputs"]
        api_url = next((o["OutputValue"] for o in stack_outputs if o["OutputKey"] == "ApiUrl"), None)
        if api_url:
            PLOT_API_URL = api_url
        else:
            print("Warning: Could not find ApiUrl output from ApiStack")
    except Exception as e:
        print(f"Error getting API URL from CloudFormation: {e}")

s3 = boto3.client("s3")

def lambda_handler(event, context):
    def upload_object(key, content):
        s3.put_object(Bucket=BUCKET_NAME, Key=key, Body=content)
        print(f"Uploaded {key} ({len(content)} bytes)")

    # Step 1: create assignment1.txt (19 bytes)
    upload_object("assignment1.txt", "Empty Assignment 1 ")
    time.sleep(5)  # allow metric/log pipeline to process

    # Step 2: create assignment2.txt (28 bytes) -> alarm should fire and Cleaner deletes it
    upload_object("assignment2.txt", "Empty Assignment 2222222222 ")
    time.sleep(30)  # allow alarm + cleaner to run

    # Step 3: create assignment3.txt (2 bytes) -> alarm should fire and Cleaner deletes largest (assignment1.txt)
    upload_object("assignment3.txt", "33")
    time.sleep(30)  # allow alarm + cleaner to run

    # Step 4: Call plotting API
    plot_endpoint = f"{PLOT_API_URL}/plot" if PLOT_API_URL else None
    if plot_endpoint:
        response = requests.get(plot_endpoint)
        print("Plotting lambda response:", response.text)
    else:
        print("Error: PLOT_API_URL not set")

    return {"status": "completed"}
