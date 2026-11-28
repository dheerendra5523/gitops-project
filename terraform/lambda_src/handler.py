import json
import os
import uuid
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["TABLE_NAME"])

def lambda_handler(event, context):
    order_id = str(uuid.uuid4())[:8]
    try:
        # Optimistic Locking: Prevent duplicate order_id overwrites
        table.put_item(
            Item={"order_id": order_id, "status": "CONFIRMED", "item": "Cloud-DevOps-Kit"},
            ConditionExpression="attribute_not_exists(order_id)"
        )
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"message": "Order created", "order_id": order_id})
        }
    except ClientError as e:
        return {"statusCode": 400, "body": json.dumps({"error": str(e)})}
