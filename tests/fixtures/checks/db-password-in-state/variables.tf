variable "name" {
  type = string
}

variable "cluster_password" {
  type      = string
  sensitive = true
  default   = null
}
