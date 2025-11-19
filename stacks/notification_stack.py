from aws_cdk import (
    Stack,
    aws_sns as sns,
    aws_sqs as sqs,
    aws_sns_subscriptions as subs,
    aws_iam as iam,
    custom_resources as cr
)
from constructs import Construct
import json

#  Create a separate stack for S3 notifications
class NotificationStack(Stack):
    def __init__(self, scope: Construct, id: str, bucket, **kwargs):
        super().__init__(scope, id, **kwargs)

                # 1️⃣ SNS Topic
        self.topic = sns.Topic(self, "S3EventTopic")

        # 2️⃣ SQS queues
        self.size_queue = sqs.Queue(self, "SizeTrackingQueue")
        self.log_queue = sqs.Queue(self, "LoggingQueue")


        # 3️⃣ SNS → SQS fanout
        self.topic.add_subscription(subs.SqsSubscription(self.size_queue))
        self.topic.add_subscription(subs.SqsSubscription(self.log_queue))

        self.size_queue.queue_arn
        self.log_queue.queue_arn



        # 4️⃣ Allow S3 to publish to SNS
        self.topic.add_to_resource_policy(
            iam.PolicyStatement(
                actions=["sns:Publish"],
                principals=[iam.ServicePrincipal("s3.amazonaws.com")],
                resources=[self.topic.topic_arn],
                conditions={
                    "StringEquals": {"aws:SourceArn": bucket.bucket_arn}
                }
            )
        )


        # 5️⃣ Configure S3 → SNS (not Lambda!)
        cr.AwsCustomResource(
            self,
            "S3NotificationConfig",
            on_create=cr.AwsSdkCall(
                service="S3",
                action="putBucketNotificationConfiguration",
                parameters={
                    "Bucket": bucket.bucket_name,
                    "NotificationConfiguration": {
                        "TopicConfigurations": [
                            {
                                "TopicArn": self.topic.topic_arn,
                                "Events": [
                                    "s3:ObjectCreated:*",
                                    "s3:ObjectRemoved:*"
                                ]
                            }
                        ]
                    }
                },
                physical_resource_id=cr.PhysicalResourceId.of("S3TopicNotification")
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