import json
import os
import uuid
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["TABLE_NAME"])

def lambda_handler(event, context):
    log_id = str(uuid.uuid4())[:8]

    # Parse JSON body from Flask POST request (falls back safely if invoked directly)
    raw_body = event.get("body")
    if isinstance(raw_body, str) and raw_body:
        try:
            body = json.loads(raw_body)
        except json.JSONDecodeError:
            body = {}
    elif isinstance(raw_body, dict):
        body = raw_body
    else:
        body = {}

    city = body.get("city", "Unknown")
    temp = str(body.get("temp", "N/A"))
    wind = str(body.get("wind", "N/A"))
    searched_at = datetime.now(timezone.utc).isoformat()

    try:
        # Optimistic Locking: Prevent duplicate order_id overwrites
        table.put_item(
            Item={
                "order_id": log_id,
                "city": city,
                "temperature_c": temp,
                "wind_kmh": wind,
                "searched_at": searched_at,
                "status": "LOGGED"
            },
            ConditionExpression="attribute_not_exists(order_id)"
        )
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "message": "Weather search logged",
                "order_id": log_id,
                "city": city
            })
        }
    except ClientError as e:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)})
        }
