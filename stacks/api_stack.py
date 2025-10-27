from aws_cdk import (
    Stack,
    aws_apigateway as apigw,
    aws_lambda as _lambda,
    aws_iam as iam
)
from constructs import Construct


class ApiStack(Stack):
    def __init__(self, scope: Construct, id: str,
                 plotting_lambda_arn=None, plotting_lambda=None, **kwargs):
        super().__init__(scope, id, **kwargs)

        # Use stack name for stable naming
        api_name = f"plot-api-{self.stack_name.lower()}"

        self.api = apigw.RestApi(
            self, "PlotApi",
            rest_api_name=api_name,
            deploy_options=apigw.StageOptions(stage_name="prod")
        )

        # Add Lambda integration
        if plotting_lambda:
            integration = apigw.LambdaIntegration(plotting_lambda)
        elif plotting_lambda_arn:
            # Import lambda from ARN
            lambda_function = _lambda.Function.from_function_arn(
                self, "PlottingLambda", plotting_lambda_arn
            )
            integration = apigw.LambdaIntegration(lambda_function)
        else:
            raise ValueError("Either plotting_lambda or "
                             "plotting_lambda_arn must be provided")

        # Route: GET /plot
        plot_resource = self.api.root.add_resource("plot")
        # Connect GET /plot to plotting lambda
        plot_resource.add_method("GET", integration=integration)

        # API URL for LambdaStack
        self.api_url_output = self.api.url
        self.api_arn_output = self.api.arn_for_execute_api()

        print(f"✅ API Gateway created: {self.api.url}")

    def add_api_url_to_lambda(self, driver_lambda: _lambda.Function):
        """Add API URL as environment variable to the driver lambda"""
        driver_lambda.add_environment("PLOT_API_URL", self.api.url)
