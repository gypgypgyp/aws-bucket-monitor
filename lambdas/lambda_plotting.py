"""
lambda_plotting.py
------------------
Triggered by REST API call.
Queries DynamoDB for the last 10 seconds' size data and plots it.
"""

import boto3
import io
import time
import json
import os

# Set matplotlib backend before importing pyplot
os.environ.setdefault('MPLCONFIGDIR', '/tmp/.matplotlib')
os.makedirs('/tmp/.matplotlib', exist_ok=True)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BUCKET_NAME = os.environ["BUCKET_NAME"]
TABLE_NAME = os.environ["TABLE_NAME"]

s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
# TABLE_NAME = "S3-object-size-history"
# BUCKET_NAME = "test-bucket-guyunpei-1760046658"

def lambda_handler(event, context):
    table = dynamodb.Table(TABLE_NAME)
    now = int(time.time())

    # 1️⃣ Query (NOT scan)
    response = table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key('bucket_name').eq(BUCKET_NAME) &
                               boto3.dynamodb.conditions.Key('timestamp').between(now - 20, now)
    )
    items = response.get("Items", [])

    if not items:
        return {"status": "no_data"}

    # 2️⃣ Extract X, Y for plotting
    timestamps = [int(x['timestamp']) for x in items]
    sizes = [int(x['total_size']) for x in items]

    # 3️⃣ Get maximum size ever
    # all_data = table.query(
    #     KeyConditionExpression=boto3.dynamodb.conditions.Key('bucket_name').eq(BUCKET_NAME),
    #     Limit=1000,  # small optimization
    #     ScanIndexForward=True
    # )
    # max_size = max(int(x['total_size']) for x in all_data['Items'])

    # 3Get maximum size ever (via GSI, no scan)
    max_query = table.query(
        IndexName='BucketSizeIndex',  
        KeyConditionExpression=boto3.dynamodb.conditions.Key('bucket_name').eq(BUCKET_NAME),
        ScanIndexForward=False,  
        Limit=1
    )
    max_size = int(max_query['Items'][0]['total_size'])
    

    # 4️⃣ Plot using matplotlib
    plt.figure(figsize=(6, 4))

    # ✅ Sort by timestamp
    items.sort(key=lambda x: int(x['timestamp']))
    timestamps = [int(x['timestamp']) for x in items]
    sizes = [int(x['total_size']) for x in items]

    # ✅ Draw line with visible endpoints
    plt.plot(timestamps, sizes, '-o', linewidth=2, markersize=6, label='Last 10 sec size')
    plt.axhline(y=max_size, color='r', linestyle='--', label='Max ever size')

    for x, y in zip(timestamps, sizes):
        plt.text(x, y + 1, str(y), fontsize=8, ha='center', va='bottom')

    # ✅ Add start/end labels (optional)
    plt.text(timestamps[0], sizes[0], 'Start', fontsize=8, ha='right', va='bottom')
    plt.text(timestamps[-1], sizes[-1], 'End', fontsize=8, ha='left', va='bottom')

    plt.xlabel('Timestamp')
    plt.ylabel('Total Size (bytes)')
    plt.title(f"Bucket Size Change: {BUCKET_NAME}")
    plt.legend()

    plt.ylim(0, 50)

    fifteen_sec_ago = now - 20
    plt.xlim(fifteen_sec_ago, now)




    # 5️⃣ Save to S3
    img_data = io.BytesIO()
   
    plt.savefig(img_data, format='png')
    img_data.seek(0)

    s3.put_object(Bucket=BUCKET_NAME, Key='plot', Body=img_data, ContentType='image/png')

    # return {"status": "plot_saved", "bucket": BUCKET_NAME, "key": "plot"}

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({
            "status": "plot_saved",
            "bucket": BUCKET_NAME
            # "key": key_name
        })
    }
