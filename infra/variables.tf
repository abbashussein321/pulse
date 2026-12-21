variable "container_name" {
  description = "Name of the container Terraform manages"
  type        = string
  default     = "pulse-tf-demo"
}

variable "external_port" {
  description = "Port exposed on the host"
  type        = number
  default     = 8081
}
