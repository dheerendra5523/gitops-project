variable "aws_region" {
  description = "AWS Region for deployment"
  type        = string
  default     = "ap-south-1" # Mumbai region for lowest latency
}

variable "project_name" {
  description = "Prefix for all resources"
  type        = string
  default     = "online-shop"
}

variable "my_ip_cidr" {
  description = "Your public IP in CIDR format (e.g., 203.0.113.10/32) for SSH access"
  type        = string
  default     = "0.0.0.0/0" # Restrict to your IP in production
}
