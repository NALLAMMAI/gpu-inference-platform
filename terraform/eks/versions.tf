terraform {
  required_version = ">= 1.11.0" # S3 state locking without DynamoDB
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.75" }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { project = "gpu-inference-platform" }
  }
}
