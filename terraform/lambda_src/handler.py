import json
import os
import time
import uuid
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["TABLE_NAME"])

def lambda_handler(event, context):
    search_id = str(uuid.uuid4())[:8]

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
    expires_at = int(time.time()) + (30 * 24 * 60 * 60)  # Auto-delete after 30 days

    try:
        table.put_item(
            Item={
                "search_id": search_id,
                "city": city,
                "temperature_c": temp,
                "wind_kmh": wind,
                "searched_at": searched_at,
                "expires_at": expires_at,
                "status": "LOGGED"
            },
            ConditionExpression="attribute_not_exists(search_id)"
        )
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "message": "Weather search logged",
                "search_id": search_id,
                "city": city
            })
        }
    except ClientError as e:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)})
        }
