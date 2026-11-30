data "archive_file" "lambda_zip" {
  type        = "zip"
  source_file = "${path.module}/lambda_src/handler.py"
  output_path = "${path.module}/lambda_function.zip"
}

resource "aws_iam_role" "lambda_role" {
  name = "${var.project_name}-lambda-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

# 1. Attach AWS Managed Policy for Lambda VPC ENI Access
resource "aws_iam_role_policy_attachment" "lambda_vpc_access" {
  role       = aws_iam_role.lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# 2. Least-Privilege Inline Policy (DynamoDB + KMS)
resource "aws_iam_role_policy" "lambda_policy" {
  name = "${var.project_name}-lambda-least-priv"
  role = aws_iam_role.lambda_role.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["dynamodb:PutItem", "dynamodb:GetItem"]
        Resource = aws_dynamodb_table.weather_logs.arn
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject"]
        Resource = "${aws_s3_bucket.assets.arn}/logs/*"
      },
      {
        Effect   = "Allow"
        Action   = ["kms:Encrypt", "kms:Decrypt", "kms:GenerateDataKey"]
        Resource = aws_kms_key.weather_key.arn
      }
    ]
  })
}

# 3. Wait 10 seconds for AWS IAM permissions to propagate globally
resource "null_resource" "wait_for_iam" {
  depends_on = [
    aws_iam_role_policy_attachment.lambda_vpc_access,
    aws_iam_role_policy.lambda_policy
  ]

  provisioner "local-exec" {
    command = "powershell -Command Start-Sleep -Seconds 10"
  }
}

resource "aws_lambda_function" "weather_api" {
  filename         = data.archive_file.lambda_zip.output_path
  function_name    = "${var.project_name}-weather-handler"
  role             = aws_iam_role.lambda_role.arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256

  environment {
    variables = {
      TABLE_NAME = aws_dynamodb_table.weather_logs.name
      BUCKET_NAME = aws_s3_bucket.assets.id

    }
  }

  vpc_config {
    subnet_ids         = [aws_subnet.private_1.id]
    security_group_ids = [aws_security_group.lambda_sg.id]
  }

  depends_on = [
    null_resource.wait_for_iam
  ]
}

# 4. Function URL (AWS Provider v5 automatically creates the public invoke policy)
resource "aws_lambda_function_url" "weather_api_url" {
  function_name      = aws_lambda_function.weather_api.function_name
  authorization_type = "NONE"
}

# Required Permission 2: Allow invoking the underlying Lambda function via Function URL
resource "aws_lambda_permission" "allow_invoke_via_url" {
  statement_id  = "FunctionURLInvokeAllowPublicAccess"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.weather_api.function_name
  principal     = "*"
}
