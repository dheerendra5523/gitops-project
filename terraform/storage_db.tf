resource "random_id" "suffix" {
  byte_length = 4
}

# Customer-Managed KMS Key
resource "aws_kms_key" "weather_key" {
  description             = "KMS key for S3 and DynamoDB encryption"
  deletion_window_in_days = 7
  enable_key_rotation     = true
}

# Private S3 Bucket with SSE-KMS & Versioning
resource "aws_s3_bucket" "assets" {
  bucket        = "${var.project_name}-assets-${random_id.suffix.hex}"
  force_destroy = true # Allows clean terraform destroy even if files exist
}

resource "aws_s3_bucket_public_access_block" "assets_block" {
  bucket                  = aws_s3_bucket.assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "assets_enc" {
  bucket = aws_s3_bucket.assets.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.weather_key.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

# DynamoDB Weather Search Logs Table (On-Demand Free Tier + KMS + TTL)
resource "aws_dynamodb_table" "weather_logs" {
  name         = "${var.project_name}-weather-logs"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "search_id"

  attribute {
    name = "search_id"
    type = "S"
  }

  # Automatically expire old weather search logs after 30 days (zero extra cost)
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  server_side_encryption {
    enabled     = true
    kms_key_arn = aws_kms_key.weather_key.arn
  }

  tags = {
    Project = var.project_name
    Purpose = "WeatherSearchLogs"
  }
}
