# Task 4.3 - Infrastructure Automation (skeleton).
#
# This is intentionally a skeleton, not a deployable stack: it declares the
# shape of the production infrastructure described in the proposal so the
# mapping from "Proposed Technology Stack" to real cloud resources is
# explicit and reviewable, without requiring cloud credentials to evaluate
# this hackathon submission.
#
# Apply with real values once you have a target AWS account:
#   terraform init && terraform plan -var="environment=staging"

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "environment" {
  description = "Deployment environment name (e.g. staging, production)"
  type        = string
  default     = "staging"
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

provider "aws" {
  region = var.aws_region
}

# --- Data Lakehouse (Task 1.3): raw clickstream event landing zone ---------
resource "aws_s3_bucket" "raw_event_lake" {
  bucket = "cdp-${var.environment}-raw-event-lake"
  tags = {
    Project     = "cross-platform-identity-resolution"
    Environment = var.environment
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "raw_event_lake_lifecycle" {
  bucket = aws_s3_bucket.raw_event_lake.id
  rule {
    id     = "transition-to-glacier"
    status = "Enabled"
    transition {
      days          = 90
      storage_class = "GLACIER"
    }
  }
}

# --- Container orchestration for consumer pods + serving API ----------------
resource "aws_eks_cluster" "cdp_cluster" {
  name     = "cdp-${var.environment}"
  role_arn = aws_iam_role.eks_cluster_role.arn
  vpc_config {
    subnet_ids = var.private_subnet_ids
  }
}

resource "aws_iam_role" "eks_cluster_role" {
  name = "cdp-${var.environment}-eks-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = { Service = "eks.amazonaws.com" }
    }]
  })
}

variable "private_subnet_ids" {
  description = "Private subnet IDs for the EKS cluster (supply via tfvars per-account)"
  type        = list(string)
  default     = []
}

# --- Streaming layer (Task 1.1/1.2): managed Kafka ---------------------------
resource "aws_msk_cluster" "clickstream_broker" {
  cluster_name           = "cdp-${var.environment}-clickstream"
  kafka_version          = "3.6.0"
  number_of_broker_nodes = 3

  broker_node_group_info {
    instance_type   = "kafka.m5.large"
    client_subnets  = var.private_subnet_ids
    storage_info {
      ebs_storage_info {
        volume_size = 100
      }
    }
  }
}

# --- KEDA ScaledObject (Task 1.2): autoscale consumer pods on Kafka lag -----
# Applied via Kubernetes provider / Helm once the EKS cluster + Kafka broker
# above exist; left as a manifest reference rather than a resource block so
# this file stays plan-able without a live cluster:
#
# apiVersion: keda.sh/v1alpha1
# kind: ScaledObject
# metadata:
#   name: clickstream-consumer-scaler
# spec:
#   scaleTargetRef:
#     name: clickstream-consumer
#   triggers:
#     - type: kafka
#       metadata:
#         bootstrapServers: <msk-bootstrap-brokers>
#         consumerGroup: cdp-consumer-group
#         topic: raw_clickstream_events
#         lagThreshold: "50"

# --- Profile state store (Task 2.3): managed MongoDB-compatible cluster ----
# Provisioned via the MongoDB Atlas Terraform provider in a real account;
# referenced here, not instantiated, since it requires an Atlas org/project ID:
#
# resource "mongodbatlas_cluster" "profile_store" {
#   project_id = var.atlas_project_id
#   name       = "cdp-${var.environment}-profiles"
#   provider_name = "AWS"
#   provider_instance_size_name = "M10"
# }

output "raw_event_lake_bucket" {
  value = aws_s3_bucket.raw_event_lake.bucket
}

output "eks_cluster_endpoint" {
  value = aws_eks_cluster.cdp_cluster.endpoint
}
