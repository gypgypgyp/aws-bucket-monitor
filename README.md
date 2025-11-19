# aws-bucket-monitor

A fully serverless S3 bucket monitoring solution built with AWS CDK, Lambda, DynamoDB, and API Gateway.

## Overview

This project monitors S3 bucket size changes over time and generates visual plots. It consists of:

- **Storage Stack**: S3 bucket and DynamoDB table for tracking object sizes
- **Lambda Stack**: Three Lambda functions for size tracking, plotting, and driving operations
- **API Stack**: REST API Gateway to trigger plotting
- **Notification Stack**: Configures S3 notifications to trigger size tracking

## Architecture

```
S3 Objects → S3 Notifications → Size Tracking Lambda → DynamoDB
                                                              ↓
                                                    Plotting Lambda
                                                              ↓
                                                    Save Plot to S3
```

### Lambda Functions

1. **lambda_size_tracking.py**: Tracks S3 object creations/deletions and updates DynamoDB
2. **lambda_plotting.py**: Queries DynamoDB for recent size data and generates matplotlib plots
3. **lambda_driver.py**: Simulates S3 operations and triggers the plotting API

## Prerequisites

- Python 3.10+
- AWS CLI configured
- AWS CDK CLI installed
- Node.js installed

## Setup

### 1. Create a blank CDK project

```bash
cdk init app --language python
```

### 2. Create and activate virtual environment

**MacOS/Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows:**
```bash
python -m venv .venv
.venv\Scripts\activate.bat
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt  # For development
```

### 4. Configure Lambda layers

Edit `cdk.json` to include your Lambda layer ARNs:

```json
{
  "context": {
    "matplotlib_layer_arn": "arn:aws:lambda:us-east-1:770693421928:layer:Klayers-p311-matplotlib:15",
    "requests_layer_arn": "arn:aws:lambda:us-east-1:770693421928:layer:Klayers-p311-requests:15"
  }
}
```

## Deployment

### Deploy all stacks

```bash
cdk deploy --all --require-approval never
```

### Deploy individual stacks

```bash
cdk deploy StorageStack
cdk deploy LambdaStack
cdk deploy ApiStack
cdk deploy NotificationStack
```

## Testing

### 1. Invoke the driver lambda to simulate operations

```bash
aws lambda invoke --function-name <DriverLambdaFunctionName> --payload '{}' response.json
```

This will:
1. Upload/create objects in S3
2. Trigger size tracking via S3 notifications
3. Call the plotting API to generate a visualization
4. Save the plot to S3

### 2. Check the generated plot

```bash
aws s3 ls s3://<BucketName>/plot
aws s3 cp s3://<BucketName>/plot ./plot.png
```

### 3. Query DynamoDB for size history

```bash
aws dynamodb query \
  --table-name s3-object-size-history-storagestack \
  --key-condition-expression "bucket_name = :bn" \
  --expression-attribute-values '{":bn":{"S":"test-bucket-storagestack"}}'
```

## Development

### Synthesize CloudFormation templates

```bash
cdk synth
```

### View stack differences

```bash
cdk diff
```

### Destroy all resources

```bash
cdk destroy --all --force
```

