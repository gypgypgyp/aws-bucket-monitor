#!/usr/bin/env python3
from aws_cdk import (
    App,
    CfnOutput,
)

from stacks.storage_stack import StorageStack
from stacks.lambda_stack import LambdaStack
from stacks.api_stack import ApiStack
from stacks.notification_stack import NotificationStack

app = App()

# 1️⃣ Storage Stack
storage_stack = StorageStack(app, "StorageStack")

# 2️⃣ Notification Stack (creates SNS + SQS + S3→SNS)
notification_stack = NotificationStack(
    app,
    "NotificationStack",
    bucket=storage_stack.bucket,
)

# 3️⃣ Lambda Stack (import queues by ARN)
lambda_stack = LambdaStack(
    app,
    "LambdaStack",
    bucket=storage_stack.bucket,
    table=storage_stack.table,
    size_queue_arn=notification_stack.size_queue.queue_arn,
    log_queue_arn=notification_stack.log_queue.queue_arn
)

# 4️⃣ API Stack
api_stack = ApiStack(
    app,
    "ApiStack",
    plotting_lambda_arn=lambda_stack.plotting_lambda.function_arn
)

# 4. Store API URL as stack output
CfnOutput(
    api_stack, "ApiUrl",
    value=api_stack.api.url,
    description="The API Gateway URL for the plotting endpoint"
)

app.synth()
