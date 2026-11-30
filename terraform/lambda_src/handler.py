import json
import os
import time
import uuid
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")

table = dynamodb.Table(os.environ["TABLE_NAME"])
BUCKET_NAME = os.environ["BUCKET_NAME"]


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

    now = datetime.now(timezone.utc)
    city = body.get("city", "Unknown")
    temp = str(body.get("temp", "N/A"))
    wind = str(body.get("wind", "N/A"))
    searched_at = now.isoformat()
    expires_at = int(time.time()) + (30 * 24 * 60 * 60)  # Auto-delete after 30 days

    item = {
        "search_id": search_id,
        "city": city,
        "temperature_c": temp,
        "wind_kmh": wind,
        "searched_at": searched_at,
        "expires_at": expires_at,
        "status": "LOGGED",
    }

    try:
        # 1. Write operational record to DynamoDB
        table.put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(search_id)",
        )

        # 2. Archive raw JSON event to date-partitioned S3 path
        s3_key = f"logs/{now.strftime('%Y/%m/%d')}/{search_id}.json"
        s3.put_object(
            Bucket=BUCKET_NAME,
            Key=s3_key,
            Body=json.dumps(item, indent=2),
            ContentType="application/json",
        )

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "message": "Weather search logged to DynamoDB and S3",
                "search_id": search_id,
                "city": city,
                "s3_key": s3_key,
            }),
        }
    except ClientError as e:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(e)}),
        }
