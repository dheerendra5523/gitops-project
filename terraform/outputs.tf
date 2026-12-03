output "s3_bucket_name" {
  value = aws_s3_bucket.assets.id
}

output "dynamodb_table_name" {
  value = aws_dynamodb_table.weather_logs.name
}

output "weather_api_url" {
  value = aws_lambda_function_url.weather_api_url.function_url
}

output "ec2_public_ip" {
  value = aws_instance.k3s_server.public_ip
}

output "argocd_ui_url" {
  value = "https://${aws_instance.k3s_server.public_ip}:30443"
}
output "grafana_ui_url" {
  value = "https://${aws_instance.k3s_server.public_ip}:3000"
}
output "prometheus_ui_url" {
  value = "https://${aws_instance.k3s_server.public_ip}:9090"
}