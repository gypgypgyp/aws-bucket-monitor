from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_iam as iam,
    aws_sqs as sqs,
    aws_lambda_event_sources as lambda_event_sources,
    aws_logs as logs,
    aws_cloudwatch as cloudwatch,
    aws_cloudwatch_actions as cw_actions,
    Duration,
    RemovalPolicy
)
from constructs import Construct

class LambdaStack(Stack):
    def __init__(self, scope: Construct, id: str, bucket, table,
                size_queue_arn, log_queue_arn, **kwargs):
        super().__init__(scope, id, **kwargs)

        matplotlib_arn = self.node.try_get_context("matplotlib_layer_arn")
        requests_arn = self.node.try_get_context("requests_layer_arn")
        
        matplotlib_layer = _lambda.LayerVersion.from_layer_version_arn(
            self, "MatplotlibLayer", matplotlib_arn
        )
        requests_layer = _lambda.LayerVersion.from_layer_version_arn(
            self, "RequestsLayer", requests_arn
        )

        # Import SQS queues by ARN (prevents circular dependencies)
        size_queue = sqs.Queue.from_queue_arn(
            self, "ImportedSizeQueue", size_queue_arn
        )
        log_queue = sqs.Queue.from_queue_arn(
            self, "ImportedLogQueue", log_queue_arn
        )


        metric_namespace = "Assignment4App"
        total_size_metric_name = "BucketTotalSize"

        # Size Tracking Lambda
        self.size_tracking_lambda = _lambda.Function(
            self, "SizeTrackingLambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_size_tracking.lambda_handler",
            code=_lambda.Code.from_asset("lambdas"),
            environment={
                "TABLE_NAME": table.table_name,
                "METRIC_NAMESPACE": metric_namespace,
                "TOTAL_SIZE_METRIC_NAME": total_size_metric_name
            }
        )

        # SQS → SizeTrackingLambda
        self.size_tracking_lambda.add_event_source(
            lambda_event_sources.SqsEventSource(size_queue)
        )
        size_queue.grant_consume_messages(self.size_tracking_lambda)
        bucket.grant_read(self.size_tracking_lambda)
        table.grant_write_data(self.size_tracking_lambda)
        self.size_tracking_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["cloudwatch:PutMetricData"],
                resources=["*"]
            )
        )


        # 2️⃣ Logging Lambda
        self.logging_lambda = _lambda.Function(
            self,
            "LoggingLambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_logging.lambda_handler",
            code=_lambda.Code.from_asset("lambdas")
        )
        self.logging_lambda.add_event_source(
            lambda_event_sources.SqsEventSource(log_queue)
        )
        log_queue.grant_consume_messages(self.logging_lambda)

        #add permission to CloudWatch logs
        self.logging_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "logs:FilterLogEvents",
                    "logs:GetLogEvents",
                    "logs:PutRetentionPolicy",
                ],
                resources=["*"]
            )
        )
        # Emit size deltas to CloudWatch Metrics for dashboards/alarms
        metric_filter = logs.CfnMetricFilter(
            self,
            "LoggingLambdaSizeDeltaMetricFilter",
            log_group_name=f"/aws/lambda/{self.logging_lambda.function_name}",
            metric_transformations=[logs.CfnMetricFilter.MetricTransformationProperty(
                metric_namespace=metric_namespace,
                metric_name="TotalObjectSize",
                metric_value="$.size_delta",
                default_value=0
            )],
            filter_pattern='{ $.size_delta = * }'
        )
        # Ensure the log group exists before the metric filter is created
        metric_filter.add_dependency(self.logging_lambda.log_group.node.default_child)

        # Cleaner Lambda (triggered by alarm)
        self.cleaner_lambda = _lambda.Function(
            self,
            "CleanerLambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_cleaner.lambda_handler",
            code=_lambda.Code.from_asset("lambdas"),
            timeout=Duration.seconds(10),
            environment={
                "BUCKET_NAME": bucket.bucket_name
            }
        )
        bucket.grant_read_write(self.cleaner_lambda)

        # Alarm: track total bucket size with high-resolution metric
        size_metric = cloudwatch.Metric(
            namespace=metric_namespace,
            metric_name=total_size_metric_name,
            statistic="Maximum",
            period=Duration.seconds(10)
        )
        alarm = cloudwatch.Alarm(
            self,
            "TotalObjectSizeAlarm",
            metric=size_metric,
            threshold=20,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD
        )
        alarm.add_alarm_action(cw_actions.LambdaAction(self.cleaner_lambda))



        # Plotting Lambda
        self.plotting_lambda = _lambda.Function(
            self, "PlottingLambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_plotting.lambda_handler",
            code=_lambda.Code.from_asset("lambdas"),
            layers=[matplotlib_layer],
            environment={
                "TABLE_NAME": table.table_name,
                "BUCKET_NAME": bucket.bucket_name,
                "MPLCONFIGDIR": "/tmp/.matplotlib" 
            },
            timeout=Duration.seconds(30),
            memory_size=512
        )
        bucket.grant_write(self.plotting_lambda)
        table.grant_read_data(self.plotting_lambda)
        
        # Grant API Gateway permission to invoke this lambda
        self.plotting_lambda.add_permission(
            "AllowApiGatewayInvoke",
            principal=iam.ServicePrincipal("apigateway.amazonaws.com")
        )

        # Driver Lambda
        self.driver_lambda = _lambda.Function(
            self, "DriverLambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_driver.lambda_handler",
            code=_lambda.Code.from_asset("lambdas"),
            layers=[requests_layer],
            environment={
                "BUCKET_NAME": bucket.bucket_name
            },
            timeout=Duration.seconds(100)
        )
        bucket.grant_read_write(self.driver_lambda)
        
        # Grant CloudFormation permissions to read stack outputs
        self.driver_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["cloudformation:DescribeStacks"],
                resources=["*"]
            )
        )

        self.driver_lambda.log_group.apply_removal_policy(RemovalPolicy.DESTROY)
        self.plotting_lambda.log_group.apply_removal_policy(RemovalPolicy.DESTROY)
        self.size_tracking_lambda.log_group.apply_removal_policy(RemovalPolicy.DESTROY)
        self.logging_lambda.log_group.apply_removal_policy(RemovalPolicy.DESTROY)
        self.cleaner_lambda.log_group.apply_removal_policy(RemovalPolicy.DESTROY)
