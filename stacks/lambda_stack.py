from aws_cdk import (
    Stack,
    aws_lambda as _lambda,
    aws_iam as iam,
    Duration
)
from constructs import Construct

class LambdaStack(Stack):
    def __init__(self, scope: Construct, id: str, bucket, table, **kwargs):
        super().__init__(scope, id, **kwargs)

        matplotlib_arn = self.node.try_get_context("matplotlib_layer_arn")
        requests_arn = self.node.try_get_context("requests_layer_arn")
        
        matplotlib_layer = _lambda.LayerVersion.from_layer_version_arn(
            self, "MatplotlibLayer", matplotlib_arn
        )
        requests_layer = _lambda.LayerVersion.from_layer_version_arn(
            self, "RequestsLayer", requests_arn
        )

        # Size Tracking Lambda
        self.size_tracking_lambda = _lambda.Function(
            self, "SizeTrackingLambda",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_size_tracking.lambda_handler",
            code=_lambda.Code.from_asset("lambdas"),
            environment={
                "TABLE_NAME": table.table_name
            }
        )
        bucket.grant_read(self.size_tracking_lambda)
        table.grant_write_data(self.size_tracking_lambda)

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
            timeout=Duration.seconds(60)
        )
        bucket.grant_read_write(self.driver_lambda)
        
        # Grant CloudFormation permissions to read stack outputs
        self.driver_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["cloudformation:DescribeStacks"],
                resources=["*"]
            )
        )