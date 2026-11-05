# Terraform Configuration for SheRide Cloud Deployment on AWS

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "environment" {
  type    = string
  default = "production"
}

# 1. Amazon S3 Bucket for Private Document Storage (Driver KYC & Selfies)
resource "aws_s3_bucket" "sheride_documents" {
  bucket        = "sheride-private-docs-${var.environment}"
  force_destroy = false

  tags = {
    Project     = "SheRide"
    Environment = var.environment
    Compliance  = "Private-KYC"
  }
}

resource "aws_s3_bucket_public_access_block" "sheride_documents_block" {
  bucket = aws_s3_bucket.sheride_documents.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "sheride_s3_crypto" {
  bucket = aws_s3_bucket.sheride_documents.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# 2. Amazon CloudWatch Log Group for Application Telemetry
resource "aws_cloudwatch_log_group" "sheride_logs" {
  name              = "/ecs/sheride-${var.environment}"
  retention_in_days = 30

  tags = {
    Project     = "SheRide"
    Environment = var.environment
  }
}

# 3. Amazon ECS Cluster & Fargate Task Definition
resource "aws_ecs_cluster" "sheride_cluster" {
  name = "sheride-cluster-${var.environment}"
}

resource "aws_iam_role" "ecs_execution_role" {
  name = "sheride-ecs-execution-role-${var.environment}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "ecs_execution_policy" {
  role       = aws_iam_role.ecs_execution_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_ecs_task_definition" "sheride_app" {
  family                   = "sheride-api"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.ecs_execution_role.arn

  container_definitions = jsonencode([{
    name      = "sheride-backend"
    image     = "sheride-backend:latest"
    essential = true
    portMappings = [{
      containerPort = 8000
      hostPort      = 8000
      protocol      = "tcp"
    }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.sheride_logs.name
        "awslogs-region"        = var.aws_region
        "awslogs-stream-prefix" = "api"
      }
    }
  }])
}
