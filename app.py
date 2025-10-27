#!/usr/bin/env python3
from aws_cdk import (
    App,
    Stack,
    CfnOutput,
    aws_iam as iam,
    custom_resources as cr
)
from constructs import Construct
from stacks.storage_stack import StorageStack
from stacks.lambda_stack import LambdaStack
from stacks.api_stack import ApiStack

app = App()

# 1. Storage Stack
storage_stack = StorageStack(app, "StorageStack")

# 2. Lambda Stack
lambda_stack = LambdaStack(
    app,
    "LambdaStack",
    bucket=storage_stack.bucket,
    table=storage_stack.table
)

# 3. API Stack (pass lambda by ARN to avoid circular dependency)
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

# Note: We cannot set PLOT_API_URL env var on the driver lambda
# due to circular dependency. The driver lambda reads the API URL
# from the CloudFormation stack output at runtime.


# 5. Create a separate stack for S3 notifications
class NotificationStack(Stack):
    def __init__(self, scope: Construct, id: str, bucket,
                 size_tracking_lambda, **kwargs):
        super().__init__(scope, id, **kwargs)

        # Grant S3 permission to invoke Lambda
        size_tracking_lambda.add_permission(
            "AllowS3Invoke",
            principal=iam.ServicePrincipal("s3.amazonaws.com"),
            source_arn=bucket.bucket_arn
        )

        # Configure S3 notifications using Custom Resource
        cr.AwsCustomResource(
            self, "S3NotificationConfig",
            on_create=cr.AwsSdkCall(
                service="S3",
                action="putBucketNotificationConfiguration",
                parameters={
                    "Bucket": bucket.bucket_name,
                    "NotificationConfiguration": {
                        "LambdaFunctionConfigurations": [
                            {
                                "LambdaFunctionArn": (
                                    size_tracking_lambda.function_arn
                                ),
                                "Events": [
                                    "s3:ObjectCreated:*",
                                    "s3:ObjectRemoved:*"
                                ]
                            }
                        ]
                    }
                },
                physical_resource_id=cr.PhysicalResourceId.of(
                    "S3NotificationConfig"
                )
            ),
            on_delete=cr.AwsSdkCall(
                service="S3",
                action="putBucketNotificationConfiguration",
                parameters={
                    "Bucket": bucket.bucket_name,
                    "NotificationConfiguration": {}
                }
            ),
            policy=cr.AwsCustomResourcePolicy.from_statements([
                iam.PolicyStatement(
                    actions=["s3:PutBucketNotification"],
                    resources=[bucket.bucket_arn]
                )
            ])
        )


# Create notification stack
notification_stack = NotificationStack(
    app,
    "NotificationStack",
    bucket=storage_stack.bucket,
    size_tracking_lambda=lambda_stack.size_tracking_lambda
)

app.synth()
