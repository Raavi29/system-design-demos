# One small EC2 host to run `docker compose up` on, plus its security group.
# Fill in a region and an AMI for your account; never commit real secrets.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "region"   { default = "ap-south-1" }
variable "ami_id"   { description = "An Ubuntu AMI in the chosen region" }
variable "key_name" { description = "An existing EC2 key pair name" }

provider "aws" { region = var.region }

resource "aws_security_group" "weir" {
  name        = "weir-gateway"
  description = "HTTP in, everything out"
  ingress {
    description = "gateway"
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "weir" {
  ami                    = var.ami_id
  instance_type          = "t3.micro"
  key_name               = var.key_name
  vpc_security_group_ids = [aws_security_group.weir.id]
  tags = { Name = "weir-gateway" }
}

output "public_ip" { value = aws_instance.weir.public_ip }
