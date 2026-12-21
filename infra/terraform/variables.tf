variable "region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  type    = string
  default = "smallworld"
}

variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}